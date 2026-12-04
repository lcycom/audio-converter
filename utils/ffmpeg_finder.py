"""FFmpeg 查找与下载辅助"""

import os
import sys
import subprocess
from typing import Optional


def find_ffmpeg() -> Optional[str]:
    if hasattr(sys, "_MEIPASS"):
        for name in ("ffmpeg", "ffmpeg.exe"):
            for subdir in ("", "bin"):
                path = os.path.join(sys._MEIPASS, subdir, name) if subdir else os.path.join(sys._MEIPASS, name)
                if os.path.isfile(path):
                    return path

    if os.name == "nt":
        names = ["ffmpeg.exe", "ffmpeg"]
    else:
        names = ["ffmpeg"]

    for name in names:
        try:
            result = subprocess.run(
                [name, "-version"],
                capture_output=True, timeout=5, text=True
            )
            if result.returncode == 0:
                return name
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue

    bundled_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "bin")
    for name in names:
        path = os.path.join(bundled_dir, name)
        if os.path.isfile(path):
            return os.path.abspath(path)

    try:
        import imageio_ffmpeg
        ff_pkg = imageio_ffmpeg.get_ffmpeg_exe()
        if ff_pkg and os.path.isfile(ff_pkg):
            return ff_pkg
    except Exception:
        pass

    return None


def find_ffprobe() -> Optional[str]:
    if hasattr(sys, "_MEIPASS"):
        for name in ("ffprobe", "ffprobe.exe"):
            path = os.path.join(sys._MEIPASS, name)
            if os.path.isfile(path):
                return path

    if os.name == "nt":
        names = ["ffprobe.exe", "ffprobe"]
    else:
        names = ["ffprobe"]

    for name in names:
        try:
            result = subprocess.run(
                [name, "-version"],
                capture_output=True, timeout=5, text=True
            )
            if result.returncode == 0:
                return name
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue

    return None


def get_ffmpeg_version() -> Optional[str]:
    ff = find_ffmpeg()
    if ff is None:
        return None
    try:
        result = subprocess.run(
            [ff, "-version"],
            capture_output=True, timeout=5, text=True
        )
        return result.stdout.split("\n")[0] if result.stdout else None
    except Exception:
        return None
