"""Unit tests for systems.scoring.ScoreTracker.

Run from the repo root:  python -m unittest
"""
import unittest

from config import ORB_SCORE_VALUE, ENEMY_KILL_SCORE
from systems.scoring import ScoreTracker


class TestScoreTracker(unittest.TestCase):
    def setUp(self):
        self.tracker = ScoreTracker()

    def test_starts_at_zero(self):
        self.assertEqual(self.tracker.score, 0)
        self.assertEqual(self.tracker.orbs_collected, 0)
        self.assertEqual(self.tracker.kills, 0)

    def test_orb_awards_configured_value(self):
        awarded = self.tracker.add_orb()
        self.assertEqual(awarded, ORB_SCORE_VALUE)
        self.assertEqual(self.tracker.score, ORB_SCORE_VALUE)
        self.assertEqual(self.tracker.orbs_collected, 1)

    def test_kill_awards_configured_value(self):
        awarded = self.tracker.add_kill()
        self.assertEqual(awarded, ENEMY_KILL_SCORE)
        self.assertEqual(self.tracker.score, ENEMY_KILL_SCORE)
        self.assertEqual(self.tracker.kills, 1)

    def test_mixed_run_accumulates(self):
        for _ in range(3):
            self.tracker.add_orb()
        for _ in range(2):
            self.tracker.add_kill()
        self.assertEqual(
            self.tracker.score,
            3 * ORB_SCORE_VALUE + 2 * ENEMY_KILL_SCORE,
        )
        self.assertEqual(self.tracker.orbs_collected, 3)
        self.assertEqual(self.tracker.kills, 2)

    def test_reset_clears_everything(self):
        self.tracker.add_orb()
        self.tracker.add_kill()
        self.tracker.reset()
        self.assertEqual(self.tracker.score, 0)
        self.assertEqual(self.tracker.orbs_collected, 0)
        self.assertEqual(self.tracker.kills, 0)


if __name__ == "__main__":
    unittest.main()
