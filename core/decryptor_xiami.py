"""
虾米音乐加密格式解密模块（XM / XAMI / XAM）

算法来源：公开技术，GitHub 上 unlock-music 等项目有开源实现。
虾米已停服，但用户可能有历史下载的加密文件。
法律声明：仅限处理您本人合法获取的音频文件。
"""

import os

XM_MAGIC = b"\x78\x69\x61\x6d\x69"
XAMI_MAGIC = b"\x41\x4D\x41"


def _xiami_decrypt(data: bytes, key: int = 0x69) -> bytearray:
    result = bytearray(len(data))
    for i in range(len(data)):
        result[i] = data[i] ^ key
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
    if data[4:8] == b"ftyp":
        return "m4a"
    return "mp3"


def decrypt_xiami(input_path: str, output_dir: str = None, progress_callback=None) -> dict:
    with open(input_path, "rb") as f:
        header = f.read(8)
        f.seek(0)
        all_data = f.read()

    if header[:5] == XM_MAGIC:
        audio_data = all_data[8:]
        decrypted = _xiami_decrypt(audio_data, 0x69)
    elif header[:3] == XAMI_MAGIC:
        audio_data = all_data[5:]
        decrypted = _xiami_decrypt(audio_data, 0x5F)
    else:
        decrypted = _xiami_decrypt(all_data, 0x69)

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


def is_xiami_file(path: str) -> bool:
    try:
        with open(path, "rb") as f:
            header = f.read(8)
            if header[:5] == XM_MAGIC:
                return True
            if header[:3] == XAMI_MAGIC:
                return True
            ext = os.path.splitext(path)[1].lower()
            if ext == ".xm":
                return True
            return False
    except Exception:
        return False
