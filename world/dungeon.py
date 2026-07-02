import random
from panda3d.core import Point3, CollisionNode, CollisionBox
from config import ROOM_SIZE, DUNGEON_GRID, DUNGEON_ROOMS, Masks
from world.room_builder import build_room, _make_box_geom, _make_material


DIRECTIONS = {
    "N": (0, 1),
    "S": (0, -1),
    "E": (1, 0),
    "W": (-1, 0),
}
OPPOSITE = {"N": "S", "S": "N", "E": "W", "W": "E"}


class Dungeon:
    def __init__(self, app):
        self.app = app
        self.grid_size = DUNGEON_GRID
        self.cells = set()
        self.room_nodes = {}
        self.root = app.render.attachNewNode("dungeon")

        self._generate_layout()
        self._build_ground()
        self._build_rooms()

    def _generate_layout(self):
        """Frontier growth: keep attaching a new room to a random existing one
        until we hit DUNGEON_ROOMS (or run out of room in the grid). Every room
        is unique and connected to a neighbour, so doorways always line up."""
        center = self.grid_size // 2
        start = (center, center)
        self.cells.add(start)
        frontier = [start]

        while len(self.cells) < DUNGEON_ROOMS and frontier:
            base = random.choice(frontier)
            candidates = []
            for dx, dy in DIRECTIONS.values():
                nx, ny = base[0] + dx, base[1] + dy
                if 0 <= nx < self.grid_size and 0 <= ny < self.grid_size \
                        and (nx, ny) not in self.cells:
                    candidates.append((nx, ny))
            if not candidates:
                frontier.remove(base)   # boxed in; stop growing from here
                continue
            nxt = random.choice(candidates)
            self.cells.add(nxt)
            frontier.append(nxt)

    def _build_ground(self):
        """One large plane under the whole grid so the gaps between rooms read
        as solid ground instead of empty void (and nothing can fall through)."""
        span = self.grid_size * ROOM_SIZE
        gc = (self.grid_size - 1) * ROOM_SIZE / 2.0
        half = span / 2.0 + ROOM_SIZE

        geom = _make_box_geom("ground", half, half, 0.1)
        np = self.root.attachNewNode(geom)
        np.setPos(gc, gc, -0.15)   # top at -0.05, just under the room floors
        np.setMaterial(_make_material((0.10, 0.11, 0.14)))

        col = CollisionNode("floor")   # same name/mask as room floors
        col.addSolid(CollisionBox(Point3(0, 0, 0), half, half, 0.1))
        col.setIntoCollideMask(Masks.FLOOR)
        col.setFromCollideMask(Masks.EMPTY)
        np.attachNewNode(col)

    def _build_rooms(self):
        for (gx, gy) in self.cells:
            openings = set()
            for side, (dx, dy) in DIRECTIONS.items():
                if (gx + dx, gy + dy) in self.cells:
                    openings.add(side)
            self.room_nodes[(gx, gy)] = build_room(self.root, gx, gy, openings)

    def destroy(self):
        self.root.removeNode()

    def get_spawn_pos(self):
        center = self.grid_size // 2
        return Point3(center * ROOM_SIZE, center * ROOM_SIZE, 0)

    def get_room_centers(self):
        positions = []
        for (gx, gy) in self.cells:
            positions.append(Point3(gx * ROOM_SIZE, gy * ROOM_SIZE, 1))
        return positions
