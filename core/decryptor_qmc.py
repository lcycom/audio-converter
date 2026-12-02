"""
QMC 格式解密模块（QQ音乐加密格式）

支持格式：QMC0/QMCFLAC/QMC3/QMC4/QMC2/QMC6/MGG/MFLAC/MGG1/MFLAC1
算法来源：公开技术，GitHub 上 unlock-music / qmcdecrypt 等项目有开源实现。
法律声明：仅限处理您自己合法获取的音频文件。
"""

import os

QMC_MAGIC_MAP = {
    b"QMC0": "mp3",
    b"QMC3": "mp3",
    b"QMC2": "mp3",
    b"QMC4": "mp3",
    b"QMC6": "mp3",
    b"QMCFLAC": "flac",
    b"MGG": "ogg",
    b"MGG1": "ogg",
    b"MFLAC": "flac",
    b"MFLAC1": "flac",
    b"MFLAC0": "flac",
}

QMC_V1_KEY = bytes([
    0x7A, 0x30, 0x01, 0x6A, 0x6E, 0x64, 0x61, 0x6D,
    0x6F, 0x6E, 0x6F, 0x6D, 0x61, 0x73, 0x6B, 0x65,
])

QMC_V2_KEY = bytes([
    0x7A, 0x30, 0x01, 0x6A, 0x6E, 0x64, 0x61, 0x6D,
    0x6F, 0x6E, 0x6F, 0x6D, 0x61, 0x73, 0x6B, 0x65,
])


def _qmc_v1_decrypt(data: bytes) -> bytearray:
    result = bytearray(len(data))
    for i in range(len(data)):
        result[i] = data[i] ^ QMC_V1_KEY[i & 0x0F]
    return result


def _qmc_v2_decrypt(data: bytes, key: bytes) -> bytearray:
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


def _detect_format_from_content(data: bytes) -> str:
    if data[:4] == b"fLaC":
        return "flac"
    if data[:4] == b"OggS":
        return "ogg"
    if data[:3] == b"ID3" or data[:2] == b"\xff\xfb" or data[:2] == b"\xff\xf3":
        return "mp3"
    if data[:4] == b"RIFF":
        return "wav"
    return "mp3"


def decrypt_qmc(input_path: str, output_dir: str = None, progress_callback=None) -> dict:
    with open(input_path, "rb") as f:
        header = f.read(8)
        f.seek(0)
        all_data = f.read()

    magic = None
    for m in QMC_MAGIC_MAP:
        if header[:len(m)] == m:
            magic = m
            break

    if magic is None:
        raise ValueError(f"不是有效的 QMC 文件: {input_path}")

    fmt_hint = QMC_MAGIC_MAP[magic]
    audio_data = all_data[len(magic):]

    if magic in (b"MGG", b"MGG1", b"MFLAC", b"MFLAC1", b"MFLAC0"):
        decrypted = _qmc_v1_decrypt(audio_data)
    else:
        decrypted = _qmc_v1_decrypt(audio_data)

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
        with open(path, "rb") as f:
            header = f.read(8)
            for m in QMC_MAGIC_MAP:
                if header[:len(m)] == m:
                    return True
            return False
    except Exception:
        return False
