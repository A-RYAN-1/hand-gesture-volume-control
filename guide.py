"""First-run guide in the preview: three steps, one at a time, shown until finished or skipped.

The step rules are free of camera and audio imports so they can be tested.
"""
import profile_file

PINCH_SPAN = 50  # percent points the volume must travel to count as having tried the pinch


class Guide:
    def __init__(self, calibrate_key="c", pinch=True):
        self.steps = [("hand", "Show one hand to the camera"),
                      ("calibrate", f"Press {calibrate_key.upper()}, then open and close your pinch")]
        if pinch:  # left out when the gesture map gives the pinch another action
            self.steps.append(("pinch", "Pinch from quiet to loud"))
        self.done = 0
        self._low = self._high = None

    @property
    def finished(self):
        return self.done == len(self.steps)

    def observe(self, hand=False, calibrated=False, percent=None):
        """Tick the current step when what was seen this frame completes it. Returns `finished`."""
        if self.finished:
            return True
        name = self.steps[self.done][0]
        if name == "pinch" and percent is not None:
            self._low = percent if self._low is None else min(self._low, percent)
            self._high = percent if self._high is None else max(self._high, percent)
        if ((name == "hand" and hand) or (name == "calibrate" and calibrated)
                or (name == "pinch" and self._low is not None and self._high - self._low >= PINCH_SPAN)):
            self.done += 1
        return self.finished

    def lines(self):
        """(text, ticked) for every step."""
        return [(f"{i + 1}. {text}{' (done)' if i < self.done else ''}", i < self.done)
                for i, (_, text) in enumerate(self.steps)]


def needed(path):
    """Only for a new user: nothing saved about the guide or a calibration."""
    try:
        data = profile_file.read(path)
    except ValueError:
        return False
    return not (data.get("guide_done") or "pinch_min_ratio" in data)


def mark_done(path):
    profile_file.update(path, guide_done=True)
