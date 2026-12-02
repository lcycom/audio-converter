"""
解密管理器：自动识别加密格式并调用对应解密器。
支持插件式扩展 —— 新增解密器只需注册到 _DECRYPTORS。
"""

import os
from typing import Callable, Optional

from .decryptor_ncm import decrypt_ncm, is_ncm_file
from .decryptor_kgm import decrypt_kgm, is_kgm_file
from .decryptor_qmc import decrypt_qmc, is_qmc_file


_DECRYPTORS = [
    {"name": "NCM", "ext": ".ncm", "check": is_ncm_file, "decrypt": decrypt_ncm, "desc": "网易云音乐"},
    {"name": "KGM", "ext": ".kgm", "check": is_kgm_file, "decrypt": decrypt_kgm, "desc": "酷狗音乐"},
    {"name": "KGMA", "ext": ".kgma", "check": is_kgm_file, "decrypt": decrypt_kgm, "desc": "酷狗音乐"},
    {"name": "VPR", "ext": ".vpr", "check": is_kgm_file, "decrypt": decrypt_kgm, "desc": "酷狗音乐"},
    {"name": "QMC", "ext": ".qmc*", "check": is_qmc_file, "decrypt": decrypt_qmc, "desc": "QQ音乐"},
    {"name": "MGG", "ext": ".mgg", "check": is_qmc_file, "decrypt": decrypt_qmc, "desc": "QQ音乐"},
    {"name": "MFLAC", "ext": ".mflac", "check": is_qmc_file, "decrypt": decrypt_qmc, "desc": "QQ音乐"},
]


def register_decryptor(name: str, ext: str, check: Callable, decrypt: Callable, desc: str = ""):
    """注册自定义解密器（插件式扩展）"""
    _DECRYPTORS.append({
        "name": name, "ext": ext, "check": check, "decrypt": decrypt, "desc": desc
    })


def get_supported_formats() -> list:
    """返回支持的加密格式列表"""
    return [{"name": d["name"], "ext": d["ext"], "desc": d["desc"]} for d in _DECRYPTORS]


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
) -> dict:
    """
    自动识别并解密加密音频文件。
    
    Args:
        input_path: 输入文件路径
        output_dir: 输出目录（None 则同目录）
        progress_callback: 进度回调 0.0~1.0
        enabled_decryptors: 启用的解密器名称列表（None 表示全部启用）
    
    Returns:
        解密结果 dict
    """
    decryptor = detect_format(input_path)
    if decryptor is None:
        raise ValueError(f"不支持的加密格式: {input_path}")

    if enabled_decryptors is not None and decryptor["name"] not in enabled_decryptors:
        raise ValueError(f"解密器 {decryptor['name']} 未启用")

    return decryptor["decrypt"](input_path, output_dir, progress_callback)
