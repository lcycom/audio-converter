"""
解密管理器：自动识别加密格式并调用对应解密器。
支持插件式扩展 —— 新增解密器只需注册到 _DECRYPTORS。

支持的平台与格式：
  网易云音乐: NCM
  酷狗音乐:   KGM / KGMA / VPR
  QQ音乐:     QMC0/QMC3/QMC4/QMC6/QMCFLAC/QMCOGG / MGG/MGG1 / MFLAC/MFLAC0/MFLAC1
  酷我音乐:   KWM / KWE
  虾米音乐:   XM / XAMI
  咪咕音乐:   MIGU
"""

import os
from typing import Callable, Optional

from .decryptor_ncm import decrypt_ncm, is_ncm_file
from .decryptor_kgm import decrypt_kgm, is_kgm_file
from .decryptor_qmc import decrypt_qmc, is_qmc_file
from .decryptor_kuwo import decrypt_kuwo, is_kuwo_file
from .decryptor_xiami import decrypt_xiami, is_xiami_file
from .decryptor_migu import decrypt_migu, is_migu_file


_DECRYPTORS = [
    {"name": "NCM", "ext": ".ncm", "check": is_ncm_file, "decrypt": decrypt_ncm, "desc": "网易云音乐"},
    {"name": "KGM", "ext": ".kgm", "check": is_kgm_file, "decrypt": decrypt_kgm, "desc": "酷狗音乐"},
    {"name": "KGMA", "ext": ".kgma", "check": is_kgm_file, "decrypt": decrypt_kgm, "desc": "酷狗音乐"},
    {"name": "VPR", "ext": ".vpr", "check": is_kgm_file, "decrypt": decrypt_kgm, "desc": "酷狗音乐"},
    {"name": "QMC", "ext": ".qmc*", "check": is_qmc_file, "decrypt": decrypt_qmc, "desc": "QQ音乐(QMC0/3/4/6/FLAC/OGG)"},
    {"name": "MGG", "ext": ".mgg*", "check": is_qmc_file, "decrypt": decrypt_qmc, "desc": "QQ音乐(MGG/MGG1)"},
    {"name": "MFLAC", "ext": ".mflac*", "check": is_qmc_file, "decrypt": decrypt_qmc, "desc": "QQ音乐(MFLAC/MFLAC0/1)"},
    {"name": "KWM", "ext": ".kwm", "check": is_kuwo_file, "decrypt": decrypt_kuwo, "desc": "酷我音乐"},
    {"name": "KWE", "ext": ".kwe", "check": is_kuwo_file, "decrypt": decrypt_kuwo, "desc": "酷我音乐"},
    {"name": "XM", "ext": ".xm", "check": is_xiami_file, "decrypt": decrypt_xiami, "desc": "虾米音乐"},
    {"name": "XAMI", "ext": ".xami", "check": is_xiami_file, "decrypt": decrypt_xiami, "desc": "虾米音乐"},
    {"name": "MIGU", "ext": ".migu*", "check": is_migu_file, "decrypt": decrypt_migu, "desc": "咪咕音乐"},
]


def register_decryptor(name: str, ext: str, check: Callable, decrypt: Callable, desc: str = ""):
    """注册自定义解密器（插件式扩展）"""
    _DECRYPTORS.append({
        "name": name, "ext": ext, "check": check, "decrypt": decrypt, "desc": desc
    })


def get_supported_formats() -> list:
    """返回支持的加密格式列表"""
    return [{"name": d["name"], "ext": d["ext"], "desc": d["desc"]} for d in _DECRYPTORS]


def get_platform_summary() -> list:
    """按平台汇总支持的格式"""
    platforms = {}
    for d in _DECRYPTORS:
        desc = d["desc"]
        if desc not in platforms:
            platforms[desc] = []
        platforms[desc].append(d["ext"])
    return [{"platform": k, "formats": v} for k, v in platforms.items()]


def detect_format(path: str) -> Optional[dict]:
    """检测文件属于哪种加密格式，返回解密器信息或 None"""
    for d in _DECRYPTORS:
        try:
            if d["check"](path):
                return d
        except Exception:
            continue
    return None


