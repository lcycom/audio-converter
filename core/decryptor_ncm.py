"""
NCM 格式解密模块（网易云音乐加密格式）

算法对照权威开源实现 taurusxin/ncmdump (C++)。文件结构：
  8字节 magic "CTENFDAM"  ->  2字节 gap  ->  4字节 key_len  ->  key_data
  -> 4字节 meta_len  ->  meta_data  ->  4字节CRC32 + 1字节图片版本
  -> 4字节 cover_frame_len  ->  4字节 image_len  ->  image_data  ->  RC4加密音频

法律声明：仅限处理您自己合法获取的音频文件，请勿用于盗版或非法分发。
"""

import struct
import json
import os
import base64
from Crypto.Cipher import AES


# 权威密钥常量（hzHRAmso5kInbaxW）
CORE_KEY = bytes([
    0x68, 0x7A, 0x48, 0x52, 0x41, 0x6D, 0x73, 0x6F,
    0x35, 0x6B, 0x49, 0x6E, 0x62, 0x61, 0x78, 0x57
])

# 权威元数据密钥（#14ljk_!\]&0U<'(）
META_KEY = bytes([
    0x23, 0x31, 0x34, 0x6C, 0x6A, 0x6B, 0x5F, 0x21,
    0x5C, 0x5D, 0x26, 0x30, 0x55, 0x3C, 0x27, 0x28
])

MAGIC = b"CTENFDAM"


def _pkcs7_unpad(data: bytes) -> bytes:
    if not data:
        return data
    pad_len = data[-1]
    if pad_len > 16 or pad_len == 0:
        return data
    return data[:-pad_len]


def _build_key_box(key_data: bytes) -> bytearray:
    """标准 RC4 KSA，生成 256 字节 key box。"""
    key_len = len(key_data)
    box = bytearray(range(256))
    j = 0
    for i in range(256):
        swap = box[i]
        c = (swap + j + key_data[i % key_len]) & 0xFF
        box[i] = box[c]
        box[c] = swap
        j = c
    return box


def _detect_format(data: bytes) -> str:
    if len(data) >= 3 and data[0] == 0x66 and data[1] == 0x4C and data[2] == 0x61:
        return "flac"
    if len(data) >= 3 and data[0] == 0x4F and data[1] == 0x67 and data[2] == 0x67:
        return "ogg"
    if len(data) >= 3 and data[0] == 0x49 and data[1] == 0x44 and data[2] == 0x33:
        return "mp3"
    if len(data) >= 2 and data[0] == 0xFF and data[1] in (0xFB, 0xF3, 0xF2):
        return "mp3"
    if len(data) >= 4 and data[0] == 0x52 and data[1] == 0x49 and data[2] == 0x46:
        return "wav"
    if len(data) >= 8 and data[4:8] == b"ftyp":
        return "m4a"
    return "mp3"


def decrypt_ncm(input_path: str, output_dir: str = None, progress_callback=None) -> dict:
    """
    解密 NCM 文件，返回结果信息。
    """
    with open(input_path, "rb") as f:
        magic = f.read(8)
        if magic != MAGIC:
            raise ValueError(f"不是有效的 NCM 文件: {input_path}")

        f.read(2)  # gap

        # --- key ---
        key_len = struct.unpack("<I", f.read(4))[0]
        key_data = f.read(key_len)
        key_data = bytes([b ^ 0x64 for b in key_data])
        cipher = AES.new(CORE_KEY, AES.MODE_ECB)
        key_data = _pkcs7_unpad(cipher.decrypt(key_data))[17:]
        key_box = _build_key_box(key_data)

        # --- meta ---
        meta_len = struct.unpack("<I", f.read(4))[0]
        meta_json = {}
        if meta_len > 0:
            meta_data = f.read(meta_len)
            meta_data = bytes([b ^ 0x63 for b in meta_data])
            try:
                # 去掉 "163 key(Don't modify):" 前缀(22字节) -> base64 解码 -> AES 解密 -> 去 "music:"(6字节)
                b64_part = meta_data[22:]
                raw = base64.b64decode(b64_part)
                cipher = AES.new(META_KEY, AES.MODE_ECB)
                plain = _pkcs7_unpad(cipher.decrypt(raw))[6:]
                meta_json = json.loads(plain.decode("utf-8"))
            except Exception:
                meta_json = {}

        # --- CRC32(4) + 图片版本(1) ---
        f.read(5)

        # --- 封面帧 ---
        cover_frame_len = struct.unpack("<I", f.read(4))[0]
        image_len = struct.unpack("<I", f.read(4))[0]
        image_data = f.read(image_len) if image_len > 0 else b""
        skip = cover_frame_len - image_len
        if skip > 0:
            f.read(skip)

        # --- 音频（剩余全部），逐字节流解密 ---
        audio_data = f.read()

    total = len(audio_data)
    decrypted = bytearray(total)
    for i in range(total):
        j = (i + 1) & 0xFF
        decrypted[i] = audio_data[i] ^ key_box[(key_box[j] + key_box[(key_box[j] + j) & 0xFF]) & 0xFF]
        if progress_callback and (i & 0x3FFF) == 0:
            progress_callback(i / total if total else 1.0)

    if progress_callback:
        progress_callback(1.0)

    fmt = _detect_format(bytes(decrypted[:16]))
    meta_fmt = str(meta_json.get("format", "")).lower()
    if fmt == "m4a" and meta_fmt in ("mp3", "flac"):
        # 网易云元数据可能标注 flac，但实际是 AAC（伪无损），以实际内容为准
        pass

    base_name = os.path.splitext(os.path.basename(input_path))[0]
    title = meta_json.get("musicName", base_name)
    artist = ",".join(
        a.get("name", "") for a in meta_json.get("artist", []) if isinstance(a, dict) and a.get("name")
    ) if isinstance(meta_json.get("artist"), list) else ""
    album = meta_json.get("album", "")
    album_artist = ""
    if isinstance(meta_json.get("albumArtist"), list):
        album_artist = ",".join(a.get("name", "") for a in meta_json["albumArtist"] if isinstance(a, dict) and a.get("name"))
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
        g.get("name", "") for g in meta_json.get("genre", []) if isinstance(g, dict) and g.get("name")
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
