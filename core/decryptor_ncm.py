"""
NCM 格式解密模块（网易云音乐加密格式）

算法来源：公开技术，GitHub 上有大量开源实现（unlock-music / ncmdump 等）。
文件结构：[8字节magic][4字节key_len][key_data][4字节meta_len][meta_data][4字节CRC32][5字节skip][图片][RC4加密音频]

法律声明：仅限处理您自己合法获取的音频文件，请勿用于盗版或非法分发。
"""

import struct
import json
import os
from Crypto.Cipher import AES


CORE_KEY = bytes([
    0x68, 0x7A, 0x48, 0x52, 0x41, 0x6D, 0x73, 0x6F,
    0x35, 0x6B, 0x49, 0x6E, 0x62, 0x61, 0x58, 0x3A
])

META_KEY = bytes([
    0x23, 0x33, 0x72, 0x6B, 0x42, 0x69, 0x6E, 0x47,
    0x6D, 0x6F, 0x43, 0x6F, 0x6B, 0x46, 0x69, 0x7A
])

MAGIC = b"CTENFDAM"


def _pkcs7_unpad(data: bytes) -> bytes:
    pad_len = data[-1]
    if pad_len > 16 or pad_len == 0:
        return data
    return data[:-pad_len]


def _build_rc4_key_stream(key_data: bytes) -> bytearray:
    key_len = len(key_data)
    S = list(range(256))
    j = 0
    for i in range(256):
        j = (S[i] + j + key_data[i % key_len]) & 0xFF
        S[i], S[j] = S[j], S[i]

    stream = bytearray(256)
    for i in range(256):
        stream[i] = S[(S[i] + S[(i + S[i]) & 0xFF]) & 0xFF]
    return stream


def _split_image_and_audio(data: bytes):
    image_data = b""
    audio_data = data

    if data[:4] == b"\x89PNG":
        end_marker = b"IEND\xaeB`\x82"
        pos = data.find(end_marker)
        if pos > 0:
            image_data = data[:pos + 12]
            audio_data = data[pos + 12:]
    elif data[:2] == b"\xff\xd8":
        pos = data.rfind(b"\xff\xd9")
        if pos > 0:
            image_data = data[:pos + 2]
            audio_data = data[pos + 2:]

    return image_data, audio_data


def decrypt_ncm(input_path: str, output_dir: str = None, progress_callback=None) -> dict:
    """
    解密 NCM 文件，返回结果信息。
    
    Returns:
        dict with keys: output_path, format, title, artist, album, image_path
    """
    with open(input_path, "rb") as f:
        magic = f.read(8)
        if magic != MAGIC:
            raise ValueError(f"不是有效的 NCM 文件: {input_path}")

        key_data_len = struct.unpack("<I", f.read(4))[0]
        key_data = f.read(key_data_len)

        key_data = bytes([b ^ 0x64 for b in key_data])
        cipher = AES.new(CORE_KEY, AES.MODE_ECB)
        key_data = cipher.decrypt(key_data)
        key_data = _pkcs7_unpad(key_data)
        key_data = key_data[17:]

        key_stream = _build_rc4_key_stream(key_data)

        meta_data_len = struct.unpack("<I", f.read(4))[0]
        meta_json = {}
        if meta_data_len > 0:
            meta_data = f.read(meta_data_len)
            meta_data = bytes([b ^ 0x63 for b in meta_data])
            cipher = AES.new(META_KEY, AES.MODE_ECB)
            meta_data = cipher.decrypt(meta_data)
            meta_data = _pkcs7_unpad(meta_data)
            meta_data = meta_data[22:]
            try:
                meta_json = json.loads(meta_data.decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                meta_json = {}
        else:
            f.read(4)

        f.read(4)
        f.read(5)

        remaining = f.read()

    image_data, audio_data = _split_image_and_audio(remaining)

    total = len(audio_data)
    decrypted = bytearray(total)
    for i in range(total):
        decrypted[i] = audio_data[i] ^ key_stream[(i + 1) & 0xFF]
        if progress_callback and i % 4096 == 0:
            progress_callback(i / total)

    if progress_callback:
        progress_callback(1.0)

    fmt = meta_json.get("format", "mp3").lower()
    if fmt not in ("mp3", "flac"):
        fmt = "mp3"

    base_name = os.path.splitext(os.path.basename(input_path))[0]
    title = meta_json.get("musicName", base_name)
    artist = ",".join(
        a.get("name", "") for a in meta_json.get("artist", []) if a.get("name")
    ) if isinstance(meta_json.get("artist"), list) else ""
    album = meta_json.get("album", "")
    album_artist = ""
    if isinstance(meta_json.get("albumArtist"), list):
        album_artist = ",".join(a.get("name", "") for a in meta_json["albumArtist"] if a.get("name"))
    elif isinstance(meta_json.get("albumArtist"), str):
        album_artist = meta_json["albumArtist"]
    year = ""
    if meta_json.get("publishTime"):
        try:
            year = str(meta_json["publishTime"])[:4]
        except Exception:
            pass
    track_number = str(meta_json.get("musicId", ""))
    genre = ",".join(
        g.get("name", "") for g in meta_json.get("genre", []) if g.get("name")
    ) if isinstance(meta_json.get("genre"), list) else ""

    if output_dir is None:
        output_dir = os.path.dirname(input_path)
    os.makedirs(output_dir, exist_ok=True)

    safe_title = title.rsplit(".", 1)[0] if "." in title else title
    safe_title = safe_name_safe(safe_title)
    output_path = os.path.join(output_dir, f"{safe_title}.{fmt}")

    with open(output_path, "wb") as out:
        out.write(bytes(decrypted))

    image_path = None
    if image_data:
        ext = "png" if image_data[:4] == b"\x89PNG" else "jpg"
        image_path = os.path.join(output_dir, f"{safe_title}_cover.{ext}")
        with open(image_path, "wb") as out:
            out.write(image_data)

    metadata_written = False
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
            image_data=image_data if image_data else None,
        )
    except Exception as e:
        print(f"[ncm] 元数据写入失败: {e}")

    return {
        "output_path": output_path,
        "format": fmt,
        "title": title,
        "artist": artist,
        "album": album,
        "album_artist": album_artist,
        "year": year,
        "track_number": track_number,
        "genre": genre,
        "image_path": image_path,
        "metadata_written": metadata_written,
    }


def safe_name_safe(name: str) -> str:
    for ch in '\\/:*?"<>|':
        name = name.replace(ch, "_")
    return name


def is_ncm_file(path: str) -> bool:
    try:
        with open(path, "rb") as f:
            return f.read(8) == MAGIC
    except Exception:
        return False
