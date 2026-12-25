import importlib

import pytest

import config


@pytest.fixture(autouse=True)
def restore_config():
    yield
    importlib.reload(config)


def test_defaults_are_a_valid_ratio_range():
    assert 0 < config.PINCH_MIN_RATIO < config.PINCH_MAX_RATIO


def test_ratios_can_be_overridden_from_the_environment(monkeypatch):
    monkeypatch.setenv("PINCH_MIN_RATIO", "0.2")
    monkeypatch.setenv("PINCH_MAX_RATIO", "0.9")
    importlib.reload(config)
    assert (config.PINCH_MIN_RATIO, config.PINCH_MAX_RATIO) == (0.2, 0.9)


def test_min_not_below_max_is_rejected(monkeypatch):
    monkeypatch.setenv("PINCH_MIN_RATIO", "1.5")
    with pytest.raises(SystemExit, match="PINCH_MIN_RATIO"):
        importlib.reload(config)


def test_a_non_number_is_rejected(monkeypatch):
    monkeypatch.setenv("PINCH_MAX_RATIO", "wide")
    with pytest.raises(SystemExit, match="PINCH_MAX_RATIO"):
        importlib.reload(config)


@pytest.mark.parametrize("value", ["0", "1.5", "-0.2"])
def test_smoothing_alpha_outside_zero_to_one_is_rejected(monkeypatch, value):
    monkeypatch.setenv("SMOOTHING_ALPHA", value)
    with pytest.raises(SystemExit, match="SMOOTHING_ALPHA"):
        importlib.reload(config)


def test_lock_key_defaults_to_l_and_can_be_overridden(monkeypatch):
    assert config.LOCK_KEY == "l"
    monkeypatch.setenv("LOCK_KEY", "k")
    importlib.reload(config)
    assert config.LOCK_KEY == "k"


def test_lock_key_longer_than_one_character_is_rejected(monkeypatch):
    monkeypatch.setenv("LOCK_KEY", "lock")
    with pytest.raises(SystemExit, match="LOCK_KEY"):
        importlib.reload(config)


def test_calibrate_key_must_differ_from_the_lock_key(monkeypatch):
    monkeypatch.setenv("CALIBRATE_KEY", "l")
    with pytest.raises(SystemExit, match="CALIBRATE_KEY"):
        importlib.reload(config)


def test_mute_hold_must_be_at_least_one_frame(monkeypatch):
    monkeypatch.setenv("MUTE_HOLD_FRAMES", "0")
    with pytest.raises(SystemExit, match="MUTE_HOLD_FRAMES"):
        importlib.reload(config)


def test_calibration_file_can_be_moved(monkeypatch, tmp_path):
    monkeypatch.setenv("CALIBRATION_FILE", str(tmp_path / "me.json"))
    importlib.reload(config)
    assert config.CALIBRATION_FILE == str(tmp_path / "me.json")


@pytest.mark.parametrize("name, value", [("PALM_HOLD_FRAMES", "0"), ("PALM_STILL_MOVE", "0"),
                                         ("PALM_MIN_EXTENSION", "0"), ("PALM_MIN_THUMB_EXTENSION", "-1")])
def test_bad_palm_settings_are_rejected(monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(SystemExit, match=name):
        importlib.reload(config)


def test_play_pause_is_on_by_default_and_can_be_turned_off(monkeypatch):
    assert config.PALM_PLAY_PAUSE is True
    monkeypatch.setenv("PALM_PLAY_PAUSE", "0")
    importlib.reload(config)
    assert config.PALM_PLAY_PAUSE is False


def test_gesture_map_defaults_when_no_file_is_set():
    assert config.GESTURE_MAP == {"pinch": "volume", "fist": "mute", "palm": "play_pause"}


def test_gesture_map_file_swaps_the_actions(monkeypatch, tmp_path):
    path = tmp_path / "map.json"
    path.write_text('{"fist": "play_pause", "palm": "mute"}', encoding="utf-8")
    monkeypatch.setenv("GESTURE_MAP_FILE", str(path))
    importlib.reload(config)
    assert config.GESTURE_MAP["fist"] == "play_pause" and config.GESTURE_MAP["palm"] == "mute"


def test_invalid_gesture_map_stops_the_start_with_the_line(monkeypatch, tmp_path):
    path = tmp_path / "map.json"
    path.write_text('{\n"fist": "shout"\n}', encoding="utf-8")
    monkeypatch.setenv("GESTURE_MAP_FILE", str(path))
    with pytest.raises(SystemExit, match=r"GESTURE_MAP_FILE: .*line 2"):
        importlib.reload(config)


def test_the_camera_number_is_unset_by_default_so_the_saved_one_is_used(monkeypatch):
    assert config.CAMERA_INDEX is None
    monkeypatch.setenv("CAMERA_INDEX", "0")
    importlib.reload(config)
    assert config.CAMERA_INDEX == 0


@pytest.mark.parametrize("name, value", [("CAMERA_KEY", "l"), ("CAMERA_KEY", "q"), ("CAMERA_KEY", "vv"),
                                         ("DARK_LEVEL", "300"), ("DARK_LEVEL", "-1"), ("DARK_SECONDS", "0"),
                                         ("NO_HAND_SECONDS", "0")])
def test_bad_camera_settings_are_rejected(monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(SystemExit, match=name):
        importlib.reload(config)
