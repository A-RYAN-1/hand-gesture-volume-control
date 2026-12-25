import json
import sys
import types

import pytest

import calibration
import camera
from camera import Camera

BUILT_IN = Camera(0, "Integrated Camera", "usb#1")
DESK = Camera(1, "HD Webcam", "usb#2")
PHONE = Camera(2, "HD Webcam", "usb#3")
ALL = [BUILT_IN, DESK, PHONE]


def test_the_same_device_is_found_after_its_number_changed():
    moved = [Camera(0, "HD Webcam", "usb#3"), Camera(1, "Integrated Camera", "usb#1")]
    assert camera.find(moved, PHONE) == moved[0]


def test_two_cameras_with_one_name_are_told_apart_by_device():
    assert camera.find(ALL, Camera(-1, "HD Webcam", "usb#3")) == PHONE


def test_a_camera_in_another_usb_port_is_found_by_name():
    assert camera.find(ALL, Camera(-1, "HD Webcam", "usb#9")) == DESK


def test_an_unplugged_or_missing_choice_is_none():
    assert camera.find([BUILT_IN], DESK) is None
    assert camera.find(ALL, None) is None


def test_order_starts_at_the_chosen_camera_and_wraps_round():
    assert camera.in_order(ALL, DESK) == [DESK, PHONE, BUILT_IN]
    assert camera.in_order(ALL, None) == ALL
    assert camera.in_order([], None) == []


def importing(monkeypatch, error):
    """Make the camera-listing package fail to import with `error`."""
    class Finder:
        def find_spec(self, name, path=None, target=None):
            if name == "cv2_enumerate_cameras":
                raise error

    monkeypatch.setitem(sys.modules, "cv2", types.ModuleType("cv2"))
    monkeypatch.delitem(sys.modules, "cv2_enumerate_cameras", raising=False)
    monkeypatch.setattr(sys, "meta_path", [Finder(), *sys.meta_path])


def test_no_cameras_are_listed_when_windows_lacks_media_foundation(monkeypatch):
    importing(monkeypatch, ImportError("DLL load failed while importing _windows_backend"))
    assert camera.available() == []


def test_a_missing_package_is_not_hidden(monkeypatch):
    importing(monkeypatch, ModuleNotFoundError("No module named 'cv2_enumerate_cameras'"))
    with pytest.raises(ModuleNotFoundError):
        camera.available()


def test_label_counts_only_when_there_is_a_choice():
    assert camera.label(DESK, ALL) == "HD Webcam (2 of 3)"
    assert camera.label(BUILT_IN, [BUILT_IN]) == "Integrated Camera"


def test_the_choice_is_saved_next_to_the_calibration_in_either_order(tmp_path):
    for first, second in ((0, 1), (1, 0)):
        path = str(tmp_path / f"{first}" / "calibration.json")
        steps = [lambda p=path: camera.save(p, DESK), lambda p=path: calibration.save(p, 0.2, 1.1)]
        steps[first]()
        steps[second]()
        assert camera.find(ALL, camera.saved(path)) == DESK
        assert calibration.load(path) == (0.2, 1.1)


def test_a_profile_with_only_a_camera_is_no_calibration_and_says_nothing(tmp_path, capsys):
    path = str(tmp_path / "calibration.json")
    camera.save(path, DESK)
    assert calibration.load(path) is None
    assert capsys.readouterr().out == ""


def test_a_missing_or_broken_saved_camera_is_ignored(tmp_path):
    path = tmp_path / "calibration.json"
    assert camera.saved(str(path)) is None
    for content in ("not json", "[]", json.dumps({"camera": "front"}), json.dumps({"camera": {"name": "x"}})):
        path.write_text(content, encoding="utf-8")
        assert camera.saved(str(path)) is None


def test_saving_over_a_broken_profile_replaces_it(tmp_path):
    path = tmp_path / "calibration.json"
    path.write_text("not json", encoding="utf-8")
    camera.save(str(path), DESK)
    assert camera.saved(str(path)).name == "HD Webcam"
