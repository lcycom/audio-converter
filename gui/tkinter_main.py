"""
Tkinter GUI 主窗口 —— 轻量替代方案。
无需额外安装大型依赖，打包体积小（约 15-25MB）。
"""

import os
import sys
import threading
from typing import Optional

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.converter import (
    convert_audio, find_ffmpeg, SUPPORTED_OUTPUT_FORMATS,
    BITRATE_PRESETS, is_supported_audio,
)
from core.decryptor_manager import (
    decrypt_file, is_encrypted_file, detect_format, get_supported_formats,
)
from utils.config import load_config, save_config
from utils.ffmpeg_finder import get_ffmpeg_version


LEGAL_NOTICE = (
    "⚠️ 法律声明：解密功能仅限处理您本人合法获取的音频文件，"
    "用于个人备份/格式转换。请勿用于破解他人版权或非法分发。"
)


class TkMainWindow:
    def __init__(self):
        self.config = load_config()
        self.root = tk.Tk()
        self.root.title("音频转换器 & 加密解密工具 (Tkinter版)")
        self.root.geometry("850x600")
        self.root.minsize(700, 500)
        self._processing = False
        self._stop_flag = False
        self._init_ui()

    def _init_ui(self):
        notice = tk.Label(
            self.root, text=LEGAL_NOTICE,
            bg="#FFF3CD", fg="#856404", wraplength=800,
            padx=10, pady=6, font=("", 9)
        )
        notice.pack(fill=tk.X)

        toolbar = tk.Frame(self.root)
        toolbar.pack(fill=tk.X, padx=5, pady=3)
        tk.Button(toolbar, text="➕ 添加文件", command=self._add_files).pack(side=tk.LEFT, padx=2)
        tk.Button(toolbar, text="📁 添加文件夹", command=self._add_dir).pack(side=tk.LEFT, padx=2)
        tk.Button(toolbar, text="➖ 移除选中", command=self._remove_selected).pack(side=tk.LEFT, padx=2)
        tk.Button(toolbar, text="🗑 清空", command=self._clear).pack(side=tk.LEFT, padx=2)

        list_frame = tk.Frame(self.root)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=3)

        columns = ("name", "type", "status", "progress")
        self.tree = ttk.Treeview(list_frame, columns=columns, show="headings")
        self.tree.heading("name", text="文件名")
        self.tree.heading("type", text="类型")
        self.tree.heading("status", text="状态")
        self.tree.heading("progress", text="进度")
        self.tree.column("name", width=250)
        self.tree.column("type", width=120)
        self.tree.column("status", width=80)
        self.tree.column("progress", width=80)

        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        settings_frame = tk.LabelFrame(self.root, text="设置")
        settings_frame.pack(fill=tk.X, padx=5, pady=3)

        tk.Label(settings_frame, text="输出格式:").grid(row=0, column=0, padx=5, pady=3, sticky=tk.W)
        self.fmt_var = tk.StringVar(value="mp3")
        self.fmt_combo = ttk.Combobox(
            settings_frame, textvariable=self.fmt_var, state="readonly", width=15
        )
        self.fmt_combo["values"] = [f[0] for f in SUPPORTED_OUTPUT_FORMATS]
        self.fmt_combo.current(0)
        self.fmt_combo.grid(row=0, column=1, padx=5, pady=3)

        tk.Label(settings_frame, text="音质:").grid(row=0, column=2, padx=5, pady=3, sticky=tk.W)
        self.br_var = tk.StringVar(value="320k")
        self.br_combo = ttk.Combobox(
            settings_frame, textvariable=self.br_var, state="readonly", width=15
        )
        self.br_combo["values"] = [b[0] for b in BITRATE_PRESETS]
        self.br_combo.current(3)
        self.br_combo.grid(row=0, column=3, padx=5, pady=3)

        output_frame = tk.LabelFrame(self.root, text="输出位置")
        output_frame.pack(fill=tk.X, padx=5, pady=3)
        self.samedir_var = tk.BooleanVar(value=True)
        tk.Radiobutton(output_frame, text="同源目录", variable=self.samedir_var,
                       value=True, command=self._on_dir_mode).pack(side=tk.LEFT, padx=5)
        tk.Radiobutton(output_frame, text="指定目录:", variable=self.samedir_var,
                       value=False, command=self._on_dir_mode).pack(side=tk.LEFT)
        self.dir_entry = tk.Entry(output_frame, width=40, state=tk.DISABLED)
        self.dir_entry.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        self.dir_btn = tk.Button(output_frame, text="浏览...", state=tk.DISABLED,
                                  command=self._browse_dir)
        self.dir_btn.pack(side=tk.LEFT, padx=2)

        decrypt_frame = tk.LabelFrame(self.root, text="解密设置")
        decrypt_frame.pack(fill=tk.X, padx=5, pady=3)
        self.decrypt_vars = {}
        col = 0
        for fmt_info in get_supported_formats():
            var = tk.BooleanVar(value=True)
            self.decrypt_vars[fmt_info["name"]] = var
            tk.Checkbutton(
                decrypt_frame, text=f"{fmt_info['name']}({fmt_info['desc']})",
                variable=var
            ).grid(row=0, column=col, padx=5, pady=2, sticky=tk.W)
            col += 1
        self.also_convert_var = tk.BooleanVar(value=True)
        tk.Checkbutton(decrypt_frame, text="解密后同时转换格式",
                       variable=self.also_convert_var).grid(row=0, column=col, padx=10)

        meta_frame = tk.LabelFrame(self.root, text="元数据选项")
        meta_frame.pack(fill=tk.X, padx=5, pady=3)
        self.online_fetch_var = tk.BooleanVar(value=False)
        self.fetch_image_var = tk.BooleanVar(value=True)
        self.fetch_lyrics_var = tk.BooleanVar(value=True)
        tk.Checkbutton(meta_frame, text="🌐 元数据不足时联网查找补全",
                       variable=self.online_fetch_var).pack(side=tk.LEFT, padx=5)
        tk.Checkbutton(meta_frame, text="📷 嵌入封面图片",
                       variable=self.fetch_image_var).pack(side=tk.LEFT, padx=5)
        tk.Checkbutton(meta_frame, text="📝 嵌入歌词",
                       variable=self.fetch_lyrics_var).pack(side=tk.LEFT, padx=5)

        action_frame = tk.Frame(self.root)
        action_frame.pack(fill=tk.X, padx=5, pady=5)
        self.start_btn = tk.Button(
            action_frame, text="▶ 开始处理", command=self._start,
            bg="#28A745", fg="white", font=("", 12), padx=20
        )
        self.start_btn.pack(side=tk.LEFT, padx=20)
        self.stop_btn = tk.Button(
            action_frame, text="⏹ 停止", command=self._stop,
            bg="#DC3545", fg="white", font=("", 12), padx=20, state=tk.DISABLED
        )
        self.stop_btn.pack(side=tk.LEFT)

        self.log_text = tk.Text(self.root, height=6, bg="#1e1e1e", fg="#d4d4d4",
                                 font=("Courier", 9))
        self.log_text.pack(fill=tk.X, padx=5, pady=3)

        ff_ver = get_ffmpeg_version()
        self.status_var = tk.StringVar(
            value=f"就绪 | {ff_ver}" if ff_ver else "就绪 | ⚠ 未检测到 FFmpeg"
        )
        tk.Label(self.root, textvariable=self.status_var, bd=1, relief=tk.SUNKEN,
                 anchor=tk.W).pack(fill=tk.X, side=tk.BOTTOM)

    def _on_dir_mode(self):
        if self.samedir_var.get():
            self.dir_entry.config(state=tk.DISABLED)
            self.dir_btn.config(state=tk.DISABLED)
        else:
            self.dir_entry.config(state=tk.NORMAL)
            self.dir_btn.config(state=tk.NORMAL)

    def _browse_dir(self):
        d = filedialog.askdirectory(title="选择输出目录")
        if d:
            self.dir_entry.delete(0, tk.END)
            self.dir_entry.insert(0, d)

    def _add_files(self):
        files = filedialog.askopenfilenames(
            title="选择音频文件",
            filetypes=[("音频文件", "*.mp3 *.flac *.wav *.ogg *.aac *.m4a *.wma *.aiff "
                                 "*.ncm *.kgm *.kgma *.vpr "
                                 "*.qmc0 *.qmc3 *.qmc4 *.qmc6 *.qmcflac *.qmcogg "
                                 "*.mgg *.mgg1 *.mflac *.mflac0 *.mflac1 "
                                 "*.kwm *.kwe *.xm *.xami *.migu *.miguflac *.migump3"),
                       ("所有文件", "*.*")]
        )
        for f in files:
            self._add_file(f)

    def _add_dir(self):
        d = filedialog.askdirectory(title="选择文件夹")
        if d:
            for root, dirs, fnames in os.walk(d):
                for fn in fnames:
                    self._add_file(os.path.join(root, fn))

    def _add_file(self, path):
        if not os.path.isfile(path):
            return
        if not (is_supported_audio(path) or is_encrypted_file(path)):
            return
        name = os.path.basename(path)
        if is_encrypted_file(path):
            dec = detect_format(path)
            ftype = f"🔒 {dec['name']}"
        else:
            ftype = f"🎵 {os.path.splitext(path)[1].upper()}"
        self.tree.insert("", tk.END, values=(name, ftype, "等待中", "0%"))

    def _remove_selected(self):
        for item in self.tree.selection():
            self.tree.delete(item)

    def _clear(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

    def _log(self, msg):
        self.log_text.insert(tk.END, msg + "\n")
        self.log_text.see(tk.END)

    def _start(self):
        items = self.tree.get_children()
        if not items:
            messagebox.showwarning("提示", "请先添加文件")
            return

        fmt_map = {f[0]: f[1] for f in SUPPORTED_OUTPUT_FORMATS}
        output_format = fmt_map.get(self.fmt_var.get(), "mp3")
        br_map = {b[0]: b[1] for b in BITRATE_PRESETS}
        bitrate = br_map.get(self.br_var.get(), "320k")

        enabled = [n for n, v in self.decrypt_vars.items() if v.get()]
        also_convert = self.also_convert_var.get()
        online_fetch = self.online_fetch_var.get()
        fetch_image = self.fetch_image_var.get()
        fetch_lyrics = self.fetch_lyrics_var.get()

        self._processing = True
        self._stop_flag = False
        self.start_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        self._log("========== 开始处理 ==========")

        threading.Thread(
            target=self._process_thread,
            args=(items, output_format, bitrate, enabled, also_convert,
                  online_fetch, fetch_image, fetch_lyrics),
            daemon=True
        ).start()

    def _stop(self):
        self._stop_flag = True
        self._log("正在停止...")

    def _process_thread(self, items, output_format, bitrate, enabled, also_convert,
                        online_fetch=False, fetch_image=True, fetch_lyrics=True):
        for idx, item in enumerate(items):
            if self._stop_flag:
                break
            values = self.tree.item(item, "values")
            name = values[0]
            path = values[3] if len(values) > 3 else name

            self.root.after(0, lambda i=item: self.tree.set(i, "status", "处理中..."))

            try:
                if not os.path.isabs(path):
                    candidates = [name, os.path.join(os.path.expanduser("~"), name)]
                    for c in candidates:
                        if os.path.isfile(c):
                            path = c
                            break

                out_dir = os.path.dirname(path)
                if not self.samedir_var.get() and self.dir_entry.get():
                    out_dir = self.dir_entry.get()

                if is_encrypted_file(path):
                    self.root.after(0, lambda n=name: self._log(f"[解密] {n}"))
                    result = decrypt_file(
                        path, out_dir,
                        enabled_decryptors=enabled,
                        online_fetch=online_fetch,
                        fetch_image=fetch_image,
                        fetch_lyrics=fetch_lyrics,
                    )
                    out_path = result["output_path"]

                    if also_convert:
                        ext = os.path.splitext(out_path)[1].lstrip(".")
                        if ext.lower() != output_format.lower():
                            base = os.path.splitext(os.path.basename(out_path))[0]
                            new_path = os.path.join(out_dir, f"{base}.{output_format}")
                            self.root.after(0, lambda n=base: self._log(f"[转换] {n} -> {output_format}"))
                            convert_audio(out_path, new_path, output_format, bitrate)
                            out_path = new_path
                else:
                    self.root.after(0, lambda n=name: self._log(f"[转换] {n} -> {output_format}"))
                    base = os.path.splitext(os.path.basename(path))[0]
                    out_path = os.path.join(out_dir, f"{base}.{output_format}")
                    convert_audio(path, out_path, output_format, bitrate)

                self.root.after(0, lambda i=item, p=out_path: (
                    self.tree.set(i, "status", "✅完成"),
                    self.tree.set(i, "progress", "100%"),
                    self.tree.set(i, "name", os.path.basename(p))
                ))
            except Exception as e:
                err = str(e)
                self.root.after(0, lambda i=item, e=err: (
                    self.tree.set(i, "status", "❌失败"),
                    self._log(f"[错误] {e}")
                ))

        self._processing = False
        self.root.after(0, lambda: (
            self.start_btn.config(state=tk.NORMAL),
            self.stop_btn.config(state=tk.DISABLED),
            self._log("========== 处理完成 =========="),
            messagebox.showinfo("完成", "处理完成！")
        ))

    def run(self):
        self.root.mainloop()


def run():
    app = TkMainWindow()
    app.run()


if __name__ == "__main__":
    run()
