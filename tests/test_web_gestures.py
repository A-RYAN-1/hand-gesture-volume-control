"""The web page's gestures.js must give the same answers as the Python rules, on the held-out hands."""
import json
import os
import random
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import config  # noqa: E402
import gesture_data  # noqa: E402
from gestures import GestureHold, PalmHold, is_fist, is_palm  # noqa: E402
from mapping import pinch_ratio, pinch_to_percent, smooth  # noqa: E402

SCRIPT = """
const G = require(process.argv[1]);
const { hands, frames } = JSON.parse(require("fs").readFileSync(0, "utf8"));
const fist = new G.Hold(3), palm = new G.Hold(3, G.LIMITS.palmMove);
let average = null;
console.log(JSON.stringify({
  limits: G.LIMITS,
  hands: hands.map((p) => { const r = G.pinchRatio(p); return [G.isFist(p), G.isPalm(p), r, r === null ? null : G.pinchToPercent(r)]; }),
  frames: frames.map(([on, p]) => [fist.update(on, p), palm.update(on, p), average = G.smooth(average, G.pinchRatio(p))]),
}));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")
def test_the_web_page_and_the_program_agree():
    hands = [points for _, points in gesture_data.load("test")]
    hands.append([[i, 0, 0] for i in range(21)])  # a degenerate hand
    # Holds: one hand that drifts a little each frame, sometimes jumps, and is released now and then.
    rng, x, frames = random.Random(1), 0.0, []
    size = ((hands[0][9][1] - hands[0][0][1]) ** 2 + (hands[0][9][2] - hands[0][0][2]) ** 2) ** 0.5
    for _ in range(400):
        x += size * rng.choice([0.02, 0.02, 0.1, 0.4])
        frames.append((rng.random() > 0.15, [[i, px + x, py] for i, px, py in hands[0]]))
    plain = lambda points: [[x, y] for _, x, y in points]  # noqa: E731
    out = subprocess.run(
        ["node", "-e", SCRIPT, os.path.abspath(os.path.join(ROOT, "web", "gestures.js"))],
        input=json.dumps({"hands": [plain(p) for p in hands], "frames": [[on, plain(p)] for on, p in frames]}),
        capture_output=True, text=True, check=True, timeout=60).stdout
    web = json.loads(out)

    assert web["limits"] == {
        "pinchMin": config.PINCH_MIN_RATIO, "pinchMax": config.PINCH_MAX_RATIO, "smoothing": config.SMOOTHING_ALPHA,
        "fistExtension": config.FIST_MAX_EXTENSION, "fistThumbReach": config.FIST_MAX_THUMB_REACH,
        "fistFrames": config.MUTE_HOLD_FRAMES, "palmExtension": config.PALM_MIN_EXTENSION,
        "palmThumbExtension": config.PALM_MIN_THUMB_EXTENSION, "palmFrames": config.PALM_HOLD_FRAMES,
        "palmMove": config.PALM_STILL_MOVE}
    for points, (fist, palm, ratio, percent) in zip(hands, web["hands"], strict=True):
        assert fist == is_fist(points, config.FIST_MAX_EXTENSION, config.FIST_MAX_THUMB_REACH)
        assert palm == is_palm(points, config.PALM_MIN_EXTENSION, config.PALM_MIN_THUMB_EXTENSION)
        expected = pinch_ratio(points)
        if expected is None:
            assert ratio is None
        else:
            assert ratio == pytest.approx(expected)
            assert percent == pytest.approx(pinch_to_percent(expected, config.PINCH_MIN_RATIO, config.PINCH_MAX_RATIO), abs=1e-6)
    fist_hold, palm_hold, average = GestureHold(3), PalmHold(3, config.PALM_STILL_MOVE), None
    fired = 0
    for (on, points), (fist, palm, smoothed) in zip(frames, web["frames"], strict=True):
        average = smooth(average, pinch_ratio(points), config.SMOOTHING_ALPHA)
        palm_now = palm_hold.update(on, points)
        fired += palm_now
        assert (fist, palm) == (fist_hold.update(on), palm_now)
        assert smoothed == pytest.approx(average)
    assert fired  # the drifting hand did complete some holds
