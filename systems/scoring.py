"""Score bookkeeping, kept as pure logic (no Panda3D deps) so it's easy to unit
test. The App owns a ScoreTracker and reads ``.score`` for the HUD.

Kills chain into a combo: each kill scores the current multiplier and arms a
bigger one, but the chain breaks if the next kill doesn't land within
COMBO_WINDOW seconds — the App calls ``update(dt)`` each frame to run that
clock."""

from config import ORB_SCORE_VALUE, ENEMY_KILL_SCORE, COMBO_WINDOW, COMBO_MAX_MULT


class ScoreTracker:
    def __init__(self):
        self.score = 0
        self.orbs_collected = 0
        self.kills = 0
        self.multiplier = 1
        self._combo_timer = 0.0

    def add_orb(self):
        """Record an orb pickup; returns the points awarded."""
        self.orbs_collected += 1
        self.score += ORB_SCORE_VALUE
        return ORB_SCORE_VALUE

    def add_kill(self):
        """Record an enemy kill; returns the points awarded (with the combo
        multiplier applied), then arms the next multiplier in the chain."""
        self.kills += 1
        points = ENEMY_KILL_SCORE * self.multiplier
        self.score += points
        self.multiplier = min(self.multiplier + 1, COMBO_MAX_MULT)
        self._combo_timer = COMBO_WINDOW
        return points

    def update(self, dt):
        """Tick the combo clock; the chain breaks when the window runs out."""
        if self.multiplier > 1:
            self._combo_timer -= dt
            if self._combo_timer <= 0:
                self.multiplier = 1
                self._combo_timer = 0.0

    def reset(self):
        self.score = 0
        self.orbs_collected = 0
        self.kills = 0
        self.multiplier = 1
        self._combo_timer = 0.0
