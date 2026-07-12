"""Unit tests for systems.scoring.ScoreTracker.

Run from the repo root:  python -m unittest
"""
import unittest

from config import ORB_SCORE_VALUE, ENEMY_KILL_SCORE, COMBO_WINDOW, COMBO_MAX_MULT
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
        # back-to-back kills chain: the second one scores double
        self.assertEqual(
            self.tracker.score,
            3 * ORB_SCORE_VALUE + ENEMY_KILL_SCORE + 2 * ENEMY_KILL_SCORE,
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
        self.assertEqual(self.tracker.multiplier, 1)


class TestCombo(unittest.TestCase):
    def setUp(self):
        self.tracker = ScoreTracker()

    def test_first_kill_scores_base_value(self):
        self.assertEqual(self.tracker.add_kill(), ENEMY_KILL_SCORE)

    def test_chained_kills_multiply(self):
        self.tracker.add_kill()                      # x1, arms x2
        self.assertEqual(self.tracker.add_kill(), ENEMY_KILL_SCORE * 2)
        self.assertEqual(self.tracker.add_kill(), ENEMY_KILL_SCORE * 3)

    def test_multiplier_caps(self):
        for _ in range(COMBO_MAX_MULT + 3):
            self.tracker.add_kill()
        self.assertEqual(self.tracker.multiplier, COMBO_MAX_MULT)
        self.assertEqual(self.tracker.add_kill(),
                         ENEMY_KILL_SCORE * COMBO_MAX_MULT)

    def test_chain_breaks_when_window_expires(self):
        self.tracker.add_kill()
        self.tracker.update(COMBO_WINDOW + 0.01)
        self.assertEqual(self.tracker.multiplier, 1)
        self.assertEqual(self.tracker.add_kill(), ENEMY_KILL_SCORE)

    def test_chain_survives_within_window(self):
        self.tracker.add_kill()
        self.tracker.update(COMBO_WINDOW / 2)
        self.assertEqual(self.tracker.add_kill(), ENEMY_KILL_SCORE * 2)

    def test_kill_refreshes_the_window(self):
        self.tracker.add_kill()
        self.tracker.update(COMBO_WINDOW * 0.9)
        self.tracker.add_kill()                      # re-arms the clock
        self.tracker.update(COMBO_WINDOW * 0.9)
        self.assertGreater(self.tracker.multiplier, 1)

    def test_orbs_do_not_touch_the_combo(self):
        self.tracker.add_kill()
        mult = self.tracker.multiplier
        self.tracker.add_orb()
        self.assertEqual(self.tracker.multiplier, mult)


if __name__ == "__main__":
    unittest.main()
