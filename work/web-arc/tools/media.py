"""Preparation of images and videos for the website."""

import re
import shutil
import subprocess
from pathlib import Path

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov"}


def _has(command):
    return shutil.which(command) is not None


def prepare_icon(source, target, size=256):
    """Shrink an app icon to a reasonable edge length."""
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        if _has("sips"):
            subprocess.run(["sips", "-Z", str(size), str(source), "--out", str(target)],
                           check=True, capture_output=True)
            return
    except Exception:
        pass
    shutil.copy2(source, target)


def image_size(source):
    try:
        result = subprocess.run(
            ["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(source)],
            check=True, capture_output=True, text=True)
    except Exception:
        return None
    found = dict(re.findall(r"pixel(Width|Height): (\d+)", result.stdout))
    if "Width" in found and "Height" in found:
        return int(found["Width"]), int(found["Height"])
    return None


def prepare_image(source, target, max_width=1600, max_bytes=350_000):
    """Copy an image; oversized images are scaled down, large photos become JPEG."""
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        if not _has("sips"):
            raise RuntimeError
        size = image_size(source)
        if size and max(size) > max_width:
            subprocess.run(["sips", "-Z", str(max_width), str(source), "--out", str(target)],
                           check=True, capture_output=True)
            return target.name
        if source.stat().st_size > max_bytes and source.suffix.lower() != ".png":
            out = target.with_suffix(".jpg")
            subprocess.run(
                ["sips", "-Z", str(max_width), "--setProperty", "format", "jpeg",
                 "--setProperty", "formatOptions", "82", str(source), "--out", str(out)],
                check=True, capture_output=True)
            return out.name
    except Exception:
        pass
    shutil.copy2(source, target)
    return target.name


def prepare_video(source, target, max_megabytes=8, height=720):
    """Copy a video; large files are transcoded down to 720p."""
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        if source.stat().st_size > max_megabytes * 1024 * 1024 and _has("ffmpeg"):
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(source), "-vf", "scale=-2:%d" % height,
                 "-c:v", "libx264", "-crf", "26", "-preset", "veryfast", "-an",
                 "-movflags", "+faststart", str(target)],
                check=True, capture_output=True)
            return target.name
    except Exception:
        pass
    shutil.copy2(source, target)
    return target.name