def is_encrypted_file(path: str) -> bool:
    """判断是否为已知的加密音频文件"""
    return detect_format(path) is not None


def decrypt_file(
    input_path: str,
    output_dir: str = None,
    progress_callback: Callable = None,
    enabled_decryptors: list = None,
def decrypt_file(
    input_path: str,
    output_dir: str = None,
    progress_callback: Callable = None,
    enabled_decryptors: list = None,
    online_fetch: bool = False,
    fetch_image: bool = True,
    fetch_lyrics: bool = True,
) -> dict:
    """
    自动识别并解密加密音频文件。

    Args:
        input_path: 输入文件路径
        output_dir: 输出目录（None 则同目录）
        progress_callback: 进度回调 0.0~1.0
        enabled_decryptors: 启用的解密器名称列表（None 表示全部启用）
        online_fetch: 元数据不足时是否联网查找补全
        fetch_image: 是否查找/下载封面图片
        fetch_lyrics: 是否查找/下载歌词

    Returns:
        解密结果 dict
    """
    decryptor = detect_format(input_path)
    if decryptor is None:
        raise ValueError(f"不支持的加密格式: {input_path}")

    if enabled_decryptors is not None and decryptor["name"] not in enabled_decryptors:
        raise ValueError(f"解密器 {decryptor['name']} 未启用")

    result = decryptor["decrypt"](input_path, output_dir, progress_callback)

    output_path = result.get("output_path", "")
    if not output_path or not os.path.isfile(output_path):
        return result

    title = result.get("title", "")
    artist = result.get("artist", "")
    album = result.get("album", "")
    album_artist = result.get("album_artist", "")
    year = result.get("year", "")
    track_number = result.get("track_number", "")
    genre = result.get("genre", "")
    image_data = None
    image_mime = None
    lyrics = None

    sibling_img, sib_img_mime, sib_lrc = None, None, None
    try:
        from .extra_assets import find_and_load_assets
        sibling_img, sib_img_mime, sib_lrc = find_and_load_assets(input_path)
    except Exception:
        pass

    if fetch_image and sibling_img:
        image_data = sibling_img
        image_mime = sib_img_mime
    if fetch_lyrics and sib_lrc:
        lyrics = sib_lrc

    need_online = online_fetch and (
        not title or not artist or not album or
        (fetch_image and not image_data) or
        (fetch_lyrics and not lyrics)
    )

    online_result = None
    if need_online:
        try:
            from .metadata_fetcher import fetch_full_metadata, is_metadata_sufficient
            search_title = title or os.path.splitext(os.path.basename(input_path))[0]
            online_result = fetch_full_metadata(
                search_title, artist,
                fetch_image=fetch_image and not image_data,
                fetch_lyrics=fetch_lyrics and not lyrics,
            )
            if online_result.get("found"):
                if not title:
                    title = online_result.get("title", "")
                if not artist:
                    artist = online_result.get("artist", "")
                if not album:
                    album = online_result.get("album", "")
                if not year:
                    year = online_result.get("year", "")
                if not image_data and online_result.get("image_data"):
                    image_data = online_result["image_data"]
                    image_mime = online_result.get("image_mime")
                if not lyrics and online_result.get("lyrics"):
                    lyrics = online_result["lyrics"]
        except Exception as e:
            print(f"[online] 联网查找失败: {e}")

    metadata_written = False
    has_any_metadata = any([title, artist, album, year, genre, image_data, lyrics])
    if has_any_metadata:
        try:
            from .metadata import write_metadata
            metadata_written = write_metadata(
                output_path,
                title=title,
                artist=artist,
                album=album,
                album_artist=album_artist,
                year=year,
                track_number=track_number,
                genre=genre,
                image_data=image_data,
                image_mime=image_mime or "image/jpeg",
                lyrics=lyrics or "",
            )
        except Exception as e:
            print(f"[metadata] 写入失败: {e}")

    result["metadata_written"] = metadata_written
    result["online_fetched"] = bool(online_result and online_result.get("found"))
    result["has_image"] = bool(image_data)
    result["has_lyrics"] = bool(lyrics)
    return result
