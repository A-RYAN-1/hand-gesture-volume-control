"""Which camera to use: the cameras Windows reports, the saved choice and the next one.

Kept free of OpenCV imports at module level (they load only when cameras are listed or opened), so the
choice can be tested without a webcam.
"""
from typing import NamedTuple

import profile_file

ANY_BACKEND = 0  # cv2.CAP_ANY


class Camera(NamedTuple):
    index: int
    name: str
    path: str = ""  # Windows' id of the device; it stays the same when the index changes
    backend: int = ANY_BACKEND


def by_index(index):
    """A camera known only by its number (CAMERA_INDEX, or when cameras cannot be listed)."""
    return Camera(index, f"camera {index}")


def available():
    """The connected cameras in Windows' order, found without switching any of them on; empty when Windows cannot list them."""
    import cv2
    try:
        from cv2_enumerate_cameras import enumerate_cameras
    except ModuleNotFoundError:
        raise  # not installed or not packaged: a fault of ours, not of this Windows
    except ImportError:  # Windows N and Server lack Media Foundation (MF.dll); camera 0 is tried instead
        return []

    return [Camera(c.index, c.name, c.path or "", c.backend) for c in enumerate_cameras(cv2.CAP_MSMF)]


def open_camera(camera):
    """An open capture that delivers pictures, or None. Some busy cameras open and then never give a frame."""
    import cv2

    cap = cv2.VideoCapture(camera.index, camera.backend)
    if cap.isOpened() and cap.read()[0]:
        return cap
    cap.release()
    return None


def saved(path):
    """The camera chosen last time, or None."""
    try:
        entry = profile_file.read(path).get("camera")
        return Camera(-1, str(entry["name"]), str(entry["path"])) if entry else None
    except (ValueError, KeyError, TypeError):
        return None


def save(path, camera):
    profile_file.update(path, camera={"name": camera.name, "path": camera.path})


def find(cameras, wanted):
    """The listed camera that is `wanted`: the same device, else one with the same name, else None."""
    if wanted is None:
        return None
    same_device = (c for c in cameras if wanted.path and c.path == wanted.path)
    same_name = (c for c in cameras if c.name == wanted.name)
    return next(same_device, None) or next(same_name, None)


def in_order(cameras, first):
    """All cameras to try, `first` at the front (when it is listed) and the others after it, in turn."""
    if first not in cameras:
        return list(cameras)
    at = cameras.index(first)
    return cameras[at:] + cameras[:at]


def label(camera, cameras):
    """'Integrated Camera (1 of 2)', or just the name when there is nothing to choose from."""
    if len(cameras) > 1 and camera in cameras:
        return f"{camera.name} ({cameras.index(camera) + 1} of {len(cameras)})"
    return camera.name
