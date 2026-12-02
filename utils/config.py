"""应用配置管理"""

import os
import json
from typing import Any

DEFAULT_CONFIG = {
    "output_format": "mp3",
    "bitrate": "320k",
    "sample_rate": None,
    "output_dir": "",
    "same_dir": True,
    "enabled_decryptors": None,
    "ffmpeg_path": "",
    "theme": "light",
    "recent_dirs": [],
}

CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".audio_converter")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")


def load_config() -> dict:
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            config = json.load(f)
        merged = DEFAULT_CONFIG.copy()
        merged.update(config)
        return merged
    except (FileNotFoundError, json.JSONDecodeError):
        return DEFAULT_CONFIG.copy()


def save_config(config: dict):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


def get_config(key: str, default: Any = None) -> Any:
    config = load_config()
    return config.get(key, default)


def set_config(key: str, value: Any):
    config = load_config()
    config[key] = value
    save_config(config)
