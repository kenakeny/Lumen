"""Score bookkeeping, kept as pure logic (no Panda3D deps) so it's easy to unit
test. The App owns a ScoreTracker and reads ``.score`` for the HUD."""

from config import ORB_SCORE_VALUE, ENEMY_KILL_SCORE


class ScoreTracker:
    def __init__(self):
        self.score = 0
        self.orbs_collected = 0
        self.kills = 0

    def add_orb(self):
        """Record an orb pickup; returns the points awarded."""
        self.orbs_collected += 1
        self.score += ORB_SCORE_VALUE
        return ORB_SCORE_VALUE

    def add_kill(self):
        """Record an enemy kill; returns the points awarded."""
        self.kills += 1
        self.score += ENEMY_KILL_SCORE
        return ENEMY_KILL_SCORE

    def reset(self):
        self.score = 0
        self.orbs_collected = 0
        self.kills = 0
