#!/usr/bin/env python3
"""
Windows 打包脚本 —— 生成单 exe 文件
使用 PyInstaller 将所有依赖打包进一个 .exe

用法: python build_windows.py
输出: dist/音频转换器.exe
"""

import os
import sys
import subprocess
import shutil

APP_NAME = "AudioConverter"
ENTRY = "main.py"
ICON = os.path.join("assets", "icon.ico")


def build():
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--windowed",
        "--name", APP_NAME,
        "--noconfirm",
        "--clean",
    ]

    if os.path.isfile(ICON):
        cmd.extend(["--icon", ICON])

    hidden_imports = [
        "PySide6.QtCore",
        "PySide6.QtGui",
        "PySide6.QtWidgets",
        "Crypto.Cipher.AES",
        "Crypto.Cipher._mode_ecb",
        "core.converter",
        "core.decryptor_ncm",
        "core.decryptor_kgm",
        "core.decryptor_qmc",
        "core.decryptor_manager",
        "gui.pyside6_main",
        "gui.tkinter_main",
    ]
    for imp in hidden_imports:
        cmd.extend(["--hidden-import", imp])

    data_files = []
    bin_dir = os.path.join("bin")
    if os.path.isdir(bin_dir):
        data_files.append(f"{bin_dir};bin")
    for df in data_files:
        cmd.extend(["--add-data", df])

    cmd.append(ENTRY)

    print("正在打包 Windows 单 exe...")
    print("命令:", " ".join(cmd))
    subprocess.run(cmd, check=True)

    exe_path = os.path.join("dist", f"{APP_NAME}.exe")
    if os.path.isfile(exe_path):
        size_mb = os.path.getsize(exe_path) / 1024 / 1024
        print(f"\n✅ 打包成功!")
        print(f"   输出: {os.path.abspath(exe_path)}")
        print(f"   大小: {size_mb:.1f} MB")
    else:
        print("\n❌ 打包失败，请检查错误信息")


if __name__ == "__main__":
    build()
