"""Download the hand tracker the web page uses into web/tracker/, pinned by checksum.

  python tools/fetch_web_tracker.py

The page serves these files itself, so it never talks to another host. They are 27 MB and not kept in git.
"""
import hashlib
import io
import tarfile
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "web" / "tracker"
PACKAGE = ("https://registry.npmjs.org/@mediapipe/tasks-vision/-/tasks-vision-0.10.21.tgz",
           "343736570f433c0100ffc360dbe70f09cc502a5fc573f5cd95954692edc9cfde")
FILES = {
    "hand_landmarker.task": (
        "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task",
        "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"),
    "LICENSE": ("https://raw.githubusercontent.com/google-ai-edge/mediapipe/v0.10.21/LICENSE", "8707eef0533987efc5b155d64761eeb6e20793f50b9bd1a68dad1cf4719d0ed8"),
}


def download(url, sha256):
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise SystemExit(f"checksum of {url} does not match")
    return data


def main():
    (OUT / "wasm").mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(download(*PACKAGE))) as package:
        for member in package.getmembers():
            name = member.name.removeprefix("package/")
            if name == "vision_bundle.mjs" or name.startswith("wasm/"):
                (OUT / name).write_bytes(package.extractfile(member).read())
    for name, source in FILES.items():
        (OUT / name).write_bytes(download(*source))
    print(f"tracker files are in {OUT}")


if __name__ == "__main__":
    main()
