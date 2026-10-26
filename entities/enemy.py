import random
from math import atan2, degrees
from panda3d.core import Vec3, Vec4, CollisionSphere, CollisionNode
from config import Masks, ROOM_SIZE, ENEMY_SPEED, ENEMY_CHASE_SPEED
from entities.enemy_states import STATES


class Enemy:
    def __init__(self, app, position, room_center, speed_scale=1.0):
        self.app = app
        self.alive = True
        self.home = room_center
        self.patrol_target = Vec3(position)
        self.last_seen = Vec3(position)
        self._bob_timer = 0.0
        # difficulty-scaled movement; the states read these instead of the
        # config constants so late-game spawns come out faster
        self.speed = ENEMY_SPEED * speed_scale
        self.chase_speed = ENEMY_CHASE_SPEED * speed_scale

        self.node = app.loader.loadModel("models/frowney")
        self.node.reparentTo(app.render)
        self.node.setScale(0.6)
        self.node.setPos(position)
        self.node.setTextureOff(1)
        self.node.setColor(Vec4(1.0, 0.2, 0.2, 1.0))

        self.light_color = Vec4(1.0, 0.1, 0.0, 1.0)
        self.light_attenuation = (1, 0.3, 0.5)

        col_node = CollisionNode("enemy")
        col_node.addSolid(CollisionSphere(0, 0, 0, 0.8))
        col_node.setFromCollideMask(Masks.EMPTY)
        col_node.setIntoCollideMask(Masks.ENEMY)
        self.col_np = self.node.attachNewNode(col_node)

        # wall pusher so enemies can't walk through walls (same scheme as the
        # player); kept horizontal so it never fights the vertical bob
        push_node = CollisionNode("enemy_push")
        push_node.addSolid(CollisionSphere(0, 0, 0, 0.6))
        push_node.setFromCollideMask(Masks.WALL)
        push_node.setIntoCollideMask(Masks.EMPTY)
        self.push_np = self.node.attachNewNode(push_node)
        app.collision_mgr.register_pusher(self.push_np, self.node)

        self.state = None
        self.state_name = None
        self.set_state("patrol")

    # --- FSM ----------------------------------------------------------------

    def set_state(self, name):
        if self.state is not None:
            self.state.exit()
        self.state = STATES[name](self)
        self.state_name = name
        self.state.enter()

    def update(self, dt, player_pos):
        if not self.alive:
            return

        nxt = self.state.update(dt, player_pos)
        if nxt is not None and nxt != self.state_name:
            self.set_state(nxt)

        # bob up and down (purely visual); keep the body clear of the floor
        self._bob_timer += dt
        bob = 0.3 * abs((self._bob_timer % 1.0) - 0.5)
        self.node.setZ(self.home.z + bob)

    # --- helpers the states use --------------------------------------------

    def player_dist(self, player_pos):
        p = self.node.getPos()
        return Vec3(player_pos.x - p.x, player_pos.y - p.y, 0).length()

    def can_see(self, player_pos, max_range):
        """True if the player is within ``max_range`` and no wall blocks sight."""
        if self.player_dist(player_pos) >= max_range:
            return False
        p = self.node.getPos()
        start = Vec3(p.x, p.y, max(p.z, 1.0))
        end = Vec3(player_pos.x, player_pos.y, player_pos.z + 1.0)
        return self.app.collision_mgr.has_line_of_sight(start, end)

    def reset_home_here(self):
        """Adopt the current room center as home (recovery if return gets wedged)."""
        p = self.node.getPos()
        gx, gy = self.app.dungeon.cell_of(p)
        self.home = Vec3(gx * ROOM_SIZE, gy * ROOM_SIZE, self.home.z)

    def dir_to(self, point):
        p = self.node.getPos()
        d = Vec3(point.x - p.x, point.y - p.y, 0)
        if d.lengthSquared() > 1e-6:
            d.normalize()
        return d

    def face(self, point):
        d = self.dir_to(point)
        if d.lengthSquared() > 1e-6:
            self.node.setH(degrees(atan2(-d.x, d.y)) + 180)

    def move_toward(self, target, speed, dt):
        """Step toward ``target`` (XY only) and face it. Returns the distance
        that remained *before* this step, so states can detect arrival."""
        pos = self.node.getPos()
        d = Vec3(target.x - pos.x, target.y - pos.y, 0)
        remaining = d.length()
        if remaining > 1e-4:
            d /= remaining
            step = min(speed * dt, remaining)
            self.node.setPos(pos.x + d.x * step, pos.y + d.y * step, pos.z)
            self.node.setH(degrees(atan2(-d.x, d.y)) + 180)
        return remaining

    def remember(self, player_pos):
        self.last_seen = Vec3(player_pos.x, player_pos.y, self.node.getZ())

    def pick_patrol_target(self):
        hs = ROOM_SIZE / 2 - 1.5
        self.patrol_target = Vec3(
            self.home.x + random.uniform(-hs, hs),
            self.home.y + random.uniform(-hs, hs),
            self.node.getZ(),
        )

    def light_spec(self):
        return (self.node.getPos(), self.light_color, self.light_attenuation)

    def destroy(self):
        self.alive = False
        self.app.collision_mgr.unregister_pusher(self.push_np)
        self.push_np.removeNode()
        self.col_np.removeNode()
        self.node.removeNode()
