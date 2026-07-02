"""Unit tests for utils.math_utils.smooth_damp (the camera's critically-damped
distance smoothing).

Run from the repo root:  python -m unittest
"""
import unittest

from utils.math_utils import smooth_damp


DT = 1.0 / 60.0   # a typical frame


def run_to_target(current, target, smooth_time, frames, velocity=0.0):
    """Step smooth_damp for a number of frames, returning the trajectory."""
    values = [current]
    for _ in range(frames):
        current, velocity = smooth_damp(current, target, velocity, smooth_time, DT)
        values.append(current)
    return values, velocity


class TestSmoothDamp(unittest.TestCase):
    def test_converges_to_target(self):
        values, _ = run_to_target(0.0, 10.0, smooth_time=0.3, frames=300)
        self.assertAlmostEqual(values[-1], 10.0, delta=0.01)

    def test_converges_downward(self):
        values, _ = run_to_target(10.0, 2.0, smooth_time=0.3, frames=300)
        self.assertAlmostEqual(values[-1], 2.0, delta=0.01)

    def test_error_shrinks_every_frame_from_rest(self):
        # starting from rest, each step should move strictly closer (no
        # oscillation) — that's the "critically damped" promise the camera
        # relies on to avoid visible bounce at walls
        values, _ = run_to_target(0.0, 10.0, smooth_time=0.3, frames=120)
        errors = [abs(10.0 - v) for v in values]
        for before, after in zip(errors, errors[1:]):
            self.assertLess(after, before)

    def test_no_overshoot_from_rest(self):
        values, _ = run_to_target(0.0, 10.0, smooth_time=0.2, frames=600)
        self.assertLessEqual(max(values), 10.0 + 1e-6)

    def test_already_at_target_stays_put(self):
        value, velocity = smooth_damp(5.0, 5.0, 0.0, 0.3, DT)
        self.assertAlmostEqual(value, 5.0, places=9)
        self.assertAlmostEqual(velocity, 0.0, places=9)

    def test_zero_smooth_time_does_not_crash(self):
        # smooth_time is clamped internally; a zero must not divide-by-zero
        value, _ = smooth_damp(0.0, 10.0, 0.0, 0.0, DT)
        self.assertTrue(0.0 <= value <= 10.0)

    def test_shorter_smooth_time_converges_faster(self):
        fast, _ = run_to_target(0.0, 10.0, smooth_time=0.1, frames=30)
        slow, _ = run_to_target(0.0, 10.0, smooth_time=0.6, frames=30)
        self.assertGreater(fast[-1], slow[-1])

    def test_carries_velocity_between_calls(self):
        # a moving value keeps moving: velocity out of one call, fed back in,
        # covers more ground than restarting from rest each frame
        _, vel = smooth_damp(0.0, 10.0, 0.0, 0.3, DT)
        with_vel, _ = smooth_damp(1.0, 10.0, vel, 0.3, DT)
        from_rest, _ = smooth_damp(1.0, 10.0, 0.0, 0.3, DT)
        self.assertGreater(with_vel, from_rest)


if __name__ == "__main__":
    unittest.main()
