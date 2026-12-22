# Lumen

[![CI](https://github.com/kenakeny/Lumen/actions/workflows/ci.yml/badge.svg)](https://github.com/kenakeny/Lumen/actions/workflows/ci.yml)

A top-down-ish twin-stick dungeon crawler built with [Panda3D](https://www.panda3d.org/).
Explore a procedurally generated dungeon that keeps growing as you explore — stepping
into a new room can open a doorway to one that wasn't there before. Grab glowing orbs
for score, dodge hazards, and gun down enemies that hunt you down.

## Gameplay

- **Orbs** — collect the blue ones for points. Green ones restore health.
- **Enemies** — patrol their rooms until they spot you, then give chase. Shoot
  them down before they reach you. They keep spawning over time, so it never
  fully clears out.
- **Combos** — chain kills within a few seconds of each other and each one is
  worth more than the last (up to x5). Let the chain lapse and it resets.
- **Levels** — every few rooms you explore raises the level: more enemies,
  spawning faster, moving quicker. Exploring is how you score, but it's also
  what turns up the heat.
- **Hazards** — glowing floor zones that burn you while you stand in them.
- **Score** — earned from orbs and kills, shown on the HUD alongside your health.
  Your best score is saved between runs and shown on the main menu.

## Controls

| Input | Action |
| --- | --- |
| **W A S D** | Move (relative to where you're aiming) |
| **Mouse** | Aim / look, the camera and crosshair follow the mouse |
| **Left click** | Shoot |
| **Mouse wheel** | Zoom in / out |
| **Space** | Jump |
| **Shift** | Sprint |
| **F3** | Debug overlay (collision visualization + FPS meter) |

Aiming, facing, and movement are all driven by the camera's forward direction, so the crosshair always marks exactly where your shots go including up and down when you tilt the view.

## Requirements

- Python 3.10+
- [Panda3D](https://www.panda3d.org/) 1.10+

## Running

```bash
# install dependencies (just Panda3D)
pip install -r requirements.txt

# launch the game
python main.py
```

## Tests

The pure-logic pieces (camera smoothing, scoring/combos, difficulty scaling,
high-score persistence, dungeon layout, enemy state machine) are covered by unit
tests. They run headless (no window or GPU), and CI runs them on every push and
pull request to `main`. From the repo root:

```bash
python -m unittest        # or, as CI does: pytest tests -q
```

## Project layout

| Path | What's in it |
| --- | --- |
| `app.py` | Main `App` class — wires everything together and runs the game loop |
| `config.py` | Tunable constants (speeds, camera, spawning, collision masks) |
| `player/` | Player movement, the follow/aim camera |
| `world/` | Dungeon generation, rooms, lighting |
| `entities/` | Orbs, enemies, hazards |
| `systems/` | Collision, combat, scoring, difficulty, audio, save |
| `ui/` | HUD and menus |
| `utils/` | Math helpers |
| `tests/` | Unit tests |

## Credits

Models:

1. [Wezu's p3d_samples](https://github.com/wezu/p3d_samples/tree/master/models), the amazing Panda-Chan model.
2. [ArsThaumaturgis's PandaSampleModels](https://github.com/ArsThaumaturgis/PandaSampleModels), other models like the walls of the dungeon  

Audio:
1. Obtaining orb sound: Item Get Inorganic.wav by SilverIllusionist -- https://freesound.org/s/411171/ -- License: Attribution 4.0
2. Shoot sound: Laser FX #3 by danlucaz -- https://freesound.org/s/517763/ -- License: Creative Commons 0
3. Damage sound effect: Damage sound effect by Raclure -- https://freesound.org/s/458867/ -- License: Creative Commons 0
4. Ouch: Ouch ! by Legnalegna55 -- https://freesound.org/s/547344/ -- License: Creative Commons 0
5. Room spawn: Earthquake M4 seismic sound by gfarge -- https://freesound.org/s/815484/ -- License: Attribution NonCommercial 4.0
6. Ambient music: Ambient electronic music 001 by frankum -- https://freesound.org/s/328368/ -- License: Attribution 4.0
## License

Released under the [MIT License](LICENSE).
