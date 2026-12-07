"""
QMC 格式解密模块（QQ音乐加密格式）

支持格式：
  旧版: QMC0/QMC3/QMC4/QMC6/QMC2 (MP3), QMCFLAC (FLAC)
  新版: MGG/MGG1 (OGG), MFLAC/MFLAC0/MFLAC1 (FLAC)
  尾部密钥版: 文件末尾含 "QTag" 标记 + base64 密钥，使用 RC4 解密

算法来源：公开技术，GitHub 上 unlock-music / qmcdecrypt 等项目有开源实现。
法律声明：仅限处理您本人合法获取的音频文件。
"""

import os
import base64

QMC_MAGIC_MAP = {
    b"QMC0": "mp3",
    b"QMC3": "mp3",
    b"QMC2": "mp3",
    b"QMC4": "mp3",
    b"QMC6": "mp3",
    b"QMC8": "mp3",
    b"QMCFLAC": "flac",
    b"QMCOGG": "ogg",
    b"MGG": "ogg",
    b"MGG1": "ogg",
    b"MGG0": "ogg",
    b"MFLAC": "flac",
    b"MFLAC0": "flac",
    b"MFLAC1": "flac",
    b"MFLAC2": "flac",
}

QMC_STATIC_KEY = bytes([
    0x7A, 0x30, 0x01, 0x6A, 0x6E, 0x64, 0x61, 0x6D,
    0x6F, 0x6E, 0x6F, 0x6D, 0x61, 0x73, 0x6B, 0x65,
])

QTAG_MARKERS = [b"QTag", b"QQMusic", b"Music"]


def _qmc_static_decrypt(data: bytes) -> bytearray:
    result = bytearray(len(data))
    for i in range(len(data)):
        result[i] = data[i] ^ QMC_STATIC_KEY[i & 0x0F]
    return result


def _qmc_rc4_decrypt(data: bytes, key: bytes) -> bytearray:
    key_len = len(key)
    if key_len == 0:
        return bytearray(data)

    S = list(range(256))
    j = 0
    for i in range(256):
        j = (S[i] + j + key[i % key_len]) & 0xFF
        S[i], S[j] = S[j], S[i]

    result = bytearray(len(data))
    i = 0
    j = 0
    for idx in range(len(data)):
        i = (i + 1) & 0xFF
        j = (j + S[i]) & 0xFF
        S[i], S[j] = S[j], S[i]
        k = S[(S[i] + S[j]) & 0xFF]
        result[idx] = data[idx] ^ k
    return result


def _try_extract_tail_key(data: bytes):
    """
    尝试从文件尾部提取新版 QMC 的密钥。
    返回 (audio_data, key) 或 (data, None)。
    """
    tail_size = min(len(data), 1024)
    tail = data[-tail_size:]

    for marker in QTAG_MARKERS:
        pos = tail.rfind(marker)
        if pos < 0:
            continue
        tag_data = tail[pos:]
        try:
            parts = tag_data.split(b",")
            if len(parts) >= 2:
                key_b64 = parts[1]
                key = base64.b64decode(key_b64)
                audio_end = len(data) - tail_size + pos
                return data[:audio_end], key
        except Exception:
            continue

    if len(data) > 4:
        try:
            last_4 = struct_unpack_le(data[-4:])
            if 0 < last_4 < 1024 and last_4 < len(data):
                key_section = data[-last_4:]
                if b"QTag" in key_section or b"key" in key_section.lower():
                    audio_end = len(data) - last_4 - 4
                    return data[:audio_end], None
        except Exception:
            pass

    return data, None


def struct_unpack_le(data: bytes) -> int:
    import struct
    if len(data) >= 4:
        return struct.unpack("<I", data[:4])[0]
    return 0


def _detect_format_from_content(data: bytes) -> str:
    if data[:4] == b"fLaC":
        return "flac"
    if data[:4] == b"OggS":
        return "ogg"
    if data[:3] == b"ID3" or data[:2] == b"\xff\xfb" or data[:2] == b"\xff\xf3":
        return "mp3"
    if data[:4] == b"RIFF":
        return "wav"
    if data[4:8] == b"ftyp":
        return "m4a"
    return "mp3"


def decrypt_qmc(input_path: str, output_dir: str = None, progress_callback=None) -> dict:
    with open(input_path, "rb") as f:
        header = f.read(10)
        f.seek(0)
        all_data = f.read()

    magic = None
    for m in QMC_MAGIC_MAP:
        if header[:len(m)] == m:
            magic = m
            break

    if magic is None:
        ext = os.path.splitext(input_path)[1].lower()
        ext_map = {
            ".qmc0": b"QMC0", ".qmc3": b"QMC3", ".qmc4": b"QMC4",
            ".qmc6": b"QMC6", ".qmcflac": b"QMCFLAC", ".qmcogg": b"QMCOGG",
            ".mgg": b"MGG", ".mgg1": b"MGG1", ".mgg0": b"MGG0",
            ".mflac": b"MFLAC", ".mflac0": b"MFLAC0", ".mflac1": b"MFLAC1",
        }
        magic = ext_map.get(ext)
        if magic is None:
            raise ValueError(f"不是有效的 QMC 文件: {input_path}")
        audio_data = all_data
    else:
        audio_data = all_data[len(magic):]

    fmt_hint = QMC_MAGIC_MAP[magic]

    audio_data, tail_key = _try_extract_tail_key(audio_data)

    if tail_key and len(tail_key) > 0:
        decrypted = _qmc_rc4_decrypt(audio_data, tail_key)
    else:
        decrypted = _qmc_static_decrypt(audio_data)

    if progress_callback:
        progress_callback(1.0)

    fmt = fmt_hint
    if fmt == "mp3":
        fmt = _detect_format_from_content(bytes(decrypted[:16]))

    base_name = os.path.splitext(os.path.basename(input_path))[0]
    for m in QMC_MAGIC_MAP:
        if base_name.endswith(m.decode()):
            base_name = base_name[:-len(m)]
            break
    base_name = base_name or os.path.splitext(os.path.basename(input_path))[0]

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


def is_qmc_file(path: str) -> bool:
    try:
        ext = os.path.splitext(path)[1].lower()
        qmc_exts = {
            ".qmc0", ".qmc3", ".qmc4", ".qmc6", ".qmc8",
            ".qmcflac", ".qmcogg", ".qmc2",
            ".mgg", ".mgg1", ".mgg0",
            ".mflac", ".mflac0", ".mflac1", ".mflac2",
        }
        if ext in qmc_exts:
            return True
        with open(path, "rb") as f:
            header = f.read(10)
            for m in QMC_MAGIC_MAP:
                if header[:len(m)] == m:
                    return True
            return False
    except Exception:
        return False
