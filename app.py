import random
from direct.showbase.ShowBase import ShowBase
import panda3d.core as p3d
from player.player import Player
from player.camera_controller import CameraController
from entities.orb import Orb
from entities.enemy import Enemy
from entities.hazard import HazardZone
from systems.collision_manager import CollisionManager
from systems.combat import CombatSystem
from systems.audio import AudioManager
from systems.scoring import ScoreTracker
from systems.difficulty import DifficultyTracker
from systems.save import load_high_score, save_high_score
from ui.hud import HUD
from ui.minimap import Minimap
from ui.menu import MainMenu, PauseMenu
from world.dungeon import Dungeon
from world.lighting import setup_lighting, LightPool
from config import (
    ENEMY_DAMAGE, ENEMY_DAMAGE_COOLDOWN,
    HAZARD_DAMAGE_PER_SEC, HAZARD_MAX, ROOM_SIZE,
    ORB_INITIAL_COUNT, ORB_MAX, ORB_SPAWN_INTERVAL,
    ENEMY_INITIAL_COUNT,
    SPAWN_MARGIN, ENEMY_SPAWN_SAFE_DIST,
    PLAYER_MAX_HP, HEAL_ORB_CHANCE, HEAL_AMOUNT,
)


class App(ShowBase):
    def __init__(self):
        super().__init__()
        self.disableMouse()

        props = p3d.WindowProperties()
        props.setTitle("Lumen")
        props.setSize(1024, 720)
        self.win.requestProperties(props)

        setup_lighting(self.render)

        # audio is persistent across games; ambient loop plays under the menu too
        self.audio = AudioManager(self)
        self.audio.start_music()

        # show the menu first; the game world and loop start on "Start"
        self._started = False
        self.high_score = load_high_score()
        self.menu = MainMenu(
            self, on_start=self._start_game, high_score=self.high_score)

    def _start_game(self):
        if self._started:
            return
        self._started = True
        self.paused = False
        self.pause_menu = None

        self.collision_mgr = CollisionManager(self)
        self.light_pool = LightPool(self.render)
        self.scoring = ScoreTracker()
        self.difficulty = DifficultyTracker()
        self._enemy_dmg_cooldown = 0.0
        self._hazard_timer = 0.0
        self._in_hazard = False

        self._setup_world()

        self.hud = HUD(self)
        self.minimap = Minimap(self)
        self.combat = CombatSystem(self)

        self.collision_mgr.accept("player-into-orb", self._on_orb_collected)
        self.collision_mgr.accept("player-into-health", self._on_heal_collected)
        self.collision_mgr.accept("player-into-enemy", self._on_enemy_hit)
        self.collision_mgr.accept("projectile-into-enemy", self.combat.on_hit)
        self.collision_mgr.accept("projectile-into-wall", self.combat.on_environment)
        self.collision_mgr.accept("projectile-into-floor", self.combat.on_environment)
        self.collision_mgr.accept("player-into-hazard", self._on_hazard)
        self.collision_mgr.accept("player-again-hazard", self._on_hazard)
        self.accept("escape", self._toggle_pause)
        self._debug_view = False
        self.accept("f3", self._toggle_debug_view)

        self.taskMgr.add(self._update, "game_update")

    # --- pause / teardown / game over --------------------------------------

    def _toggle_debug_view(self):
        """F3: visualize live collisions + show the FPS meter (dev aid)."""
        self._debug_view = not self._debug_view
        if self._debug_view:
            self.collision_mgr.traverser.showCollisions(self.render)
        else:
            self.collision_mgr.traverser.hideCollisions()
        self.setFrameRateMeter(self._debug_view)

    def _toggle_pause(self):
        if not self._started:
            return
        if self.paused:
            self._resume()
        else:
            self._pause()

    def _pause(self):
        self.paused = True
        self.cam_controller.set_captured(False)   # free the cursor for the menu
        self.pause_menu = PauseMenu(
            self, on_resume=self._resume, on_quit=self._quit_to_menu)

    def _resume(self):
        if self.pause_menu:
            self.pause_menu.destroy()
            self.pause_menu = None
        self.paused = False
        self.combat.require_trigger_release()
        self.cam_controller.set_captured(True)

    def _quit_to_menu(self):
        self._teardown_game()
        self.menu = MainMenu(
            self, on_start=self._start_game, high_score=self.high_score)

    def _game_over(self):
        score = self.scoring.score
        self.high_score = save_high_score(score)   # persists if it's a new best
        self._teardown_game()
        self.menu = MainMenu(
            self, on_start=self._start_game, high_score=self.high_score,
            message=f"You died    Score: {score}")

    def _teardown_game(self):
        self.taskMgr.remove("game_update")
        self.ignore("player-into-orb")
        self.ignore("player-into-health")
        self.ignore("player-into-enemy")
        self.ignore("projectile-into-enemy")
        self.ignore("projectile-into-wall")
        self.ignore("projectile-into-floor")
        self.ignore("player-into-hazard")
        self.ignore("player-again-hazard")
        self.ignore("escape")
        self.ignore("f3")
        if self._debug_view:
            self._toggle_debug_view()   # leave no collision overlay behind

        if self.pause_menu:
            self.pause_menu.destroy()
            self.pause_menu = None
        self.paused = False

        for o in self.orbs:
            if not o.collected:
                o.destroy()
        for e in self.enemies:
            if e.alive:
                e.destroy()
        for h in self.hazards:
            if h.active:
                h.destroy()
        self.orbs.clear()
        self.enemies.clear()
        self.hazards.clear()

        self.combat.destroy()
        self.collision_mgr.destroy()
        self.light_pool.destroy()
        self.cam_controller.destroy()   # also releases the mouse
        self.player.destroy()
        self.dungeon.destroy()
        self.minimap.destroy()
        self.hud.destroy()
        self._started = False

    def _setup_world(self):
        self.dungeon = Dungeon(self)

        self.player = Player(self)
        self.player.node.setPos(self.dungeon.get_spawn_pos())
        self.collision_mgr.register_from_collider(self.player.col_np)
        self.collision_mgr.register_pusher(self.player.push_np, self.player.node)
        self.collision_mgr.register_ray(self.player.ray_np)

        self.cam_controller = CameraController(self, self.player.node)

        room_centers = self.dungeon.get_room_centers()
        spawn_room = self.dungeon.get_spawn_pos()
        self.non_spawn = [c for c in room_centers
                          if abs(c.x - spawn_room.x) > 1 or abs(c.y - spawn_room.y) > 1]

        self.orbs = []
        for _ in range(ORB_INITIAL_COUNT):
            self._spawn_orb()

        self.enemies = []
        for _ in range(ENEMY_INITIAL_COUNT):
            center = random.choice(self.non_spawn)
            self.enemies.append(self._make_enemy(self._scatter_in_room(center), center))

        self.hazards = []
        hazard_count = max(1, len(self.non_spawn) // 4)
        for center in random.sample(self.non_spawn, min(hazard_count, len(self.non_spawn))):
            self.hazards.append(HazardZone(self, center))

        self._orb_spawn_timer = 0.0
        self._enemy_spawn_timer = 0.0
        # rooms the player has stepped into; entering a fresh one grows the dungeon
        self._visited_cells = {self.dungeon.cell_of(self.player.node.getPos())}

    def _scatter_in_room(self, center):
        """Random point inside a room, kept away from the walls."""
        hs = ROOM_SIZE / 2 - SPAWN_MARGIN
        return p3d.Point3(
            center.x + random.uniform(-hs, hs),
            center.y + random.uniform(-hs, hs),
            center.z,
        )

    def _random_orb_kind(self):
        return "heal" if random.random() < HEAL_ORB_CHANCE else "score"

    def _spawn_orb(self):
        center = random.choice(self.non_spawn)
        self.orbs.append(
            Orb(self, self._scatter_in_room(center), self._random_orb_kind()))

    def _make_enemy(self, position, center):
        """Spawn an enemy at the current difficulty's speed."""
        return Enemy(self, position, center,
                     speed_scale=self.difficulty.enemy_speed_scale)

    def _populate_room(self, center):
        """Stock a freshly grown room: a couple of orbs, usually an enemy, and
        the occasional hazard — so new territory is worth (and risky) to enter.
        Respects the same live caps as the timed spawners."""
        for _ in range(random.randint(1, 2)):
            if len(self.orbs) < ORB_MAX:
                self.orbs.append(
                    Orb(self, self._scatter_in_room(center), self._random_orb_kind()))
        if len(self.enemies) < self.difficulty.enemy_max and random.random() < 0.6:
            self.enemies.append(self._make_enemy(self._scatter_in_room(center), center))
        if len(self.hazards) < HAZARD_MAX and random.random() < 0.15:
            self.hazards.append(HazardZone(self, center))

    def _spawn_enemy(self):
        # prefer rooms that aren't right on top of the player
        player_pos = self.player.node.getPos()
        far = [c for c in self.non_spawn
               if (c - player_pos).lengthSquared() > ENEMY_SPAWN_SAFE_DIST ** 2]
        center = random.choice(far or self.non_spawn)
        self.enemies.append(self._make_enemy(self._scatter_in_room(center), center))

    def _update_spawns(self, dt):
        # drop dead/collected entries so the lists don't grow unbounded
        self.enemies = [e for e in self.enemies if e.alive]
        self.orbs = [o for o in self.orbs if not o.collected]

        self._orb_spawn_timer += dt
        if self._orb_spawn_timer >= ORB_SPAWN_INTERVAL:
            self._orb_spawn_timer = 0.0
            if len(self.orbs) < ORB_MAX:
                self._spawn_orb()

        self._enemy_spawn_timer += dt
        if self._enemy_spawn_timer >= self.difficulty.enemy_spawn_interval:
            self._enemy_spawn_timer = 0.0
            if len(self.enemies) < self.difficulty.enemy_max:
                self._spawn_enemy()

    def _on_orb_collected(self, entry):
        orb_np = entry.getIntoNodePath().getParent()
        for orb in self.orbs:
            if not orb.collected and orb.node == orb_np:
                orb.destroy()
                points = self.scoring.add_orb()
                self.audio.play("orb_pickup")
                self.hud.show_feedback(
                    f"+{points}!",
                    color=(0.2, 0.8, 1.0, 1),
                )
                break

    def _on_heal_collected(self, entry):
        orb_np = entry.getIntoNodePath().getParent()
        for orb in self.orbs:
            if not orb.collected and orb.node == orb_np:
                orb.destroy()
                self.player.heal(HEAL_AMOUNT)
                self.audio.play("orb_pickup")
                self.hud.show_feedback(
                    f"+{HEAL_AMOUNT} HP",
                    color=(0.3, 1.0, 0.4, 1),
                )
                break

    def _on_enemy_hit(self, entry):
        if self._enemy_dmg_cooldown > 0:
            return
        self.player.take_damage(ENEMY_DAMAGE)
        self._enemy_dmg_cooldown = ENEMY_DAMAGE_COOLDOWN
        self.audio.play("ouch")
        self.cam_controller.add_shake(0.4)
        self.hud.show_feedback("Ouch!", color=(1, 0.2, 0.2, 1))

        enemy_pos = entry.getIntoNodePath().getParent().getPos()
        player_pos = self.player.node.getPos()
        knockback = player_pos - enemy_pos
        knockback.z = 0
        if knockback.lengthSquared() > 0:
            knockback.normalize()
        else:
            knockback = p3d.Vec3(0, 1, 0)
        self.player.apply_knockback(knockback)

    def _on_hazard(self, entry):
        """Fired by the collision handler's 'again' pattern every frame the
        player overlaps a hazard, same as orb/enemy contacts go through the
        collision system rather than a manual position check."""
        self._in_hazard = True

    def _update(self, task):
        if self.paused:
            return task.cont

        # clamp at the source so a frame hitch (e.g. a room being built) can't
        # feed a huge dt to enemies/projectiles/camera and teleport everything
        dt = min(globalClock.getDt(), 0.05)

        self.player.update(dt, self.cam_controller.yaw)

        player_pos = self.player.node.getPos()

        # the dungeon expands as you explore: first visit to a room sprouts a
        # new room off it (if it has a free side) and opens a doorway to it.
        # Exploration also drives the difficulty level up.
        cell = self.dungeon.cell_of(player_pos)
        if cell in self.dungeon.cells and cell not in self._visited_cells:
            self._visited_cells.add(cell)
            leveled_up = self.difficulty.room_explored()
            new_center = self.dungeon.expand_from(cell)
            if new_center is not None:
                self.non_spawn.append(new_center)
                self.audio.play("rumble")
                self._populate_room(new_center)
            if leveled_up:
                self.hud.show_feedback(
                    f"Level {self.difficulty.level}!",
                    color=(1, 0.9, 0.3, 1), duration=2.0,
                )

        for enemy in self.enemies:
            enemy.update(dt, player_pos)

        self.combat.update(dt)
        self.scoring.update(dt)   # combo chain expires if kills stop landing
        self._update_spawns(dt)

        self.collision_mgr.traverse()

        ground_z = self.collision_mgr.get_ground_z()
        if ground_z is not None:
            self.player.apply_ground(ground_z)
        else:
            self.player.start_falling()

        if self._enemy_dmg_cooldown > 0:
            self._enemy_dmg_cooldown -= dt

        # _in_hazard is set by the hazard 'again' collision event, which the
        # event manager dispatches at the start of the frame — so consume the
        # flag here, then clear it for the next dispatch.
        if self._in_hazard:
            self._hazard_timer += dt
            if self._hazard_timer >= 0.5:
                self.player.take_damage(int(HAZARD_DAMAGE_PER_SEC * self._hazard_timer))
                self._hazard_timer = 0.0
                self.audio.play("ouch")
                self.cam_controller.add_shake(0.2)
                self.hud.show_feedback("Burning!", color=(1, 0.4, 0.0, 1))
        else:
            self._hazard_timer = 0.0
        self._in_hazard = False

        if self.player.hp <= 0:
            self._game_over()
            return task.done

        light_sources = [
            *(o.light_spec() for o in self.orbs if not o.collected),
            *(e.light_spec() for e in self.enemies if e.alive),
            *(h.light_spec() for h in self.hazards if h.active),
        ]
        self.light_pool.update(player_pos, light_sources)

        self.hud.update(self.player.hp, PLAYER_MAX_HP, self.scoring.score,
                        self.difficulty.level, self.scoring.multiplier)
        self.minimap.update(dt)
        self.cam_controller.update(dt)
        return task.cont
