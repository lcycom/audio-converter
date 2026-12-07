"""
咪咕音乐加密格式解密模块

算法来源：公开技术，GitHub 上有开源实现。
法律声明：仅限处理您本人合法获取的音频文件。
"""

import os

MIGU_MAGIC = b"MIGU"


def _migu_decrypt(data: bytes) -> bytearray:
    result = bytearray(len(data))
    for i in range(len(data)):
        result[i] = data[i] ^ 0x6D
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
    return "mp3"


def decrypt_migu(input_path: str, output_dir: str = None, progress_callback=None) -> dict:
    with open(input_path, "rb") as f:
        header = f.read(8)
        f.seek(0)
        all_data = f.read()

    if header[:4] == MIGU_MAGIC:
        audio_data = all_data[8:]
    else:
        audio_data = all_data

    decrypted = _migu_decrypt(audio_data)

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


def is_migu_file(path: str) -> bool:
    try:
        ext = os.path.splitext(path)[1].lower()
        if ext in (".migu", ".miguflac", ".migump3"):
            return True
        with open(path, "rb") as f:
            return f.read(4) == MIGU_MAGIC
    except Exception:
        return False
