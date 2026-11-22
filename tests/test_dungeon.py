"""Unit tests for world.dungeon.DungeonLayout.

Run from the repo root:  python -m unittest
"""
import random
import unittest
from collections import deque

from config import ROOM_SIZE, DUNGEON_ROOMS
from world.dungeon import DungeonLayout, DIRECTIONS, OPPOSITE


class TestDungeonLayout(unittest.TestCase):
    def test_generates_exact_room_count_including_origin(self):
        layout = DungeonLayout(DUNGEON_ROOMS, ROOM_SIZE, rng=random.Random(42))
        self.assertEqual(len(layout.cells), DUNGEON_ROOMS)
        self.assertIn((0, 0), layout.cells)

    def test_all_rooms_are_connected_from_origin(self):
        layout = DungeonLayout(20, ROOM_SIZE, rng=random.Random(7))
        seen = {(0, 0)}
        queue = deque([(0, 0)])
        while queue:
            cur = queue.popleft()
            for nb in layout.neighbours(cur):
                if nb not in seen:
                    seen.add(nb)
                    queue.append(nb)
        self.assertEqual(seen, layout.cells)

    def test_openings_are_symmetric(self):
        layout = DungeonLayout(15, ROOM_SIZE, rng=random.Random(13))
        for cell in layout.cells:
            for side in layout.openings(*cell):
                dx, dy = DIRECTIONS[side]
                neighbour = (cell[0] + dx, cell[1] + dy)
                self.assertIn(neighbour, layout.cells)
                self.assertIn(OPPOSITE[side], layout.openings(*neighbour))

    def test_expand_from_adds_adjacent_cell(self):
        layout = DungeonLayout(1, ROOM_SIZE, rng=random.Random(1))
        new_cell = layout.expand_from((0, 0))
        self.assertIsNotNone(new_cell)
        self.assertIn(new_cell, layout.cells)
        self.assertEqual(len(layout.cells), 2)
        self.assertIn(new_cell, layout.neighbours((0, 0)))

    def test_expand_from_boxed_in_cell_returns_none(self):
        layout = DungeonLayout(1, ROOM_SIZE, rng=random.Random(1))
        for dx, dy in DIRECTIONS.values():
            layout.cells.add((dx, dy))
        self.assertIsNone(layout.expand_from((0, 0)))

    def test_cell_of_xy_maps_world_coordinates(self):
        layout = DungeonLayout(1, ROOM_SIZE)
        self.assertEqual(layout.cell_of_xy(0.0, 0.0), (0, 0))
        self.assertEqual(layout.cell_of_xy(ROOM_SIZE, -ROOM_SIZE), (1, -1))
        self.assertEqual(layout.cell_of_xy(ROOM_SIZE * 0.4, 0.0), (0, 0))


if __name__ == "__main__":
    unittest.main()
