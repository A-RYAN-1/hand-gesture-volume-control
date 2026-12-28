import guide


def test_steps_tick_in_order_and_only_when_done():
    g = guide.Guide()
    g.observe(calibrated=True, percent=90)  # no hand seen yet
    assert g.done == 0
    g.observe(hand=True)
    assert g.done == 1
    g.observe(hand=True, percent=0)
    assert g.done == 1
    g.observe(calibrated=True)
    assert g.done == 2
    assert not g.observe(percent=40)
    assert not g.observe(percent=70)  # moved 30 points
    assert g.observe(percent=95)
    assert [ticked for _, ticked in g.lines()] == [True, True, True]


def test_no_pinch_step_when_the_pinch_does_something_else():
    g = guide.Guide(pinch=False)
    g.observe(hand=True)
    assert g.observe(calibrated=True)


def test_shown_to_a_new_user_once(tmp_path):
    path = str(tmp_path / "new" / "calibration.json")
    assert guide.needed(path)
    guide.mark_done(path)
    assert not guide.needed(path)


def test_not_shown_to_someone_who_already_calibrated(tmp_path):
    path = str(tmp_path / "calibration.json")
    guide.profile_file.update(path, pinch_min_ratio=0.2, pinch_max_ratio=1.0)
    assert not guide.needed(path)
