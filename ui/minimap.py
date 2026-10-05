"""Compass-style radar (top-right). The player sits at the center and the world
scrolls under it; north (world +Y) is fixed up. Enemies, orbs and hazards show
as coloured blips, clipped to the ring by range."""

import math
from direct.gui.DirectGui import DirectFrame
from direct.gui.OnscreenText import OnscreenText
from panda3d.core import (
    NodePath, LineSegs, TransparencyAttrib, TextNode,
    GeomVertexFormat, GeomVertexData, GeomVertexWriter,
    GeomTriangles, Geom, GeomNode,
)

RADAR_RANGE = 45.0   # world units from player to the edge of the ring
MINIMAP_UPDATE_INTERVAL = 0.05   # 20 Hz redraw cap to avoid per-frame LineSegs rebuilds


class Minimap:
    def __init__(self, app):
        self.app = app

        self.radius = 0.22               # ring radius in aspect2d units
        self.cx, self.cz = -0.36, -0.40  # offset from the top-right corner

        # anchored to a2dTopRight so the radar hugs the corner at any window
        # aspect; everything (disc, ring, blips) shares this panel origin
        self.frame = DirectFrame(
            parent=app.a2dTopRight, frameColor=(0, 0, 0, 0),
            frameSize=(0, 0, 0, 0), pos=(self.cx, 0, self.cz),
        )
        self.frame.setBin("fixed", 0)

        disc = self._make_disc(self.radius, (0.05, 0.06, 0.09, 0.6))
        disc.reparentTo(self.frame)
        disc.setBin("fixed", 0)

        self._draw_compass()
        self._dots_np = None
        self._redraw_timer = MINIMAP_UPDATE_INTERVAL   # draw immediately on first frame

    # --- static geometry ----------------------------------------------------

    def _make_disc(self, radius, color, segments=48):
        """Filled translucent circle (triangle fan) in the aspect2d X-Z plane."""
        vdata = GeomVertexData("disc", GeomVertexFormat.getV3(), Geom.UHStatic)
        vw = GeomVertexWriter(vdata, "vertex")
        vw.addData3(0, 0, 0)
        for i in range(segments + 1):
            a = 2 * math.pi * i / segments
            vw.addData3(radius * math.cos(a), 0, radius * math.sin(a))
        tris = GeomTriangles(Geom.UHStatic)
        for i in range(1, segments + 1):
            tris.addVertices(0, i, i + 1)
        geom = Geom(vdata)
        geom.addPrimitive(tris)
        node = GeomNode("disc")
        node.addGeom(geom)
        np = NodePath(node)
        np.setColor(*color)
        np.setTransparency(TransparencyAttrib.MAlpha)
        return np

    def _draw_compass(self):
        """Ring outline, cardinal ticks and an N/E/S/W label ring."""
        r = self.radius
        ls = LineSegs("compass")
        ls.setThickness(1.6)
        ls.setColor(0.6, 0.7, 0.85, 0.9)
        seg = 64
        for i in range(seg + 1):
            a = 2 * math.pi * i / seg
            x, z = r * math.cos(a), r * math.sin(a)
            ls.moveTo(x, 0, z) if i == 0 else ls.drawTo(x, 0, z)
        # cardinal ticks
        for a in (0, 90, 180, 270):
            rad = math.radians(a)
            x, z = math.cos(rad), math.sin(rad)
            ls.moveTo(x * r * 0.86, 0, z * r * 0.86)
            ls.drawTo(x * r, 0, z * r)
        ring = self.frame.attachNewNode(ls.create())
        ring.setBin("fixed", 3)

        for label, (x, z) in (("N", (0, 1)), ("S", (0, -1)),
                              ("E", (1, 0)), ("W", (-1, 0))):
            OnscreenText(
                parent=self.frame, text=label,
                pos=(x * (r + 0.045), z * (r + 0.045) - 0.02),
                scale=0.05, fg=(0.7, 0.8, 0.95, 1),
                align=TextNode.ACenter,
            ).setBin("fixed", 3)

    # --- per-frame blips ----------------------------------------------------

    def _blip(self, ls, dx, dy, r):
        """Draw a small square at world-delta (dx,dy) from the player, scaled to
        the radar; skip anything outside the ring."""
        x = dx / RADAR_RANGE * self.radius
        z = dy / RADAR_RANGE * self.radius
        if x * x + z * z > self.radius * self.radius:
            return
        ls.moveTo(x - r, 0, z - r)
        ls.drawTo(x + r, 0, z - r)
        ls.drawTo(x + r, 0, z + r)
        ls.drawTo(x - r, 0, z + r)
        ls.drawTo(x - r, 0, z - r)

    def update(self, dt=MINIMAP_UPDATE_INTERVAL):
        self._redraw_timer += dt
        if self._redraw_timer < MINIMAP_UPDATE_INTERVAL:
            return
        self._redraw_timer = 0.0

        if self._dots_np:
            self._dots_np.removeNode()

        pp = self.app.player.node.getPos()
        ls = LineSegs("mm_dots")
        ls.setThickness(2.0)

        ls.setColor(1.0, 0.4, 0.0, 1.0)   # hazards
        for h in self.app.hazards:
            if h.active:
                p = h.node.getPos()
                self._blip(ls, p.x - pp.x, p.y - pp.y, 0.013)

        ls.setColor(1.0, 0.85, 0.2, 1.0)  # score orbs
        for o in self.app.orbs:
            if not o.collected and o.kind == "score":
                p = o.node.getPos()
                self._blip(ls, p.x - pp.x, p.y - pp.y, 0.007)

        ls.setColor(0.3, 1.0, 0.4, 1.0)   # heal orbs
        for o in self.app.orbs:
            if not o.collected and o.kind == "heal":
                p = o.node.getPos()
                self._blip(ls, p.x - pp.x, p.y - pp.y, 0.007)

        ls.setColor(1.0, 0.3, 0.3, 1.0)   # enemies
        for e in self.app.enemies:
            if e.alive:
                p = e.node.getPos()
                self._blip(ls, p.x - pp.x, p.y - pp.y, 0.009)

        # player at center + heading tick (world +Y is up on the radar)
        ls.setColor(0.4, 0.9, 1.0, 1.0)
        self._blip(ls, 0, 0, 0.011)
        fwd = self.app.cam_controller.get_forward()
        ls.moveTo(0, 0, 0)
        ls.drawTo(fwd.x * 0.05, 0, fwd.y * 0.05)

        self._dots_np = self.frame.attachNewNode(ls.create())
        self._dots_np.setBin("fixed", 2)

    def destroy(self):
        if self._dots_np:
            self._dots_np.removeNode()
        self.frame.destroy()   # takes the disc, ring and labels with it
