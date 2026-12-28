"""Control the Windows master volume with the thumb-to-index pinch seen by the webcam; a held fist mutes and a still open palm sends play/pause."""
import sys
import time

import cv2
import mediapipe as mp
from pycaw.pycaw import AudioUtilities

import app_volume
import calibration
import camera
import config
import guide
import media
from background import HotkeyPoller, Indicator, ShowFor, indicator_text, virtual_key
from diagnostics import MESSAGES, CameraCheck, brightness
from tray import ActionQueue, TrayIcon
from gestures import GestureHold, PalmHold, is_fist, is_palm
from lock import VolumeLock
from mapping import THUMB_TIP, INDEX_TIP, pinch_ratio, pinch_to_percent, percent_to_decibel, smooth

ESC = 27
ENTER = 13  # skips the first-run guide
NOTICE_SECONDS = 4  # how long the calibration result stays on screen
PLAY_PAUSE_NOTICE_SECONDS = 1.5


class HandTracker:
    """Wraps MediaPipe Hands so each frame is processed once."""

    def __init__(self):
        self.hands = mp.solutions.hands.Hands(
            max_num_hands=config.MAX_HANDS,
            min_detection_confidence=config.DETECTION_CONFIDENCE,
        )
        self.draw = mp.solutions.drawing_utils

    def process(self, frame):
        """Returns the landmarks of the first hand as [id, x, y] pixel points, drawing the hand on `frame`."""
        hand = self.first_hand(frame)
        if hand is None:
            return []
        self.draw.draw_landmarks(frame, hand, mp.solutions.hands.HAND_CONNECTIONS)
        height, width, _ = frame.shape
        return [[i, int(p.x * width), int(p.y * height)] for i, p in enumerate(hand.landmark)]

    def first_hand(self, frame):
        """MediaPipe's landmarks of the first hand (x and y as fractions of the frame), or None."""
        result = self.hands.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        return result.multi_hand_landmarks[0] if result.multi_hand_landmarks else None


def gesture_for(action):
    """The gesture mapped to a one-shot action, or None when none is."""
    return next((g for g, a in config.GESTURE_MAP.items() if a == action), None)


def open_volume_control():
    """The default speaker's endpoint volume (pycaw 2024+ exposes it as a property)."""
    return AudioUtilities.GetSpeakers().EndpointVolume


class CameraSource:
    """The camera in use: CAMERA_INDEX, else the one chosen last time, else the first that gives pictures."""

    def __init__(self):
        self.current = None
        self.cap = None

    def open(self):
        """Open the wanted camera; returns whether one works. The others are tried when it does not."""
        if self.current is None and config.CAMERA_INDEX is not None:
            return self._first_working([camera.by_index(config.CAMERA_INDEX)])
        cameras = camera.available()
        wanted = camera.find(cameras, self.current or camera.saved(config.CALIBRATION_FILE))
        candidates = camera.in_order(cameras, wanted)
        if wanted is None and self.current is not None:  # after Stop and Start: a camera known only by number
            candidates.insert(0, self.current)
        return self._first_working(candidates or [camera.by_index(0)])

    def next(self):
        """Switch to the next camera that works and remember it; returns what to tell the user."""
        cameras = camera.available()
        before = camera.find(cameras, self.current) or next((c for c in cameras if c.index == self.current.index), None)
        others = [c for c in camera.in_order(cameras, before) if c != before]
        if not others:
            return f"Only one camera found: {self.current.name}"
        self.close()
        if self._first_working(others):
            camera.save(config.CALIBRATION_FILE, self.current)
            return f"Camera: {camera.label(self.current, cameras)}"
        self._first_working([self.current])
        return f"No other camera works, still on {self.current.name}"

    def _first_working(self, cameras):
        for candidate in cameras:
            self.cap = camera.open_camera(candidate)
            if self.cap is not None:
                self.current = candidate
                return True
        return False

    def read(self):
        return self.cap.read() if self.cap is not None else (False, None)

    def close(self):
        if self.cap is not None:
            self.cap.release()
            self.cap = None


