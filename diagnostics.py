"""Why no hand is seen: a covered lens, a dark room, or a camera that looks somewhere else."""

BLACK_LEVEL = 5  # a covered lens or a closed shutter still gives a little sensor noise

MESSAGES = {
    "black": "The picture is black: is the lens covered?",
    "dark": "Too dark to see a hand: turn on a light",
    "no_hand": "No hand seen: is this the right camera?",
}


def brightness(frame):
    """Mean of the picture, 0 (black) to 255, from every eighth pixel: enough for a mean and cheap per frame."""
    return float(frame[::8, ::8].mean())


class CameraCheck:
    """Watches one opened camera. A hand in view means all is well, however dark the picture is."""

    def __init__(self, started, dark_level, dark_seconds, no_hand_seconds):
        self.dark_level = dark_level
        self.dark_seconds = dark_seconds
        self.no_hand_seconds = no_hand_seconds
        self.last_hand = started
        self.dark_since = None
        self.black_since = None
        self.hand_ever = False
        self.problem = None

    def update(self, level, hand, now):
        """Feed one frame; returns the problem as a key of MESSAGES, or None."""
        if hand:
            self.last_hand, self.hand_ever = now, True
        self.dark_since = _since(self.dark_since, level < self.dark_level and not hand, now)
        self.black_since = _since(self.black_since, level < min(BLACK_LEVEL, self.dark_level) and not hand, now)
        if self._lasted(self.black_since, now):
            self.problem = "black"
        elif self._lasted(self.dark_since, now):
            self.problem = "dark"
        elif now - self.last_hand >= self.no_hand_seconds:
            self.problem = "no_hand"
        else:
            self.problem = None
        return self.problem

    @property
    def worth_a_popup(self):
        """Without a preview window, a hand that went away again is normal use, not a problem to report."""
        return self.problem is not None and not (self.problem == "no_hand" and self.hand_ever)

    def _lasted(self, since, now):
        return since is not None and now - since >= self.dark_seconds


def _since(since, holds, now):
    if not holds:
        return None
    return now if since is None else since
