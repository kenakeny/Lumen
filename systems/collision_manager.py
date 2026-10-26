from panda3d.core import (
    CollisionTraverser, CollisionHandlerEvent,
    CollisionHandlerPusher, CollisionHandlerQueue,
    CollisionSegment, CollisionNode,
)
from config import Masks


class CollisionManager:
    def __init__(self, app):
        self.app = app
        self.traverser = CollisionTraverser()

        # event handler for triggers (orb pickup, hazards)
        self.handler = CollisionHandlerEvent()
        self.handler.addInPattern("%fn-into-%in")
        # fires every frame the overlap persists (used for hazard burn ticks)
        self.handler.addAgainPattern("%fn-again-%in")

        # NOTE: must be the discrete pusher — CollisionHandlerFluidPusher does
        # not detect CollisionBox into-solids in Panda3D 1.10, so the player
        # passes straight through the (box-based) walls.
        self.pusher = CollisionHandlerPusher()
        self.pusher.setHorizontal(True)

        # queue handler for ground ray
        self.ray_queue = CollisionHandlerQueue()

        # shared wall-occlusion ray for enemy line-of-sight queries
        los_node = CollisionNode("los_seg")
        self._los_seg = CollisionSegment(0, 0, 0, 0, 0, 1)
        los_node.addSolid(self._los_seg)
        los_node.setFromCollideMask(Masks.WALL)
        los_node.setIntoCollideMask(Masks.EMPTY)
        self._los_np = app.render.attachNewNode(los_node)
        self._los_trav = CollisionTraverser("los_trav")
        self._los_queue = CollisionHandlerQueue()
        self._los_trav.addCollider(self._los_np, self._los_queue)

    def register_from_collider(self, col_np):
        self.traverser.addCollider(col_np, self.handler)

    def register_pusher(self, col_np, target_np):
        self.pusher.addCollider(col_np, target_np)
        self.traverser.addCollider(col_np, self.pusher)

    def register_ray(self, ray_np):
        self.traverser.addCollider(ray_np, self.ray_queue)

    def unregister(self, col_np):
        """Drop a collider so the traverser stops touching a removed node."""
        self.traverser.removeCollider(col_np)

    def unregister_pusher(self, col_np):
        self.pusher.removeCollider(col_np)
        self.traverser.removeCollider(col_np)

    def traverse(self):
        self.traverser.traverse(self.app.render)

    def get_ground_z(self):
        if self.ray_queue.getNumEntries() == 0:
            return None
        self.ray_queue.sortEntries()
        entry = self.ray_queue.getEntry(0)
        return entry.getSurfacePoint(self.app.render).z

    def has_line_of_sight(self, start, end):
        """Return True if no wall blocks the segment from ``start`` to ``end``."""
        if (end - start).lengthSquared() < 1e-6:
            return True
        self._los_seg.setPointA(start)
        self._los_seg.setPointB(end)
        self._los_trav.traverse(self.app.render)
        return self._los_queue.getNumEntries() == 0

    def destroy(self):
        self._los_np.removeNode()

    def accept(self, pattern, callback):
        self.app.accept(pattern, callback)
