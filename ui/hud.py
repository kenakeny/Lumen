from direct.gui.OnscreenText import OnscreenText
from direct.gui.OnscreenImage import OnscreenImage
from direct.gui.DirectGui import DirectFrame
from direct.interval.IntervalGlobal import Sequence, Wait, LerpColorScaleInterval, Func
from panda3d.core import TextNode, TransparencyAttrib, LineSegs


class HUD:
    """Corner-pinned widgets parent to ShowBase's a2dTopLeft / a2dTopRight /
    a2dTopCenter anchor nodes, which Panda repositions on every window-aspect
    change — so the layout holds at any resolution instead of assuming one."""

    HP_X = 0.35   # health bar offset from the left edge (also used in update)

    def __init__(self, app):
        self.app = app
        self._feedback_seq = None
        self._last_state = None

        self.hp_frame = OnscreenImage(
            image="assets/models/UI/stoneFrame.png",
            parent=app.a2dTopLeft,
            pos=(self.HP_X, 0, -0.15),
            scale=(0.35, 1, 0.06),
        )
        self.hp_frame.setTransparency(TransparencyAttrib.MAlpha)

        self.hp_bar = DirectFrame(
            parent=app.a2dTopLeft,
            frameColor=(0.2, 0.8, 0.2, 1),
            frameSize=(-0.3, 0.3, -0.04, 0.04),
            pos=(self.HP_X, 0, -0.15),
        )

        self.score_text = OnscreenText(
            parent=app.a2dTopRight,
            text="Score: 0",
            pos=(-0.12, -0.1),
            scale=0.06,
            fg=(1, 1, 1, 1),
            shadow=(0, 0, 0, 0.8),
            align=TextNode.ARight,
            mayChange=True,
        )

        self.level_text = OnscreenText(
            parent=app.a2dTopCenter,
            text="Level 1",
            pos=(0, -0.08),
            scale=0.06,
            fg=(0.8, 0.8, 0.2, 1),
            shadow=(0, 0, 0, 0.8),
            align=TextNode.ACenter,
            mayChange=True,
        )

        self.hp_text = OnscreenText(
            parent=app.a2dTopLeft,
            text="100",
            pos=(self.HP_X, -0.17),
            scale=0.04,
            fg=(1, 1, 1, 1),
            shadow=(0, 0, 0, 0.8),
            align=TextNode.ACenter,
            mayChange=True,
        )

        # center-screen elements are aspect-independent; plain aspect2d is fine
        self.feedback = OnscreenText(
            parent=app.aspect2d,
            text="",
            pos=(0, 0.2),
            scale=0.09,
            fg=(1, 1, 1, 1),
            shadow=(0, 0, 0, 0.6),
            align=TextNode.ACenter,
            mayChange=True,
        )
        self.feedback.hide()

        self.combo_text = OnscreenText(
            parent=app.a2dTopRight,
            text="",
            pos=(-0.12, -0.18),
            scale=0.05,
            fg=(1, 0.8, 0.0, 1),
            shadow=(0, 0, 0, 0.8),
            align=TextNode.ARight,
            mayChange=True,
        )

        self.crosshair = self._make_crosshair()

    def _make_crosshair(self):
        """Center reticle marking the aim/shot line (aim is camera-forward)."""
        gap, arm = 0.012, 0.035
        ls = LineSegs("crosshair")
        ls.setThickness(2.0)
        ls.setColor(1, 1, 1, 0.85)
        ls.moveTo(-gap - arm, 0, 0); ls.drawTo(-gap, 0, 0)   # left
        ls.moveTo(gap, 0, 0);        ls.drawTo(gap + arm, 0, 0)   # right
        ls.moveTo(0, 0, -gap - arm); ls.drawTo(0, 0, -gap)   # down
        ls.moveTo(0, 0, gap);        ls.drawTo(0, 0, gap + arm)   # up
        np = self.app.aspect2d.attachNewNode(ls.create())
        np.setTransparency(TransparencyAttrib.MAlpha)
        np.setBin("fixed", 0)
        return np

    def update(self, hp, max_hp, score, level=1, multiplier=1):
        state = (int(hp), max_hp, score, level, multiplier)
        if state == self._last_state:
            return
        self._last_state = state

        ratio = max(0, hp / max_hp)
        self.hp_bar["frameSize"] = (-0.3 * ratio, 0.3 * ratio, -0.04, 0.04)
        offset = 0.3 * (1 - ratio)   # keep the bar's left edge pinned as it drains
        self.hp_bar.setX(self.HP_X - offset)

        if ratio > 0.5:
            self.hp_bar["frameColor"] = (0.2, 0.8, 0.2, 1)
        elif ratio > 0.25:
            self.hp_bar["frameColor"] = (0.9, 0.7, 0.1, 1)
        else:
            self.hp_bar["frameColor"] = (0.9, 0.2, 0.1, 1)

        self.hp_text.setText(str(int(hp)))
        self.score_text.setText(f"Score: {score}")
        self.level_text.setText(f"Level {level}")

        if multiplier > 1:
            self.combo_text.setText(f"x{multiplier} COMBO!")
        else:
            self.combo_text.setText("")

    def show_feedback(self, text, color=(1, 1, 1, 1), duration=1.5):
        if self._feedback_seq:
            self._feedback_seq.finish()
        self.feedback.setText(text)
        self.feedback.setFg(color)
        self.feedback.setColorScale(1, 1, 1, 1)
        self.feedback.show()
        self._feedback_seq = Sequence(
            Wait(duration * 0.3),
            LerpColorScaleInterval(self.feedback, duration * 0.7, (1, 1, 1, 0)),
            Func(self.feedback.hide),
        )
        self._feedback_seq.start()

    def destroy(self):
        if self._feedback_seq:
            self._feedback_seq.finish()
        self.hp_frame.destroy()
        self.hp_bar.destroy()
        self.score_text.destroy()
        self.level_text.destroy()
        self.hp_text.destroy()
        self.feedback.destroy()
        self.combo_text.destroy()
        self.crosshair.removeNode()