def new_camera_check():
    return CameraCheck(time.monotonic(), config.DARK_LEVEL, config.DARK_SECONDS, config.NO_HAND_SECONDS)


def draw_guide(frame, lines):
    """The steps in a dark panel along the bottom, right of the volume bar."""
    height, width = frame.shape[:2]
    top = height - 36 - 30 * len(lines)
    cv2.rectangle(frame, (130, top), (width - 10, height - 10), (30, 30, 30), cv2.FILLED)
    for i, (text, ticked) in enumerate(lines + [("Enter: skip", False)]):
        colour = (0, 220, 0) if ticked else (255, 255, 255)
        cv2.putText(frame, text, (142, top + 24 + 30 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.55, colour, 1, cv2.LINE_AA)


def list_cameras():
    cameras = camera.available()
    chosen = camera.find(cameras, camera.saved(config.CALIBRATION_FILE))
    for c in cameras:
        print(f"{c.index}: {c.name}{'  (chosen)' if c == chosen else ''}")
    if not cameras:
        print("No camera found")


def main():
    args = sys.argv[1:]
    tray_mode = config.TRAY or "--tray" in args
    background = config.BACKGROUND or "--background" in args or tray_mode
    if "--check" in args:  # packaging smoke test: load the models and exit, touching no camera or speaker
        HandTracker()
        camera.available()
        return
    if "--list-cameras" in args:
        list_cameras()
        return
    source = CameraSource()
    if not source.open():
        raise SystemExit("Cannot open a camera: connect one, or close the program that is using it"
                         if config.CAMERA_INDEX is None else
                         f"Cannot open camera {config.CAMERA_INDEX}; see --list-cameras, or unset CAMERA_INDEX")
    check = new_camera_check()
    tracker = HandTracker()
    volume = open_volume_control()
    min_db, max_db, _ = volume.GetVolumeRange()
    percent = 0.0
    smoothed = None
    lock = VolumeLock()
    pinch_range = calibration.load(config.CALIBRATION_FILE) or (config.PINCH_MIN_RATIO, config.PINCH_MAX_RATIO)
    session = None
    notice, notice_until = f"Camera: {source.current.name}", time.monotonic() + NOTICE_SECONDS
    fist = GestureHold(config.MUTE_HOLD_FRAMES)
    drives_volume = config.GESTURE_MAP["pinch"] == "volume"
    mute_gesture = gesture_for("mute")
    palm = PalmHold(config.PALM_HOLD_FRAMES, config.PALM_STILL_MOVE)

    def fire(action):
        """Run the one-shot action a held gesture is mapped to."""
        nonlocal smoothed, notice, notice_until
        if action == "mute":
            volume.SetMute(not volume.GetMute(), None)
        elif action == "play_pause":
            media.toggle_play_pause()
            notice, notice_until = "Play/pause", time.monotonic() + PLAY_PAUSE_NOTICE_SECONDS
        elif action == "lock":
            lock.toggle(percent)
            smoothed = None

    if background:
        hotkeys = HotkeyPoller({"lock": virtual_key(config.LOCK_KEY), "calibrate": virtual_key(config.CALIBRATE_KEY),
                                "camera": virtual_key(config.CAMERA_KEY), "quit": virtual_key(config.QUIT_KEY)})
        indicator, show_for = Indicator(), ShowFor(config.INDICATOR_SECONDS)
    if tray_mode:
        menu_actions = ActionQueue()
        tray = TrayIcon(menu_actions)
        tray.start()
    first_run = None
    if not background and guide.needed(config.CALIBRATION_FILE):
        first_run = guide.Guide(config.CALIBRATE_KEY, drives_volume)
    paused = False
    per_app, volume_label, applied = False, "Volume", None
    try:
        while True:
            if paused:  # camera released: wait for Start or Quit from the tray or the hotkeys
                waiting = hotkeys.poll() + menu_actions.drain()
                if "quit" in waiting:
                    break
                if "start" in waiting:
                    if not source.open():
                        notice, notice_until = "Cannot open a camera", time.monotonic() + NOTICE_SECONDS
                    else:
                        paused, check = False, new_camera_check()
                        tray.set_paused(False)
                        smoothed, session = None, None
                        fist.update(False)
                        palm.update(False)
                if notice_until > time.monotonic():
                    indicator.show(notice)
                else:
                    indicator.hide()
                indicator.pump()
                time.sleep(0.1)
                continue
            ok, frame = source.read()
            if not ok:
                print("Camera error")
                break
            level = brightness(frame)  # before anything is drawn on it
            frame = cv2.flip(frame, 1)
            points = tracker.process(frame)
            if points:
                x1, y1 = points[THUMB_TIP][1:]
                x2, y2 = points[INDEX_TIP][1:]
                cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
                ratio = pinch_ratio(points)
                fist_seen = session is None and is_fist(points, config.FIST_MAX_EXTENSION, config.FIST_MAX_THUMB_REACH)
                if fist.update(fist_seen):  # no one-shot action while a calibration sweeps the pinch
                    fire(config.GESTURE_MAP["fist"])
                palm_seen = (config.PALM_PLAY_PAUSE and session is None and not fist_seen
                             and is_palm(points, config.PALM_MIN_EXTENSION, config.PALM_MIN_THUMB_EXTENSION))
                if palm.update(palm_seen, points if palm_seen else None):
                    fire(config.GESTURE_MAP["palm"])
                if session is not None:
                    session.add(ratio)  # the volume stays put while the user sweeps the pinch
                elif drives_volume and ratio is not None and not fist.forming and not palm.forming:
                    # a closing fist also closes the pinch, and an open palm is a fully open pinch: hold the
                    # volume until the hand is neither
                    smoothed = smooth(smoothed, ratio, config.SMOOTHING_ALPHA)
                    live_percent = pinch_to_percent(smoothed, *pinch_range)
                    percent = lock.resolve(live_percent)
                    if not per_app:
                        volume.SetMasterVolumeLevel(percent_to_decibel(percent, min_db, max_db), None)
                    elif not lock.locked:  # a locked volume touches no program: the one in front changes
                        program = app_volume.front_program()
                        if (program, int(percent)) != applied:  # listing the sessions takes about 15 ms
                            applied = program, int(percent)
                            found = app_volume.set_program_volume(percent, program, AudioUtilities.GetAllSessions())
                            volume_label = app_volume.label(program, found)
                            if not found:
                                volume.SetMasterVolumeLevel(percent_to_decibel(percent, min_db, max_db), None)
                for point in ((x1, y1), (x2, y2), (cx, cy)):
                    cv2.circle(frame, point, 15, (255, 0, 255), cv2.FILLED)
                cv2.line(frame, (x1, y1), (x2, y2), (255, 0, 255), 3)
                if percent == 0:
                    cv2.circle(frame, (cx, cy), 15, (0, 255, 0), cv2.FILLED)
            else:
                smoothed = None
                fist.update(False)
                palm.update(False)
            now = time.monotonic()
            known = check.problem
            problem = check.update(level, bool(points), now)
            if background and problem != known and check.worth_a_popup and session is None:
                notice, notice_until = MESSAGES[problem], now + NOTICE_SECONDS
            if session is not None and session.done(now):
                try:
                    pinch_range = calibration.calibrate(session.ratios)
                    calibration.save(config.CALIBRATION_FILE, *pinch_range)
                    notice = f"Calibrated: {pinch_range[0]} to {pinch_range[1]}"
                    if first_run:
                        first_run.observe(calibrated=True)
                except calibration.CalibrationError as e:
                    notice = f"Calibration failed: {e}"
                session, smoothed, notice_until = None, None, now + NOTICE_SECONDS
            bar_top = int(400 - percent * 2.5)
            cv2.rectangle(frame, (50, 150), (85, 400), (0, 255, 0), 3)
            cv2.rectangle(frame, (50, bar_top), (85, 400), (0, 255, 0), cv2.FILLED)
            cv2.putText(frame, f"{int(percent)}%", (40, 450), cv2.FONT_HERSHEY_COMPLEX, 1, (0, 250, 0), 3)
            if lock.locked:
                cv2.putText(frame, f"LOCKED ({config.LOCK_KEY} to unlock)", (40, 100), cv2.FONT_HERSHEY_COMPLEX, 1, (0, 0, 255), 3)
            if volume.GetMute():
                cv2.putText(frame, f"MUTED (hold a {mute_gesture} to unmute)" if mute_gesture else "MUTED", (40, 60), cv2.FONT_HERSHEY_COMPLEX, 0.8, (0, 0, 255), 2)
            if session is not None:
                cv2.putText(frame, f"CALIBRATING {session.remaining(now):.0f}s: open and close the pinch", (40, 130),
                            cv2.FONT_HERSHEY_COMPLEX, 0.7, (255, 255, 0), 2)
            elif now < notice_until:
                cv2.putText(frame, notice[:60], (40, 130), cv2.FONT_HERSHEY_COMPLEX, 0.7, (255, 255, 0), 2)
            elif problem:
                cv2.putText(frame, MESSAGES[problem], (40, 130), cv2.FONT_HERSHEY_COMPLEX, 0.7, (0, 165, 255), 2)
            if background:
                actions = hotkeys.poll() + (menu_actions.drain() if tray_mode else [])
                if session is not None:
                    text = f"Calibrating {session.remaining(now):.0f}s: open and close the pinch"
                elif now < notice_until:
                    text = notice
                else:
                    text = indicator_text(percent, lock.locked, volume.GetMute(), volume_label)
                if show_for.visible(text, now):
                    indicator.show(text)
                else:
                    indicator.hide()
                indicator.pump()
            else:
                if first_run:
                    draw_guide(frame, first_run.lines())
                cv2.imshow("Hand", frame)
                key = cv2.waitKey(1)
                # shortcut: a failed save only brings the guide back next time
                if first_run and (first_run.observe(hand=bool(points), percent=percent if smoothed is not None else None)
                                  or key == ENTER):
                    guide.mark_done(config.CALIBRATION_FILE)
                    if first_run.finished:
                        notice, notice_until = "Guide done: you are set", time.monotonic() + NOTICE_SECONDS
                    first_run = None
                actions = [name for name, wanted in (("quit", ESC), ("lock", ord(config.LOCK_KEY)),
                                                     ("calibrate", ord(config.CALIBRATE_KEY)),
                                                     ("camera", ord(config.CAMERA_KEY))) if key == wanted]
            if "quit" in actions:
                break
            if "stop" in actions:
                source.close()
                paused, session = True, None
                tray.set_paused(True)
                indicator.hide()
                continue
            if "app_volume" in actions:
                per_app, volume_label, applied = not per_app, "Volume", None
                tray.set_per_app(per_app)
                notice = "Pinch: the program in front" if per_app else "Pinch: master volume"
                notice_until = time.monotonic() + NOTICE_SECONDS
            if "lock" in actions:
                lock.toggle(percent)
                smoothed = None
            if "camera" in actions and session is None:
                notice, notice_until = source.next(), time.monotonic() + NOTICE_SECONDS
                smoothed, check = None, new_camera_check()
                fist.update(False)
                palm.update(False)
            if "calibrate" in actions and session is None:
                session = calibration.CalibrationSession(time.monotonic(), config.CALIBRATION_SECONDS)
    finally:
        source.close()
        cv2.destroyAllWindows()
        if tray_mode:
            tray.stop()
        if background:
            indicator.close()


if __name__ == "__main__":
    main()
