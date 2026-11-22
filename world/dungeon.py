import random
from panda3d.core import Point3, CollisionNode, CollisionBox
from config import ROOM_SIZE, DUNGEON_ROOMS, Masks
from world.room_builder import build_room, make_box_geom, make_material


DIRECTIONS = {
    "N": (0, 1),
    "S": (0, -1),
    "E": (1, 0),
    "W": (-1, 0),
}
OPPOSITE = {"N": "S", "S": "N", "E": "W", "W": "E"}


class DungeonLayout:
    """Pure-logic dungeon grid graph (no Panda3D dependencies) so generation,
    doorway symmetry, and runtime expansion are directly unit-testable."""

    def __init__(self, initial_rooms=DUNGEON_ROOMS, room_size=ROOM_SIZE, rng=None):
        self.room_size = room_size
        self._rng = rng or random
        self.cells = set()
        self._generate(initial_rooms)

    def _generate(self, target_rooms):
        """Frontier growth: keep attaching a new room to a random existing one
        until we hit target_rooms. Every room is unique and connected to a
        neighbour, so doorways always line up."""
        start = (0, 0)
        self.cells.add(start)
        frontier = [start]

        while len(self.cells) < target_rooms and frontier:
            base = self._rng.choice(frontier)
            candidates = [
                (base[0] + dx, base[1] + dy)
                for dx, dy in DIRECTIONS.values()
                if (base[0] + dx, base[1] + dy) not in self.cells
            ]
            if not candidates:
                frontier.remove(base)   # boxed in; stop growing from here
                continue
            nxt = self._rng.choice(candidates)
            self.cells.add(nxt)
            frontier.append(nxt)

    def openings(self, gx, gy):
        return {side for side, (dx, dy) in DIRECTIONS.items()
                if (gx + dx, gy + dy) in self.cells}

    def neighbours(self, cell):
        return [
            (cell[0] + dx, cell[1] + dy)
            for dx, dy in DIRECTIONS.values()
            if (cell[0] + dx, cell[1] + dy) in self.cells
        ]

    def cell_of_xy(self, x, y):
        return (int(round(x / self.room_size)), int(round(y / self.room_size)))

    def expand_from(self, cell):
        """Grow a new room off ``cell`` in a random free direction.
        Returns the new cell tuple (gx, gy), or None if ``cell`` is boxed in."""
        if cell not in self.cells:
            return None
        options = [
            (cell[0] + dx, cell[1] + dy)
            for dx, dy in DIRECTIONS.values()
            if (cell[0] + dx, cell[1] + dy) not in self.cells
        ]
        if not options:
            return None
        new = self._rng.choice(options)
        self.cells.add(new)
        return new


class Dungeon:
    """A living dungeon: starts with DUNGEON_ROOMS rooms around the origin and
    keeps expanding while you play — ``expand_from(cell)`` grows a new room off
    an existing one and opens a doorway to it. Cell coords are unbounded."""

    def __init__(self, app):
        self.app = app
        self.layout = DungeonLayout(DUNGEON_ROOMS, ROOM_SIZE)
        self.cells = self.layout.cells
        self.room_nodes = {}
        self.root = app.render.attachNewNode("dungeon")
        self._ground_np = None
        self._ground_bounds = None

        self._build_ground()
        self._build_rooms()

    def _build_ground(self):
        """One plane under the whole dungeon (plus margin) so the gaps between
        rooms read as solid ground. Rebuilt whenever expansion outgrows it."""
        pad = 2
        xs = [c[0] for c in self.cells]
        ys = [c[1] for c in self.cells]
        bounds = (min(xs) - pad, max(xs) + pad, min(ys) - pad, max(ys) + pad)
        if bounds == self._ground_bounds:
            return
        self._ground_bounds = bounds
        if self._ground_np is not None:
            self._ground_np.removeNode()

        min_x, max_x, min_y, max_y = bounds
        cx = (min_x + max_x) / 2.0 * ROOM_SIZE
        cy = (min_y + max_y) / 2.0 * ROOM_SIZE
        hx = (max_x - min_x + 1) * ROOM_SIZE / 2.0
        hy = (max_y - min_y + 1) * ROOM_SIZE / 2.0

        geom = make_box_geom("ground", hx, hy, 0.1)
        np = self.root.attachNewNode(geom)
        np.setPos(cx, cy, -0.15)   # top at -0.05, just under the room floors
        np.setMaterial(make_material((0.10, 0.11, 0.14)))

        col = CollisionNode("floor")   # same name/mask as room floors
        col.addSolid(CollisionBox(Point3(0, 0, 0), hx, hy, 0.1))
        col.setIntoCollideMask(Masks.FLOOR)
        col.setFromCollideMask(Masks.EMPTY)
        np.attachNewNode(col)
        self._ground_np = np

    def _build_room(self, cell):
        """(Re)build one room's geometry to match the current cell layout."""
        old = self.room_nodes.get(cell)
        if old is not None:
            old.removeNode()
        self.room_nodes[cell] = build_room(
            self.root, cell[0], cell[1], self.layout.openings(*cell))

    def _build_rooms(self):
        for cell in self.cells:
            self._build_room(cell)

    # --- runtime expansion ---------------------------------------------------

    def cell_of(self, pos):
        """Grid cell containing a world position."""
        return self.layout.cell_of_xy(pos.x, pos.y)

    def expand_from(self, cell):
        """Grow a new room off ``cell`` in a random free direction. Rebuilds the
        walls of every room adjacent to the new one so doorways open up into it.
        Returns the new room's center (Point3) or None if ``cell`` is boxed in."""
        new = self.layout.expand_from(cell)
        if new is None:
            return None
        self._build_room(new)
        for neighbour in self.layout.neighbours(new):
            self._build_room(neighbour)   # reopen its wall toward the new room
        self._build_ground()
        return Point3(new[0] * ROOM_SIZE, new[1] * ROOM_SIZE, 1)

    def destroy(self):
        self.root.removeNode()

    def get_spawn_pos(self):
        return Point3(0, 0, 0)

    def get_room_centers(self):
        return [Point3(gx * ROOM_SIZE, gy * ROOM_SIZE, 1)
                for (gx, gy) in self.cells]
