"""
音频转换器：基于 FFmpeg 的格式转换封装。
支持常见音频格式互转：MP3/FLAC/WAV/OGG/AAC/M4A/WMA/AIFF 等。
"""

import os
import subprocess
import json
from typing import Optional, Callable

SUPPORTED_OUTPUT_FORMATS = [
    ("MP3", "mp3", "最通用，有损压缩"),
    ("FLAC", "flac", "无损压缩"),
    ("WAV", "wav", "无损未压缩"),
    ("OGG", "ogg", "开源有损压缩"),
    ("AAC", "aac", "高效有损压缩"),
    ("M4A", "m4a", "Apple 格式"),
    ("WMA", "wma", "Windows Media"),
    ("AIFF", "aiff", "Apple 无损"),
]

BITRATE_PRESETS = [
    ("低 (128k)", "128k"),
    ("中 (192k)", "192k"),
    ("高 (256k)", "256k"),
    ("极高 (320k)", "320k"),
    ("无损 (自动)", None),
]

SAMPLE_RATE_PRESETS = [
    ("自动", None),
    ("44100 Hz", "44100"),
    ("48000 Hz", "48000"),
    ("96000 Hz", "96000"),
    ("192000 Hz", "192000"),
]


def find_ffmpeg(ffmpeg_path: str = None) -> Optional[str]:
    """查找 FFmpeg 可执行文件"""
    import sys as _sys

    if ffmpeg_path and os.path.isfile(ffmpeg_path):
        return ffmpeg_path

    if hasattr(_sys, "_MEIPASS"):
        for name in ("ffmpeg", "ffmpeg.exe"):
            for sub in ("", "bin"):
                p = os.path.join(_sys._MEIPASS, sub, name) if sub else os.path.join(_sys._MEIPASS, name)
                if os.path.isfile(p):
                    return p

    for name in ("ffmpeg", "ffmpeg.exe"):
        try:
            result = subprocess.run(
                [name, "-version"],
                capture_output=True, timeout=5, text=True
            )
            if result.returncode == 0:
                return name
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue

    bundled = os.path.join(os.path.dirname(__file__), "..", "bin", "ffmpeg")
    if os.path.isfile(bundled):
        return os.path.abspath(bundled)
    bundled_exe = bundled + ".exe"
    if os.path.isfile(bundled_exe):
        return os.path.abspath(bundled_exe)

    try:
        import imageio_ffmpeg
        ff_pkg = imageio_ffmpeg.get_ffmpeg_exe()
        if ff_pkg and os.path.isfile(ff_pkg):
            return ff_pkg
    except Exception:
        pass

    return None


def get_audio_info(input_path: str, ffmpeg_path: str = None) -> dict:
    """获取音频文件信息"""
    ff = find_ffmpeg(ffmpeg_path)
    if ff is None:
        raise RuntimeError("未找到 FFmpeg，请安装或将其加入 PATH")

    cmd = [
        ff, "-i", input_path,
        "-f", "json", "-show_format", "-show_streams",
    ]
    try:
        result = subprocess.run(
            [ff, "-i", input_path],
            capture_output=True, text=True, timeout=10
        )
        info = {"path": input_path, "size": os.path.getsize(input_path)}
        return info
    except Exception:
        return {"path": input_path, "size": 0}


def convert_audio(
    input_path: str,
    output_path: str,
    output_format: str = "mp3",
    bitrate: str = None,
    sample_rate: str = None,
    ffmpeg_path: str = None,
    progress_callback: Callable = None,
) -> str:
    """
    转换音频格式。
    
    Args:
        input_path: 输入文件
        output_path: 输出文件路径
        output_format: 目标格式 (mp3/flac/wav/ogg/aac/m4a/wma/aiff)
        bitrate: 比特率 (如 "320k")，None 表示自动
        sample_rate: 采样率 (如 "44100")，None 表示自动
        ffmpeg_path: FFmpeg 路径
        progress_callback: 进度回调
    
    Returns:
        输出文件路径
    """
    ff = find_ffmpeg(ffmpeg_path)
    if ff is None:
        raise RuntimeError("未找到 FFmpeg，请安装 FFmpeg 或将其加入 PATH 环境变量")

    fmt = output_format.lower().lstrip(".")

    cmd = [ff, "-y", "-i", input_path]

    codec_map = {
        "mp3": "libmp3lame",
        "flac": "flac",
        "wav": "pcm_s16le",
        "ogg": "libvorbis",
        "aac": "aac",
        "m4a": "aac",
        "wma": "wmav2",
        "aiff": "pcm_s16be",
    }

    codec = codec_map.get(fmt)
    if codec:
        cmd.extend(["-acodec", codec])

    if bitrate and fmt in ("mp3", "ogg", "aac", "m4a", "wma"):
        cmd.extend(["-ab", bitrate])

    if sample_rate:
        cmd.extend(["-ar", sample_rate])

    if fmt in ("mp3",):
        cmd.extend(["-map", "0:a:0"])

    cmd.extend(["-vn", output_path])

    if progress_callback:
        progress_callback(0.0)

    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
    )

    duration = None
    while True:
        line = process.stderr.readline()
        if not line and process.poll() is not None:
            break
        if "Duration:" in line and duration is None:
            try:
                dur_str = line.split("Duration:")[1].split(",")[0].strip()
                h, m, s = dur_str.split(":")
                duration = float(h) * 3600 + float(m) * 60 + float(s)
            except Exception:
                pass
        if "time=" in line and duration and progress_callback:
            try:
                time_str = line.split("time=")[1].split()[0]
                h, m, s = time_str.split(":")
                current = float(h) * 3600 + float(m) * 60 + float(s)
                progress_callback(min(current / duration, 0.99))
            except Exception:
                pass

    if process.returncode != 0:
        error_output = process.stderr.read()
        raise RuntimeError(f"FFmpeg 转换失败: {error_output[-500:]}")

    if progress_callback:
        progress_callback(1.0)

    return output_path


def is_supported_audio(path: str) -> bool:
    """判断是否为支持的音频文件（基于扩展名）"""
    audio_exts = {
        ".mp3", ".flac", ".wav", ".ogg", ".aac", ".m4a",
        ".wma", ".aiff", ".aif", ".opus", ".amr", ".ape",
        ".alac", ".dsf", ".dff", ".mka", ".ac3", ".dts",
    }
    ext = os.path.splitext(path)[1].lower()
    return ext in audio_exts
