#!/usr/bin/env python3
"""
macOS 打包脚本 —— 生成 .app 应用包
用法: python build_macos.py
输出: dist/AudioConverter.app
"""

import os
import sys
import subprocess

APP_NAME = "AudioConverter"
ENTRY = "main.py"


def build():
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onedir",
        "--windowed",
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

    print("正在打包 macOS 应用...")
    subprocess.run(cmd, check=True)

    app_path = os.path.join("dist", f"{APP_NAME}.app")
    if os.path.isdir(app_path):
        print(f"\n✅ 打包成功!")
        print(f"   输出: {os.path.abspath(app_path)}")
        print(f"   提示: 可压缩为 zip 分发: ditto -c -k --keepParent dist/{APP_NAME}.app dist/{APP_NAME}-macOS.zip")
    else:
        print("\n❌ 打包失败")


if __name__ == "__main__":
    build()
