import importlib

import config
from tray import MENU, ActionQueue, enabled


def test_menu_offers_every_action():
    assert [action for _, action in MENU] == ["start", "stop", "calibrate", "lock", "app_volume", "camera", "quit"]


def test_start_is_only_usable_while_stopped():
    assert enabled("start", paused=True)
    assert not enabled("start", paused=False)


def test_the_other_entries_are_only_usable_while_running():
    for action in ("stop", "calibrate", "lock", "camera"):
        assert enabled(action, paused=False)
        assert not enabled(action, paused=True)


def test_quit_is_always_usable():
    assert enabled("quit", paused=True)
    assert enabled("quit", paused=False)


def test_queue_hands_over_clicks_in_order_once():
    q = ActionQueue()
    q.put("lock")
    q.put("stop")
    assert q.drain() == ["lock", "stop"]
    assert q.drain() == []


def test_tray_is_off_by_default_and_on_by_variable(monkeypatch):
    monkeypatch.delenv("TRAY", raising=False)
    assert importlib.reload(config).TRAY is False
    monkeypatch.setenv("TRAY", "1")
    assert importlib.reload(config).TRAY is True


def test_tray_is_on_in_the_packaged_program(monkeypatch):
    monkeypatch.delenv("TRAY", raising=False)
    monkeypatch.setattr("sys.frozen", True, raising=False)
    assert importlib.reload(config).TRAY is True
