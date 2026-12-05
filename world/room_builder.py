from panda3d.core import (
    NodePath, CollisionNode, CollisionBox, Point3, Vec3, Vec4,
    GeomVertexFormat, GeomVertexData, GeomVertexWriter,
    Geom, GeomTriangles, GeomNode, Material,
)
from config import Masks, ROOM_SIZE, WALL_HEIGHT, WALL_THICKNESS, DOOR_WIDTH


def make_box_geom(name, hx, hy, hz):
    fmt = GeomVertexFormat.getV3n3()
    vdata = GeomVertexData(name, fmt, Geom.UHStatic)
    vertex = GeomVertexWriter(vdata, "vertex")
    normal = GeomVertexWriter(vdata, "normal")

    faces = [
        (Vec3(0, 0, 1), [(-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]),
        (Vec3(0, 0, -1), [(-hx, hy, -hz), (hx, hy, -hz), (hx, -hy, -hz), (-hx, -hy, -hz)]),
        (Vec3(0, 1, 0), [(-hx, hy, -hz), (-hx, hy, hz), (hx, hy, hz), (hx, hy, -hz)]),
        (Vec3(0, -1, 0), [(hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz), (-hx, -hy, -hz)]),
        (Vec3(1, 0, 0), [(hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz), (hx, -hy, hz)]),
        (Vec3(-1, 0, 0), [(-hx, hy, -hz), (-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz)]),
    ]

    for n, corners in faces:
        for c in corners:
            vertex.addData3(*c)
            normal.addData3(n)

    tris = GeomTriangles(Geom.UHStatic)
    for i in range(6):
        b = i * 4
        tris.addVertices(b, b + 1, b + 2)
        tris.addVertices(b, b + 2, b + 3)

    geom = Geom(vdata)
    geom.addPrimitive(tris)
    node = GeomNode(name)
    node.addGeom(geom)
    return node


def make_material(color):
    mat = Material()
    mat.setDiffuse(Vec4(*color, 1))
    mat.setAmbient(Vec4(*color, 1))
    return mat


FLOOR_MAT = None
WALL_MAT = None


def _get_materials():
    global FLOOR_MAT, WALL_MAT
    if FLOOR_MAT is None:
        FLOOR_MAT = make_material((0.35, 0.30, 0.25))
        WALL_MAT = make_material((0.55, 0.50, 0.45))
    return FLOOR_MAT, WALL_MAT


def build_room(parent, gx, gy, openings):
    """Build a room at grid position (gx, gy) with doorways on the given sides.

    openings: set of "N", "S", "E", "W" indicating which sides have doors.
    """
    floor_mat, wall_mat = _get_materials()
    hs = ROOM_SIZE / 2
    wx = gx * ROOM_SIZE
    wy = gy * ROOM_SIZE

    root = parent.attachNewNode(f"room_{gx}_{gy}")
    root.setPos(wx, wy, 0)

    # visual geometry lives in its own subtree so it can be flattened into a
    # couple of draw calls without the flatten touching the collision solids
    visual = root.attachNewNode("visual")

    # floor
    floor_geom = make_box_geom("floor", hs, hs, 0.05)
    floor_np = visual.attachNewNode(floor_geom)
    floor_np.setPos(0, 0, -0.05)
    floor_np.setMaterial(floor_mat)

    floor_col = CollisionNode("floor")   # shared name so one event catches all
    floor_col.addSolid(CollisionBox(Point3(0, 0, -0.05), hs, hs, 0.05))
    floor_col.setIntoCollideMask(Masks.FLOOR)
    floor_col.setFromCollideMask(Masks.EMPTY)
    root.attachNewNode(floor_col)

    # walls
    wh = WALL_HEIGHT / 2
    wt = WALL_THICKNESS / 2

    for side in ("N", "S", "E", "W"):
        for seg in _wall_segments(side, hs, wh, wt, side in openings):
            _place_wall(visual, root, seg, wall_mat)

    # merge the room's ~9 static geoms into as few draw calls as possible —
    # the dungeon grows without bound, so per-room cost has to stay flat
    visual.flattenStrong()
    return root


def _wall_segments(side, hs, wh, wt, has_door):
    """Return 1 solid wall box or 2 flanking door segments for a room side."""
    tag = side.lower()
    horizontal = side in ("N", "S")
    fixed = hs if side in ("N", "E") else -hs

    def _entry(name, span_pos, span_half):
        if horizontal:
            return (name, span_pos, fixed, wh, span_half, wt, wh)
        return (name, fixed, span_pos, wh, wt, span_half, wh)

    if not has_door:
        return [_entry(f"wall_{tag}", 0, hs)]

    dh = DOOR_WIDTH / 2
    seg_len = (ROOM_SIZE - DOOR_WIDTH) / 4
    offset = dh + seg_len
    return [
        _entry(f"wall_{tag}_l", -offset, seg_len),
        _entry(f"wall_{tag}_r", offset, seg_len),
    ]


def _place_wall(visual, col_parent, seg, mat):
    """Wall segment: geometry under ``visual`` (flattened later), collision
    under ``col_parent`` so the flatten never touches its transform."""
    name, px, py, pz, hx, hy, hz = seg

    geom = make_box_geom(name, hx, hy, hz)
    np = visual.attachNewNode(geom)
    np.setPos(px, py, pz)
    np.setMaterial(mat)

    col = CollisionNode("wall")   # shared name so one event catches all walls
    col.addSolid(CollisionBox(Point3(0, 0, 0), hx, hy, hz))
    col.setIntoCollideMask(Masks.WALL)
    col.setFromCollideMask(Masks.EMPTY)
    col_np = col_parent.attachNewNode(col)
    col_np.setPos(px, py, pz)
