from direct.interval.IntervalGlobal import Sequence, LerpScaleInterval, LerpColorScaleInterval, Parallel, Func
from panda3d.core import (
    Point3, Vec3, Vec4, CollisionSphere, CollisionSegment, CollisionNode,
    MouseButton,
)
from config import Masks, PROJECTILE_SPEED, PROJECTILE_LIFETIME, SHOOT_COOLDOWN


class Projectile:
    def __init__(self, app, pos, direction):
        self.app = app
        self.direction = direction
        self.age = 0.0
        self.alive = True

        # unscaled root does the moving/colliding; only the visual model is
        # scaled. Parenting the collision node under a scaled model would
        # shrink its solids too (the sphere and the sweep would cover 0.3x
        # the distance they claim).
        self.node = app.render.attachNewNode("projectile_root")
        self.node.setPos(pos)
        self.model = app.loader.loadModel("models/smiley")
        self.model.reparentTo(self.node)
        self.model.setScale(0.3)
        self.model.setTextureOff(1)
        self.model.setColor(Vec4(1.0, 0.85, 0.2, 1.0))

        col_node = CollisionNode("projectile")
        # a bullet dies on the first thing it touches: enemy, wall, or floor.
        # The sphere gives it a generous hit radius; the segment sweeps the
        # path travelled since last frame (CCD) so a slow frame can't step the
        # bullet clean through a thin wall.
        col_node.addSolid(CollisionSphere(0, 0, 0, 0.3))
        col_node.addSolid(CollisionSegment(-direction.x * 0.01, -direction.y * 0.01,
                                           -direction.z * 0.01, 0, 0, 0))
        self._sweep_index = 1   # the segment's slot in the node's solid list
        col_node.setFromCollideMask(Masks.ENEMY | Masks.WALL | Masks.FLOOR)
        col_node.setIntoCollideMask(Masks.EMPTY)
        self.col_np = self.node.attachNewNode(col_node)

    def update(self, dt):
        if not self.alive:
            return False
        self.age += dt
        if self.age >= PROJECTILE_LIFETIME:
            return False
        step = self.direction * PROJECTILE_SPEED * dt
        self.node.setPos(self.node.getPos() + step)
        # node-local coords: the node never rotates, so pointing the segment
        # back along -step covers exactly the ground this frame skipped over.
        # Must go through modifySolid() — addSolid stores a const copy, so
        # mutating a kept Python reference would never reach the traverser.
        sweep = self.col_np.node().modifySolid(self._sweep_index)
        sweep.setPointA(Point3(-step.x, -step.y, -step.z))
        return True

    def destroy(self):
        self.alive = False
        self.app.collision_mgr.unregister(self.col_np)   # drop stale collider
        self.col_np.removeNode()
        self.node.removeNode()


class CombatSystem:
    def __init__(self, app):
        self.app = app
        self.projectiles = []
        self._active_effects = []
        self.shoot_cooldown = 0.0
        self._wait_trigger_release = False
        # Poll the mouse button each frame instead of binding the "mouse1"
        # event, so holding fires continuously and shooting works no matter
        # what else the player is doing (moving, jumping, sprinting).
        self._mw = app.mouseWatcherNode

    def require_trigger_release(self):
        """Ignore held left-click until released (prevents Resume click from firing)."""
        self._wait_trigger_release = True

    def _shoot(self):
        if self.shoot_cooldown > 0:
            return
        player = self.app.player
        direction = self.app.cam_controller.get_aim_dir()   # follows the crosshair
        if direction.lengthSquared() < 1e-6:
            return
        direction.normalize()
        spawn_pos = player.node.getPos() + Vec3(0, 0, 1) + direction * 1.0

        proj = Projectile(self.app, spawn_pos, direction)
        self.app.collision_mgr.register_from_collider(proj.col_np)
        self.projectiles.append(proj)
        self.shoot_cooldown = SHOOT_COOLDOWN
        self.app.audio.play("shoot")

    def update(self, dt):
        self.shoot_cooldown = max(0, self.shoot_cooldown - dt)
        trigger_down = self._mw.is_button_down(MouseButton.one())
        if self._wait_trigger_release:
            if not trigger_down:
                self._wait_trigger_release = False
        elif trigger_down:
            self._shoot()
        alive = []
        for p in self.projectiles:
            if p.update(dt):
                alive.append(p)
            else:
                p.destroy()
        self.projectiles = alive

    def on_hit(self, entry):
        proj_np = entry.getFromNodePath().getParent()
        enemy_np = entry.getIntoNodePath().getParent()

        # A projectile carries two solids (sphere + sweep segment), so one shot
        # can fire multiple hit events in the same frame. Only the first live
        # projectile match is allowed to deal a kill.
        hit_proj = None
        for p in self.projectiles:
            if p.alive and p.node == proj_np:
                hit_proj = p
                break
        if hit_proj is None:
            return

        hit_pos = hit_proj.node.getPos()
        hit_proj.destroy()
        self.projectiles.remove(hit_proj)
        self._spawn_hit_effect(hit_pos)

        for enemy in self.app.enemies:
            if enemy.alive and enemy.node == enemy_np:
                enemy.destroy()
                self.app.audio.play("enemy_damaged")
                # points already include the combo multiplier at kill time
                points = self.app.scoring.add_kill()
                self.app.hud.show_feedback(
                    f"+{points} Kill!",
                    color=(1, 0.5, 0.1, 1),
                )
                break

    def on_environment(self, entry):
        """Bullet struck a wall or the floor: destroy it, no damage or score."""
        proj_np = entry.getFromNodePath().getParent()
        for p in self.projectiles:
            if p.alive and p.node == proj_np:
                hit_pos = p.node.getPos()
                p.destroy()
                self.projectiles.remove(p)
                self._spawn_hit_effect(hit_pos)
                break

    def _spawn_hit_effect(self, pos):
        effect = self.app.loader.loadModel("assets/models/BambooLaser/bambooLaserHit.egg")
        effect.reparentTo(self.app.render)
        effect.setPos(pos)
        effect.setScale(0.5)
        effect.setBillboardPointEye()
        effect.setColor(Vec4(0.3, 1.0, 1.0, 1.0))

        def _cleanup(seq_ref):
            effect.removeNode()
            if seq_ref in self._active_effects:
                self._active_effects.remove(seq_ref)

        seq = Sequence(
            Parallel(
                LerpScaleInterval(effect, 0.3, 3.0, startScale=0.5),
                LerpColorScaleInterval(effect, 0.3, (1, 1, 1, 0)),
            ),
        )
        seq.append(Func(_cleanup, seq))
        self._active_effects.append(seq)
        seq.start()

    def destroy_all(self):
        for p in self.projectiles:
            p.destroy()
        self.projectiles.clear()
        for seq in list(self._active_effects):
            seq.finish()
        self._active_effects.clear()

    def destroy(self):
        self.destroy_all()
