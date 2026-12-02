#!/usr/bin/env python3
"""
音频转换器 & 加密解密工具 —— 主入口

用法:
  python main.py                    # 自动选择 GUI（优先 PySide6，回退 Tkinter）
  python main.py --gui pyside6      # 强制使用 PySide6
  python main.py --gui tkinter      # 强制使用 Tkinter
  python main.py --cli input.ncm    # 命令行模式（无 GUI）
"""

import os
import sys
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def run_pyside6():
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        print("PySide6 未安装，请运行: pip install PySide6")
        return False
    from gui.pyside6_main import run
    run()
    return True


def run_tkinter():
    try:
        import tkinter
    except ImportError:
        print("Tkinter 未安装（Python 标准库应自带）")
        return False
    from gui.tkinter_main import run
    run()
    return True


def run_cli(args):
    from core.converter import convert_audio, is_supported_audio
    from core.decryptor_manager import decrypt_file, is_encrypted_file

    for input_path in args.files:
        if not os.path.isfile(input_path):
            print(f"[跳过] 文件不存在: {input_path}")
            continue

        out_dir = args.output_dir or os.path.dirname(input_path)

        try:
            if is_encrypted_file(input_path):
                print(f"[解密] {input_path}")
                result = decrypt_file(input_path, out_dir)
                out_path = result["output_path"]
                print(f"  -> {out_path}")

                if args.format:
                    ext = os.path.splitext(out_path)[1].lstrip(".")
                    if ext.lower() != args.format.lower():
                        base = os.path.splitext(os.path.basename(out_path))[0]
                        new_path = os.path.join(out_dir, f"{base}.{args.format}")
                        convert_audio(out_path, new_path, args.format, args.bitrate)
                        print(f"  -> {new_path}")
            elif is_supported_audio(input_path):
                fmt = args.format or "mp3"
                base = os.path.splitext(os.path.basename(input_path))[0]
                out_path = os.path.join(out_dir, f"{base}.{fmt}")
                print(f"[转换] {input_path} -> {out_path}")
                convert_audio(input_path, out_path, fmt, args.bitrate)
                print(f"  -> {out_path}")
            else:
                print(f"[跳过] 不支持的格式: {input_path}")
        except Exception as e:
            print(f"[错误] {input_path}: {e}")


def main():
    parser = argparse.ArgumentParser(description="音频转换器 & 加密解密工具")
    parser.add_argument("--gui", choices=["pyside6", "tkinter", "auto"],
                        default="auto", help="选择 GUI 框架")
    parser.add_argument("--cli", action="store_true", help="命令行模式")
    parser.add_argument("files", nargs="*", help="输入文件（CLI 模式）")
    parser.add_argument("-f", "--format", help="输出格式 (mp3/flac/wav...)")
    parser.add_argument("-b", "--bitrate", default="320k", help="比特率")
    parser.add_argument("-o", "--output-dir", help="输出目录")
    args = parser.parse_args()

    if args.cli or args.files:
        if not args.files:
            parser.error("CLI 模式需要指定文件")
        run_cli(args)
        return

    if args.gui == "pyside6":
        if not run_pyside6():
            sys.exit(1)
    elif args.gui == "tkinter":
        if not run_tkinter():
            sys.exit(1)
    else:
        if not run_pyside6():
            print("回退到 Tkinter...")
            if not run_tkinter():
                print("无可用 GUI 框架，请安装 PySide6: pip install PySide6")
                sys.exit(1)


if __name__ == "__main__":
    main()
