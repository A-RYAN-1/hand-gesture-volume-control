"""System tray icon: a menu that drives the same actions as the Ctrl+Alt hotkeys.

Kept free of pystray and Pillow imports at module level (they load only when the icon is created), so the
logic below can be tested without a desktop.
"""
import queue

# (label, action name) in menu order. "start" and "stop" are shown one at a time, see `enabled`.
MENU = (
    ("Start", "start"),
    ("Stop", "stop"),
    ("Calibrate", "calibrate"),
    ("Lock volume", "lock"),
    ("Only the program in front", "app_volume"),
    ("Next camera", "camera"),
    ("Quit", "quit"),
)
TITLE = "Hand gesture volume control"


def enabled(action, paused):
    """Whether a menu entry can be used now: start only while stopped, everything else only while running."""
    if action == "quit":
        return True
    if action == "start":
        return paused
    return not paused


class ActionQueue:
    """Menu clicks arrive on the tray's own thread; the camera loop reads them here, in order."""

    def __init__(self):
        self._queue = queue.SimpleQueue()

    def put(self, action):
        self._queue.put(action)

    def drain(self):
        actions = []
        while not self._queue.empty():
            actions.append(self._queue.get_nowait())
        return actions


def icon_image(size=64):
    """A white speaker on a dark disc, drawn at run time so no image file has to ship."""
    from PIL import Image, ImageDraw

    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    u = size / 64
    draw.ellipse((0, 0, size - 1, size - 1), fill=(32, 32, 32, 255))
    draw.polygon([(16 * u, 26 * u), (26 * u, 26 * u), (38 * u, 16 * u), (38 * u, 48 * u), (26 * u, 38 * u),
                  (16 * u, 38 * u)], fill=(255, 255, 255, 255))
    draw.arc((34 * u, 22 * u, 50 * u, 42 * u), -60, 60, fill=(255, 255, 255, 255), width=max(1, int(3 * u)))
    return image


class TrayIcon:
    """The icon in the notification area. The camera loop calls set_paused; the menu greys out what cannot be used."""

    def __init__(self, actions):
        import pystray

        self.paused = False
        self.per_app = False
        entries = [pystray.MenuItem(label, self._sender(action), enabled=self._enabled(action),
                                    checked=self._checked if action == "app_volume" else None)
                   for label, action in MENU]
        self.icon = pystray.Icon("hand-gesture-volume-control", icon_image(), TITLE, pystray.Menu(*entries))
        self.actions = actions

    def _sender(self, action):
        return lambda icon, item: self.actions.put(action)

    def _enabled(self, action):
        return lambda item: enabled(action, self.paused)

    def _checked(self, item):
        return self.per_app

    def set_per_app(self, per_app):
        self.per_app = per_app
        self.icon.update_menu()

    def set_paused(self, paused):
        """The menu is built when it is updated, not when it opens, so it must be told."""
        self.paused = paused
        self.icon.update_menu()

    def start(self):
        self.icon.run_detached()

    def stop(self):
        self.icon.stop()
