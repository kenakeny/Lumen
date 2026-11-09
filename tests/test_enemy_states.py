"""Unit tests for entities.enemy_states (Enemy FSM transitions).

Run from the repo root:  python -m unittest
"""
import unittest
from panda3d.core import Vec3

from config import (
    ENEMY_DETECT_RANGE, ENEMY_LOSE_RANGE,
    ENEMY_ATTACK_RANGE, ENEMY_ATTACK_WINDUP,
    ENEMY_ATTACK_LUNGE_TIME, ENEMY_ATTACK_COOLDOWN,
    ENEMY_SEARCH_TIME,
)
from entities.enemy_states import Patrol, Chase, Attack, Search, Return


class _FakeNode:
    def __init__(self, pos=None):
        self._pos = Vec3(pos) if pos is not None else Vec3(0, 0, 1)
        self._h = 0.0
        self.color_scale = None

    def getPos(self):
        return Vec3(self._pos)

    def getH(self):
        return self._h

    def setH(self, h):
        self._h = h

    def setColorScale(self, *rgba):
        self.color_scale = rgba

    def clearColorScale(self):
        self.color_scale = None


class _FakeEnemy:
    def __init__(self, pos=(0, 0, 1), los=True):
        self.node = _FakeNode(pos)
        self.home = Vec3(0, 0, 1)
        self.patrol_target = Vec3(5, 0, 1)
        self.last_seen = Vec3(0, 0, 1)
        self.speed = 2.5
        self.chase_speed = 5.0
        self.los = los
        self.home_reset_called = False
        self.patrol_picks = 0

    def player_dist(self, player_pos):
        p = self.node.getPos()
        return Vec3(player_pos.x - p.x, player_pos.y - p.y, 0).length()

    def can_see(self, player_pos, max_range):
        return self.los and self.player_dist(player_pos) < max_range

    def dir_to(self, point):
        p = self.node.getPos()
        d = Vec3(point.x - p.x, point.y - p.y, 0)
        if d.lengthSquared() > 1e-6:
            d.normalize()
        return d

    def face(self, point):
        pass

    def move_toward(self, target, speed, dt):
        p = self.node.getPos()
        d = Vec3(target.x - p.x, target.y - p.y, 0)
        rem = d.length()
        if rem > 1e-4:
            d /= rem
            step = min(speed * dt, rem)
            self.node._pos = Vec3(p.x + d.x * step, p.y + d.y * step, p.z)
        return rem

    def remember(self, player_pos):
        self.last_seen = Vec3(player_pos.x, player_pos.y, 1)

    def pick_patrol_target(self):
        self.patrol_picks += 1
        self.patrol_target = Vec3(5, 0, 1)

    def reset_home_here(self):
        self.home_reset_called = True


class TestEnemyStates(unittest.TestCase):
    def test_patrol_ignores_player_behind_wall(self):
        enemy = _FakeEnemy(los=False)
        state = Patrol(enemy)
        state.enter()
        close_player = Vec3(ENEMY_DETECT_RANGE * 0.5, 0, 0)
        self.assertIsNone(state.update(0.1, close_player))

    def test_patrol_chases_when_player_visible_in_range(self):
        enemy = _FakeEnemy(los=True)
        state = Patrol(enemy)
        state.enter()
        close_player = Vec3(ENEMY_DETECT_RANGE * 0.5, 0, 0)
        self.assertEqual(state.update(0.1, close_player), "chase")

    def test_chase_attacks_when_in_attack_range(self):
        enemy = _FakeEnemy(los=True)
        state = Chase(enemy)
        state.enter()
        player = Vec3(ENEMY_ATTACK_RANGE * 0.5, 0, 0)
        self.assertEqual(state.update(0.1, player), "attack")

    def test_chase_searches_when_los_broken_or_out_of_range(self):
        enemy = _FakeEnemy(los=False)
        state = Chase(enemy)
        state.enter()
        self.assertEqual(state.update(0.1, Vec3(4, 0, 0)), "search")

        enemy.los = True
        far_player = Vec3(ENEMY_LOSE_RANGE + 2.0, 0, 0)
        self.assertEqual(state.update(0.1, far_player), "search")

    def test_attack_windup_lunge_recover_cycle(self):
        enemy = _FakeEnemy(los=True)
        state = Attack(enemy)
        state.enter()
        self.assertIsNotNone(enemy.node.color_scale)

        player = Vec3(2, 0, 0)
        # windup -> lunge
        self.assertIsNone(state.update(ENEMY_ATTACK_WINDUP + 0.01, player))
        self.assertEqual(state.phase, "lunge")
        self.assertIsNone(enemy.node.color_scale)

        # lunge -> recover
        self.assertIsNone(state.update(ENEMY_ATTACK_LUNGE_TIME + 0.01, player))
        self.assertEqual(state.phase, "recover")

        # recover -> chase when player still visible
        self.assertEqual(state.update(ENEMY_ATTACK_COOLDOWN + 0.01, player), "chase")

    def test_search_returns_home_after_timeout(self):
        enemy = _FakeEnemy(los=False)
        state = Search(enemy)
        state.enter()
        self.assertEqual(state.update(ENEMY_SEARCH_TIME + 0.01, Vec3(20, 0, 0)), "return")

    def test_return_resets_home_if_wedged_past_timeout(self):
        enemy = _FakeEnemy(pos=(100, 0, 1), los=False)
        state = Return(enemy)
        state.enter()
        nxt = state.update(Return.MAX_RETURN_TIME + 0.1, Vec3(200, 0, 0))
        self.assertEqual(nxt, "patrol")
        self.assertTrue(enemy.home_reset_called)


if __name__ == "__main__":
    unittest.main()
