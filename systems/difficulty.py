"""Difficulty progression, kept as pure logic (no Panda3D deps) so it's easy to
unit test. The level climbs as the player steps into rooms they haven't visited
before — exploration is what grows the dungeon, so it's also what ramps the
pressure. Each level raises the enemy live cap, shortens the spawn interval,
and speeds enemies up slightly, all clamped so late runs stay playable."""

from config import (
    ROOMS_PER_LEVEL, ENEMY_MAX, ENEMY_MAX_CAP,
    ENEMY_SPAWN_INTERVAL, ENEMY_SPAWN_INTERVAL_MIN,
    ENEMY_SPEED_SCALE_PER_LEVEL, ENEMY_SPEED_SCALE_MAX,
)


class DifficultyTracker:
    def __init__(self):
        self.rooms_explored = 0

    @property
    def level(self):
        return 1 + self.rooms_explored // ROOMS_PER_LEVEL

    def room_explored(self):
        """Record a first visit to a room. Returns True if it tipped the
        tracker into a new level (so the App can announce it)."""
        before = self.level
        self.rooms_explored += 1
        return self.level > before

    @property
    def enemy_max(self):
        return min(ENEMY_MAX + (self.level - 1) * 2, ENEMY_MAX_CAP)

    @property
    def enemy_spawn_interval(self):
        return max(ENEMY_SPAWN_INTERVAL - 0.5 * (self.level - 1),
                   ENEMY_SPAWN_INTERVAL_MIN)

    @property
    def enemy_speed_scale(self):
        return min(1.0 + ENEMY_SPEED_SCALE_PER_LEVEL * (self.level - 1),
                   ENEMY_SPEED_SCALE_MAX)
