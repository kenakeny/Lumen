import random
from panda3d.core import (
    Vec3, Point3, NodePath, WindowProperties,
    CollisionTraverser, CollisionSegment, CollisionNode, CollisionHandlerQueue,
)
from math import sin, cos, radians, exp
from config import (
    CAM_DISTANCE, CAM_HEIGHT, CAM_ELEV, CAM_ELEV_MIN, CAM_ELEV_MAX,
    CAM_SENSITIVITY, CAM_DAMPING, Masks,
)
from utils.math_utils import smooth_damp


class CameraController:
    def __init__(self, app, target_node):
        self.app = app
        self.target = target_node
        self.distance = CAM_DISTANCE
        self.height = CAM_HEIGHT
        self.damping = CAM_DAMPING
        self._cur_distance = CAM_DISTANCE   # smoothed stand-off, shrinks at walls
        self._dist_vel = 0.0                # smooth_damp velocity state
        self._occlude_deadband = 1.5        # ignore walls that block less than this

        self.yaw = 0.0
        self.elev = CAM_ELEV          # view elevation: negative looks down, positive up
        self.elev_min = CAM_ELEV_MIN
        self.elev_max = CAM_ELEV_MAX
        self.mouse_sens = CAM_SENSITIVITY

        self.zoom_min = 5.0
        self.zoom_max = 40.0
        self.zoom_step = 2.0

        self._look_ready = False
        self._shake = 0.0     # decaying impact-shake amplitude

        # hide the OS cursor; the HUD crosshair is the aim marker now
        self._captured = True
        props = WindowProperties()
        props.setCursorHidden(True)
        app.win.requestProperties(props)

        self._dummy = NodePath("cam_dummy")
        self._dummy.reparentTo(app.render)

        # segment from the player to the camera, used to pull the camera in
        # front of any wall that would otherwise block the view
        seg_node = CollisionNode("cam_seg")
        self._cam_seg = CollisionSegment(0, 0, 0, 0, 0, 1)
        seg_node.addSolid(self._cam_seg)
        seg_node.setFromCollideMask(Masks.WALL)
        seg_node.setIntoCollideMask(Masks.EMPTY)
        self._cam_seg_np = app.render.attachNewNode(seg_node)
        self._cam_trav = CollisionTraverser("cam_trav")
        self._cam_queue = CollisionHandlerQueue()
        self._cam_trav.addCollider(self._cam_seg_np, self._cam_queue)

        # Mouse-look: moving the mouse steers the camera (and therefore aim,
        # since aim = camera-forward). Wheel zooms.
        app.accept("wheel_up", self._zoom_in)
        app.accept("wheel_down", self._zoom_out)

    def get_forward(self):
        """Camera forward flattened to the ground plane, normalized.

        The single source of truth for facing/aim/movement. It depends only on
        the orbit yaw (pitch cancels when flattened to XY), so it stays correct
        during a right-drag orbit and after release with no special-casing, and
        avoids the jitter you'd get from reading the smoothed camera transform.
        """
        rad = radians(self.yaw)
        return Vec3(sin(rad), cos(rad), 0)

    def get_aim_dir(self):
        """Full 3D direction the crosshair (screen center) points, built
        directly from yaw + elevation. The camera is oriented along this, so
        bullets fired down it go exactly where the crosshair is, up or down."""
        yaw_rad, e = radians(self.yaw), radians(self.elev)
        return Vec3(
            sin(yaw_rad) * cos(e),
            cos(yaw_rad) * cos(e),
            sin(e),
        )

    def add_shake(self, amount=0.35):
        """Kick off (or stack onto) a brief impact shake, capped so repeated
        hits never turn the view into soup."""
        self._shake = min(self._shake + amount, 0.8)

    def _zoom_in(self):
        if not self._captured:
            return
        self.distance = max(self.zoom_min, self.distance - self.zoom_step)

    def _zoom_out(self):
        if not self._captured:
            return
        self.distance = min(self.zoom_max, self.distance + self.zoom_step)

    def set_captured(self, captured):
        """Capture (hide + lock) or release the mouse — released for menus."""
        self._captured = captured
        props = WindowProperties()
        props.setCursorHidden(captured)
        self.app.win.requestProperties(props)
        if captured:
            self._look_ready = False   # don't jump on re-capture

    def destroy(self):
        self.app.ignore("wheel_up")
        self.app.ignore("wheel_down")
        self.set_captured(False)
        self._dummy.removeNode()
        self._cam_seg_np.removeNode()

    def _mouselook(self):
        """Rotate the camera from raw mouse motion, recentering the pointer
        each frame so it never hits the window edge (FPS-style mouse-look)."""
        if not self._captured:
            return
        win = self.app.win
        cx, cy = win.getXSize() // 2, win.getYSize() // 2
        ptr = win.getPointer(0)
        x, y = ptr.getX(), ptr.getY()
        if not win.movePointer(0, cx, cy):
            return                       # pointer outside window; skip this frame
        if not self._look_ready:
            self._look_ready = True      # first frame just centers, no jump
            return
        self.yaw += (x - cx) * self.mouse_sens
        # mouse up (y < center) raises the view; clamp to the aim range
        self.elev = max(
            self.elev_min,
            min(self.elev_max, self.elev + (cy - y) * self.mouse_sens),
        )

    def _wall_occlusion(self, look_target, desired_pos):
        """If a wall sits between the player and the desired camera spot,
        return a point just in front of that wall; otherwise None."""
        self._cam_seg.setPointA(look_target)
        self._cam_seg.setPointB(desired_pos)
        self._cam_trav.traverse(self.app.render)
        if self._cam_queue.getNumEntries() == 0:
            return None
        self._cam_queue.sortEntries()
        hit = self._cam_queue.getEntry(0).getSurfacePoint(self.app.render)
        to_hit = hit - look_target
        d = to_hit.length()
        if d < 0.01:
            return None
        to_hit *= max(d - 0.6, 0.5) / d   # back off from the wall to avoid clipping
        return Point3(look_target + to_hit)

    def update(self, dt):
        self._mouselook()

        target_pos = self.target.getPos()
        look_target = target_pos + Vec3(0, 0, self.height)

        # camera sits behind the player along the aim line and looks straight
        # down it, so screen-center == aim direction at any elevation
        forward = self.get_aim_dir()

        # How far back the camera wants to sit. If a wall is in the way we
        # shorten the stand-off distance instead of snapping the camera
        # sideways, so the view stays on the aim line and never jumps.
        full_pos = Point3(look_target - forward * self.distance)
        occ_pos = self._wall_occlusion(look_target, full_pos)
        target_dist = self.distance
        if occ_pos is not None:
            hit_dist = (occ_pos - look_target).length()
            # Only react to walls that meaningfully block the shot. Grazing a
            # corner (a small shortening) is ignored so the camera doesn't
            # constantly twitch its distance in tight rooms.
            if hit_dist < self.distance - self._occlude_deadband:
                target_dist = hit_dist

        # Ease the stand-off toward the target with a critically-damped spring
        # (smooth_damp): pull in a touch faster than we let back out, but
        # gently either way so corrections read as a slow zoom, not a lurch.
        smooth_time = 2.0 / (self.damping * (1.6 if target_dist < self._cur_distance else 0.6))
        self._cur_distance, self._dist_vel = smooth_damp(
            self._cur_distance, target_dist, self._dist_vel, smooth_time, dt)

        desired_pos = Point3(look_target - forward * self._cur_distance)
        if desired_pos.z < 0.5:          # don't sink under the floor when aiming up
            desired_pos.z = 0.5

        # Position tracks the player tightly (no follow-lag drift). Only the
        # orientation is smoothed, so turning stays fluid without the camera
        # wandering after you stop moving.
        self._dummy.setPos(desired_pos)
        self._dummy.lookAt(desired_pos + forward)
        desired_quat = self._dummy.getQuat(self.app.render)

        current_quat = self.app.camera.getQuat(self.app.render)
        # 1 - e^(-k*dt): converges the same amount per *second* at any frame
        # rate, unlike a plain damping*dt lerp factor
        t = 1.0 - exp(-self.damping * dt)
        if current_quat.dot(desired_quat) < 0:
            desired_quat = -desired_quat
        new_quat = current_quat * ((current_quat.conjugate() * desired_quat) ** t)
        new_quat.normalize()

        # impact shake offsets only the final position (never the orientation
        # path above), so aim stays true while the view judders
        if self._shake > 1e-3:
            desired_pos += Vec3(
                random.uniform(-1, 1), random.uniform(-1, 1),
                random.uniform(-1, 1)) * (self._shake * 0.25)
            self._shake *= exp(-8.0 * dt)   # framerate-independent decay
        else:
            self._shake = 0.0

        self.app.camera.setPos(desired_pos)
        self.app.camera.setQuat(self.app.render, new_quat)
