"""The small JSON file that keeps what the user set up on this computer: the pinch range and the camera."""
import json
import os


def read(path):
    """The saved values, or {} when there is no file. ValueError when the file is not such a profile."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict):
        raise ValueError("not a JSON object")
    return data


def update(path, **values):
    """Change these values and keep the rest. An unreadable file is replaced; the folder is created."""
    try:
        data = read(path)
    except ValueError:
        data = {}
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({**data, **values}, f, indent=1)
