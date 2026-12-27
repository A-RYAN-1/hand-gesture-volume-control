from app_volume import label, set_program_volume


class Session:
    def __init__(self, name):
        self.Process = None if name is None else type("P", (), {"name": lambda self: name})()
        self.SimpleAudioVolume = self
        self.level = 1.0

    def SetMasterVolume(self, level, context):
        self.level = level


def test_only_the_named_program_changes_in_all_its_sessions():
    system, browser, tab, call = sessions = [Session(None), Session("chrome.exe"), Session("Chrome.exe"),
                                             Session("zoom.exe")]
    assert set_program_volume(40, "chrome.exe", sessions)
    assert [s.level for s in (system, browser, tab, call)] == [1.0, 0.4, 0.4, 1.0]


def test_a_program_without_sound_is_reported():
    sessions = [Session("zoom.exe")]
    assert not set_program_volume(40, "notepad.exe", sessions)
    assert not set_program_volume(40, None, sessions)
    assert sessions[0].level == 1.0


def test_label_names_the_program_or_says_why_the_master_changed():
    assert label("vlc.exe", True) == "vlc"
    assert label("notepad.exe", False) == "Volume (no sound from notepad)"
    assert label(None, False) == "Volume"
