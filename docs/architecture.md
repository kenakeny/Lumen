# Lumen Architecture

## High-level layout

- **`app.py`** (`App(ShowBase)`) — Owns the lifecycle (main menu -> gameplay -> pause -> game over), spawns entities, binds collision events, and runs the single frame update task (`_update`).
- **`config.py`** — Central tunable constants (speeds, camera, spawning, combat, difficulty caps, `Masks` bitmasks).
- **`world/`** — Procedural dungeon grid (`DungeonLayout` pure logic + `Dungeon` scene wrapper in `dungeon.py`), flattened room geometry (`room_builder.py`), and lighting (`setup_lighting` + fixed-size `LightPool` in `lighting.py`).
- **`player/`** — Input polling, movement, knockback, jumping (`player.py`), and mouse-look follow/occlusion camera (`camera_controller.py`).
- **`entities/`** — `Orb` (score/heal pickups), `Enemy` + discrete 5-state FSM (`Patrol`, `Chase`, `Attack`, `Search`, `Return` in `enemy_states.py`), and `HazardZone`.
- **`systems/`** — `CollisionManager` (event triggers, horizontal wall pusher, ground ray, shared LOS ray), `CombatSystem` (CCD projectiles + hit effects), `ScoreTracker` (combo window), `DifficultyTracker` (room-driven scaling), `AudioManager`, and `save.py` (JSON high-score persistence).
- **`ui/`** — Aspect-anchored `HUD` (state-cached), throttled compass `Minimap`, and `MainMenu` / `PauseMenu`.
- **`utils/`** — Frame-rate-independent `smooth_damp` helper.

## Frame update order (`App._update`)

1. Clamp `dt <= 0.05` to guard against room-build frame hitches.
2. Update `Player` (camera-forward movement, decaying knockback, gravity/jump).
3. Check current dungeon cell; on first visit, advance `DifficultyTracker` and call `Dungeon.expand_from(cell)` to sprout a connected room.
4. Update `Enemy` FSMs, `CombatSystem` (shooting + projectile CCD sweep), `ScoreTracker` (combo decay), and timed spawners.
5. Run `CollisionManager.traverse()`, resolve ground height, tick enemy damage cooldown and hazard burn timer, and check game-over (`hp <= 0`).
6. Update `LightPool` (assigning the closest `MAX_DYNAMIC_LIGHTS` glowing entities), `HUD`, `Minimap`, and `CameraController`.

## Key design constraints

- **Collision masks (`config.Masks`)** separate `PLAYER`, `ORB`, `HAZARD`, `ENEMY`, `WALL`, `FLOOR`, and `PROJECTILE`. Wall pushing uses `CollisionHandlerPusher` (not `FluidPusher`, which misses `CollisionBox` into-solids in Panda3D 1.10).
- **Dynamic lighting** uses a fixed `LightPool` attached once to `render` so Panda3D's auto-shader (`setShaderAuto()`) never recompiles on spawn, kill, or pickup.
- **Unit-test boundary** — Pure-logic components (`ScoreTracker`, `DifficultyTracker`, `DungeonLayout`, `Enemy` FSM states, `smooth_damp`, and `save.py`) run under `python -m unittest` / `pytest` without opening a Panda3D window.
