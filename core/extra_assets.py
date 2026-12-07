"""
同名资源查找模块 —— 解密后自动查找同目录下的同名图片和歌词文件。

场景：QQ音乐/酷狗等客户端下载时勾选"同时下载专辑图片/歌词"，
会在同目录生成同名 .jpg / .lrc 文件。本模块查找并读取这些文件，
嵌入到解密后的输出文件中。
"""

import os
from typing import Optional, Tuple

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".webp", ".gif")
LYRICS_EXTS = (".lrc", ".txt")

GENERIC_IMAGE_NAMES = (
    "cover", "folder", "album", "AlbumArtSmall",
    "albumart", "front", "thumb",
)


def find_sibling_image(input_path: str) -> Optional[str]:
    """
    查找与输入文件同目录的同名图片文件。
    优先查找同名图片，其次查找通用封面名。
    """
    directory = os.path.dirname(input_path) or "."
    base_name = os.path.splitext(os.path.basename(input_path))[0]

    for ext in IMAGE_EXTS:
        candidate = os.path.join(directory, base_name + ext)
        if os.path.isfile(candidate):
            return candidate

    for ext in IMAGE_EXTS:
        lower = base_name.lower()
        candidate = os.path.join(directory, lower + ext)
        if os.path.isfile(candidate) and candidate != os.path.join(directory, base_name + ext):
            return candidate

    for generic in GENERIC_IMAGE_NAMES:
        for ext in IMAGE_EXTS:
            candidate = os.path.join(directory, generic + ext)
            if os.path.isfile(candidate):
                return candidate
            candidate = os.path.join(directory, generic + ext.upper())
            if os.path.isfile(candidate):
                return candidate

    return None


def find_sibling_lyrics(input_path: str) -> Optional[str]:
    """查找与输入文件同目录的同名歌词文件。"""
    directory = os.path.dirname(input_path) or "."
    base_name = os.path.splitext(os.path.basename(input_path))[0]

    for ext in LYRICS_EXTS:
        candidate = os.path.join(directory, base_name + ext)
        if os.path.isfile(candidate):
            return candidate

    for ext in LYRICS_EXTS:
        lower = base_name.lower()
        candidate = os.path.join(directory, lower + ext)
        if os.path.isfile(candidate):
            return candidate

    return None


def load_image(path: str) -> Optional[bytes]:
    """读取图片文件为 bytes"""
    try:
        with open(path, "rb") as f:
            return f.read()
    except Exception:
        return None


def load_lyrics(path: str) -> Optional[str]:
    """读取歌词文件为字符串"""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except UnicodeDecodeError:
        try:
            with open(path, "r", encoding="gbk") as f:
                return f.read()
        except Exception:
            return None
    except Exception:
        return None


def get_image_mime(data: bytes) -> str:
    """根据图片数据判断 MIME 类型"""
    if data[:4] == b"\x89PNG":
        return "image/png"
    if data[:2] == b"\xff\xd8":
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:2] == b"BM":
        return "image/bmp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    return "image/jpeg"


def find_and_load_assets(input_path: str) -> Tuple[Optional[bytes], Optional[str], Optional[str]]:
    """
    查找并加载同目录同名图片和歌词。
    Returns:
        (image_data, image_mime, lyrics_text)
    """
    image_data = None
    image_mime = None
    lyrics_text = None

    img_path = find_sibling_image(input_path)
    if img_path:
        image_data = load_image(img_path)
        if image_data:
            image_mime = get_image_mime(image_data)

    lrc_path = find_sibling_lyrics(input_path)
    if lrc_path:
        lyrics_text = load_lyrics(lrc_path)

    return image_data, image_mime, lyrics_text
