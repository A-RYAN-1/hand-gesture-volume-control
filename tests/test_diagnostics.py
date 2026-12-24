import numpy as np

from diagnostics import BLACK_LEVEL, MESSAGES, CameraCheck, brightness

BRIGHT, DARK, BLACK = 120, 20, 1


def frame(level):
    return np.full((480, 640, 3), level, dtype=np.uint8)


def check():
    return CameraCheck(started=100.0, dark_level=40, dark_seconds=2, no_hand_seconds=10)


def run(c, level, hand, start, seconds, fps=10):
    """The problem after `seconds` of the same picture."""
    for i in range(int(seconds * fps) + 1):
        problem = c.update(brightness(frame(level)), hand, start + i / fps)
    return problem


def test_brightness_of_flat_and_mixed_frames():
    assert brightness(frame(0)) == 0 and brightness(frame(255)) == 255
    half = frame(0)
    half[:, 320:] = 200
    assert brightness(half) == 100


def test_a_dark_picture_is_reported_only_after_it_lasted():
    c = check()
    assert run(c, DARK, False, 100, 1.9) is None
    assert run(c, DARK, False, 102, 0.1) == "dark"


def test_a_short_dark_spell_does_not_add_up():
    c = check()
    run(c, DARK, False, 100, 1.5)
    run(c, BRIGHT, False, 101.6, 0.2)
    assert run(c, DARK, False, 102, 1.5) is None


def test_a_covered_lens_is_told_apart_from_a_dark_room():
    assert BLACK < BLACK_LEVEL
    assert run(check(), BLACK, False, 100, 3) == "black"


def test_dark_level_zero_turns_both_dark_messages_off():
    c = CameraCheck(started=100.0, dark_level=0, dark_seconds=2, no_hand_seconds=10)
    assert run(c, BLACK, False, 100, 9) is None


def test_a_hand_seen_in_the_dark_is_no_problem():
    assert run(check(), DARK, True, 100, 30) is None


def test_no_hand_is_reported_after_its_time_and_cleared_by_a_hand():
    c = check()
    assert run(c, BRIGHT, False, 100, 9.9) is None
    assert run(c, BRIGHT, False, 110, 0.1) == "no_hand"
    assert c.worth_a_popup
    assert run(c, BRIGHT, True, 111, 0) is None


def test_a_hand_that_went_away_is_shown_in_the_preview_but_not_popped_up():
    c = check()
    run(c, BRIGHT, True, 100, 1)
    assert run(c, BRIGHT, False, 101.1, 11) == "no_hand"
    assert not c.worth_a_popup


def test_a_room_that_went_dark_is_popped_up_even_after_a_hand_was_seen():
    c = check()
    run(c, BRIGHT, True, 100, 1)
    assert run(c, DARK, False, 101.1, 3) == "dark"
    assert c.worth_a_popup


def test_every_problem_has_a_message_that_fits_the_window():
    assert set(MESSAGES) == {"black", "dark", "no_hand"}
    assert all(len(text) <= 60 for text in MESSAGES.values())
