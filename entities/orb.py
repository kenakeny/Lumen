from panda3d.core import Vec3, Vec4, CollisionSphere, CollisionNode
from config import Masks


# collision-node name doubles as the event name ("player-into-<name>"), so the
# two kinds route to different App handlers with no extra bookkeeping
KINDS = {
    "score": {
        "node_name": "orb",
        "color": Vec4(0.2, 0.8, 1.0, 1.0),
        "light": Vec4(0.2, 0.6, 1.0, 1.0),
    },
    "heal": {
        "node_name": "health",
        "color": Vec4(0.3, 1.0, 0.4, 1.0),
        "light": Vec4(0.2, 1.0, 0.4, 1.0),
    },
}


class Orb:
    def __init__(self, app, position, kind="score"):
        self.app = app
        self.collected = False
        self.kind = kind
        spec = KINDS[kind]

        self.node = app.loader.loadModel("models/smiley")
        self.node.reparentTo(app.render)
        self.node.setScale(0.4)
        self.node.setPos(position)
        self.node.setTextureOff(1)
        self.node.setColor(spec["color"])

        self.light_color = spec["light"]
        self.light_attenuation = (1, 0, 0.5)

        self._spin = self.node.hprInterval(2.0, Vec3(360, 0, 0))
        self._spin.loop()

        # collision
        col_node = CollisionNode(spec["node_name"])
        col_node.addSolid(CollisionSphere(0, 0, 0, 1))
        col_node.setFromCollideMask(Masks.EMPTY)
        col_node.setIntoCollideMask(Masks.ORB)
        self.col_np = self.node.attachNewNode(col_node)

    def light_spec(self):
        return (self.node.getPos(), self.light_color, self.light_attenuation)

    def destroy(self):
        self.collected = True
        if self._spin:
            self._spin.finish()
            self._spin = None
        self.col_np.removeNode()
        self.node.removeNode()
