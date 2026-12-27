"""Set the volume of one program (the one in front) in the Windows mixer instead of the master volume.

Sound sessions are matched by program name, not process id: a browser plays its sound from a child process.
The sessions are passed in, so the tests need no audio device.
"""
import ctypes


def front_program():
    """File name of the program whose window has focus, such as "vlc.exe"; None when it cannot be read."""
    import psutil  # installed with pycaw

    pid = ctypes.c_ulong()
    user32 = ctypes.windll.user32
    user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(pid))
    try:
        return psutil.Process(pid.value).name() if pid.value else None
    except psutil.Error:
        return None


def set_program_volume(percent, program, sessions):
    """Sets every sound session of `program` to `percent` of its mixer slider; False when it has none."""
    if not program:
        return False
    found = False
    for session in sessions:
        process = session.Process
        if process is not None and process.name().lower() == program.lower():
            session.SimpleAudioVolume.SetMasterVolume(percent / 100, None)
            found = True
    return found


def label(program, found):
    """What the indicator calls the volume it just changed."""
    name = program[:-4] if program and program.lower().endswith(".exe") else program
    if found:
        return name
    return f"Volume (no sound from {name})" if name else "Volume"
