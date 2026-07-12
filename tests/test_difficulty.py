"""Unit tests for systems.difficulty.DifficultyTracker.

Run from the repo root:  python -m unittest
"""
import unittest

from config import (
    ROOMS_PER_LEVEL, ENEMY_MAX, ENEMY_MAX_CAP,
    ENEMY_SPAWN_INTERVAL, ENEMY_SPAWN_INTERVAL_MIN, ENEMY_SPEED_SCALE_MAX,
)
from systems.difficulty import DifficultyTracker


class TestDifficultyTracker(unittest.TestCase):
    def setUp(self):
        self.diff = DifficultyTracker()

    def _explore(self, rooms):
        return [self.diff.room_explored() for _ in range(rooms)]

    def test_starts_at_level_one_with_base_values(self):
        self.assertEqual(self.diff.level, 1)
        self.assertEqual(self.diff.enemy_max, ENEMY_MAX)
        self.assertEqual(self.diff.enemy_spawn_interval, ENEMY_SPAWN_INTERVAL)
        self.assertEqual(self.diff.enemy_speed_scale, 1.0)

    def test_level_rises_every_n_rooms(self):
        self._explore(ROOMS_PER_LEVEL - 1)
        self.assertEqual(self.diff.level, 1)
        self.diff.room_explored()
        self.assertEqual(self.diff.level, 2)
        self._explore(ROOMS_PER_LEVEL)
        self.assertEqual(self.diff.level, 3)

    def test_room_explored_reports_the_level_up(self):
        results = self._explore(ROOMS_PER_LEVEL)
        # only the room that tips the threshold reports True
        self.assertEqual(results.count(True), 1)
        self.assertTrue(results[-1])

    def test_pressure_scales_with_level(self):
        self._explore(ROOMS_PER_LEVEL)          # level 2
        self.assertEqual(self.diff.enemy_max, ENEMY_MAX + 2)
        self.assertEqual(self.diff.enemy_spawn_interval,
                         ENEMY_SPAWN_INTERVAL - 0.5)
        self.assertGreater(self.diff.enemy_speed_scale, 1.0)

    def test_everything_clamps_eventually(self):
        self._explore(ROOMS_PER_LEVEL * 100)    # absurdly deep run
        self.assertEqual(self.diff.enemy_max, ENEMY_MAX_CAP)
        self.assertEqual(self.diff.enemy_spawn_interval,
                         ENEMY_SPAWN_INTERVAL_MIN)
        self.assertEqual(self.diff.enemy_speed_scale, ENEMY_SPEED_SCALE_MAX)


if __name__ == "__main__":
    unittest.main()
