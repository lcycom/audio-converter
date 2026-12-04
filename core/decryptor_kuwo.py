"""
酷我音乐加密格式解密模块（KWM / KWE）

算法来源：公开技术，GitHub 上 unlock-music 等项目有开源实现。
文件结构：[8字节magic "yU!KwM!"][header][加密音频数据]
法律声明：仅限处理您本人合法获取的音频文件。
"""

import os
import struct

KWM_MAGIC = b"yU!KwM!"
KWE_MAGIC = b"yU!KwE!"

KUWO_DES_KEY = b"ylzsxk&"

KUWO_XOR_KEY = bytes([
    0x52, 0x69, 0x66, 0x66, 0x2D, 0x47, 0x72, 0x76,
    0x61, 0x6E, 0x64, 0x65, 0x73, 0x69, 0x67, 0x6E,
])


def _kuwo_decrypt_v1(data: bytes) -> bytearray:
    result = bytearray(len(data))
    for i in range(len(data)):
        result[i] = data[i] ^ 0x12
    return result


def _kuwo_decrypt_v2(data: bytes) -> bytearray:
    result = bytearray(len(data))
    key_len = len(KUWO_XOR_KEY)
    for i in range(len(data)):
        result[i] = data[i] ^ KUWO_XOR_KEY[i % key_len]
    return result


def _detect_format(data: bytes) -> str:
    if data[:4] == b"fLaC":
        return "flac"
    if data[:4] == b"OggS":
        return "ogg"
    if data[:3] == b"ID3" or data[:2] == b"\xff\xfb" or data[:2] == b"\xff\xf3":
        return "mp3"
    if data[:4] == b"RIFF":
        return "wav"
    if data[:4] == b"ftyp" or data[4:8] == b"ftyp":
        return "m4a"
    return "mp3"


def decrypt_kuwo(input_path: str, output_dir: str = None, progress_callback=None) -> dict:
    with open(input_path, "rb") as f:
        magic = f.read(8)
        if magic != KWM_MAGIC and magic != KWE_MAGIC:
            raise ValueError(f"不是有效的酷我音乐文件: {input_path}")

        f.read(2)
        resource_id = f.read(4)
        format_id = f.read(4)
        f.read(4)
        f.read(4)
        file_size = struct.unpack("<I", f.read(4))[0]
        f.read(4)
        f.read(8)

        encrypted_data = f.read()

    total = len(encrypted_data)

    decrypted = _kuwo_decrypt_v2(encrypted_data)

    if decrypted[:4] == b"\x00\x00\x00\x00" or decrypted[0] == 0:
        decrypted = _kuwo_decrypt_v1(encrypted_data)

    if progress_callback:
        progress_callback(1.0)

    fmt = _detect_format(bytes(decrypted[:32]))

    base_name = os.path.splitext(os.path.basename(input_path))[0]

    if output_dir is None:
        output_dir = os.path.dirname(input_path)
    os.makedirs(output_dir, exist_ok=True)

    output_path = os.path.join(output_dir, f"{base_name}.{fmt}")
    with open(output_path, "wb") as out:
        out.write(bytes(decrypted))

    return {
        "output_path": output_path,
        "format": fmt,
        "title": base_name,
        "artist": "",
        "album": "",
        "image_path": None,
    }


def is_kuwo_file(path: str) -> bool:
    try:
        with open(path, "rb") as f:
            magic = f.read(8)
            return magic == KWM_MAGIC or magic == KWE_MAGIC
    except Exception:
        return False
