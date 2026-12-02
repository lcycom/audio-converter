#!/usr/bin/env python3
"""
Linux 打包脚本 —— 生成单可执行文件
用法: python build_linux.py
输出: dist/AudioConverter
"""

import os
import sys
import subprocess

APP_NAME = "AudioConverter"
ENTRY = "main.py"


def build():
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--name", APP_NAME,
        "--noconfirm",
        "--clean",
    ]

    hidden_imports = [
        "PySide6.QtCore", "PySide6.QtGui", "PySide6.QtWidgets",
        "Crypto.Cipher.AES", "Crypto.Cipher._mode_ecb",
        "core.converter", "core.decryptor_ncm", "core.decryptor_kgm",
        "core.decryptor_qmc", "core.decryptor_manager",
        "gui.pyside6_main", "gui.tkinter_main",
    ]
    for imp in hidden_imports:
        cmd.extend(["--hidden-import", imp])

    bin_dir = os.path.join("bin")
    if os.path.isdir(bin_dir):
        cmd.extend(["--add-data", f"{bin_dir}:bin"])

    cmd.append(ENTRY)

    print("正在打包 Linux 可执行文件...")
    subprocess.run(cmd, check=True)

    exe_path = os.path.join("dist", APP_NAME)
    if os.path.isfile(exe_path):
        size_mb = os.path.getsize(exe_path) / 1024 / 1024
        print(f"\n✅ 打包成功!")
        print(f"   输出: {os.path.abspath(exe_path)}")
        print(f"   大小: {size_mb:.1f} MB")
        print(f"   提示: chmod +x dist/{APP_NAME}")
    else:
        print("\n❌ 打包失败")


if __name__ == "__main__":
    build()
