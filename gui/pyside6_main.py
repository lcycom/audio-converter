"""
PySide6 GUI 主窗口 —— 推荐方案，界面美观、功能完整。
支持：文件拖拽、批量处理、格式转换、加密解密、进度显示。
"""

import os
import sys
import threading
from typing import Optional

from PySide6.QtCore import Qt, QThread, Signal, QObject, QMimeData
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QFont, QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFileDialog, QComboBox, QCheckBox, QProgressBar,
    QTableWidget, QTableWidgetItem, QHeaderView, QGroupBox, QRadioButton,
    QButtonGroup, QMessageBox, QStatusBar, QSplitter, QFrame, QSlider,
    QTabWidget, QTextEdit, QStyledItemDelegate, QStyle, QScrollArea,
)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.converter import (
    convert_audio, find_ffmpeg, SUPPORTED_OUTPUT_FORMATS,
    BITRATE_PRESETS, SAMPLE_RATE_PRESETS, is_supported_audio,
)
from core.decryptor_manager import (
    decrypt_file, is_encrypted_file, detect_format, get_supported_formats,
)
from utils.config import load_config, save_config
from utils.ffmpeg_finder import get_ffmpeg_version


LEGAL_NOTICE = (
    "⚠️ 法律声明：本工具的解密功能仅限处理您本人合法获取的音频文件，"
    "用于个人备份/格式转换。请勿用于破解他人版权内容或非法分发。"
    "使用者需自行承担相关法律责任。"
)


class WorkerSignals(QObject):
    progress = Signal(int, float)
    finished = Signal(int, bool, str)
    log = Signal(str)


class ConvertWorker(QThread):
    def __init__(self, tasks, worker_count=1):
        super().__init__()
        self.tasks = tasks
        self.worker_count = max(1, worker_count)
        self.signals = WorkerSignals()
        self._stop = False

    def run(self):
        if self.worker_count <= 1:
            for idx, task in enumerate(self.tasks):
                if self._stop:
                    break
                try:
                    result = self._process(idx, task)
                    out = result.get("output_path", "")
                    self.signals.finished.emit(idx, True, out)
                except Exception as e:
                    self.signals.finished.emit(idx, False, str(e))
        else:
            from concurrent.futures import ThreadPoolExecutor, as_completed
            with ThreadPoolExecutor(max_workers=self.worker_count) as executor:
                futures = {}
                for idx, task in enumerate(self.tasks):
                    if self._stop:
                        break
                    fut = executor.submit(self._process_safe, idx, task)
                    futures[fut] = idx
                for future in as_completed(futures):
                    idx = futures[future]
                    try:
                        result = future.result()
                        out = result.get("output_path", "")
                        self.signals.finished.emit(idx, True, out)
                    except Exception as e:
                        self.signals.finished.emit(idx, False, str(e))

    def _process_safe(self, idx, task):
        try:
            return self._process(idx, task)
        except Exception as e:
            return {"output_path": "", "error": str(e)}

    def _process(self, idx, task):
        input_path = task["input_path"]
        output_dir = task["output_dir"]
        output_format = task["output_format"]
        bitrate = task["bitrate"]
        sample_rate = task["sample_rate"]

        if is_encrypted_file(input_path):
            self.signals.log.emit(f"[解密] {os.path.basename(input_path)}")
            result = decrypt_file(
                input_path, output_dir,
                progress_callback=lambda p: self.signals.progress.emit(idx, p),
                enabled_decryptors=task.get("enabled_decryptors"),
                online_fetch=task.get("online_fetch", False),
                fetch_image=task.get("fetch_image", True),
                fetch_lyrics=task.get("fetch_lyrics", True),
            )
            decrypted_path = result["output_path"]

            if task.get("also_convert") and output_format:
                ext = os.path.splitext(decrypted_path)[1].lstrip(".")
                if ext.lower() != output_format.lower():
                    self.signals.log.emit(
                        f"[转换] {os.path.basename(decrypted_path)} -> {output_format}"
                    )
                    out_name = os.path.splitext(os.path.basename(decrypted_path))[0]
                    out_path = os.path.join(output_dir, f"{out_name}.{output_format}")
                    convert_audio(
                        decrypted_path, out_path, output_format,
                        bitrate, sample_rate,
                        progress_callback=lambda p: self.signals.progress.emit(idx, p),
                    )
                    result["output_path"] = out_path
            return result
        else:
            self.signals.log.emit(f"[转换] {os.path.basename(input_path)} -> {output_format}")
            base = os.path.splitext(os.path.basename(input_path))[0]
            out_path = os.path.join(output_dir, f"{base}.{output_format}")
            convert_audio(
                input_path, out_path, output_format,
                bitrate, sample_rate,
                progress_callback=lambda p: self.signals.progress.emit(idx, p),
            )
            return {"output_path": out_path}

    def stop(self):
        self._stop = True


class DropTableWidget(QTableWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self._drop_callback = None

    def set_drop_callback(self, callback):
        self._drop_callback = callback

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        if not event.mimeData().hasUrls():
            return
        files = []
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if os.path.isfile(path):
                files.append(path)
            elif os.path.isdir(path):
                for root, dirs, fnames in os.walk(path):
                    for fn in fnames:
                        files.append(os.path.join(root, fn))
        if self._drop_callback and files:
            self._drop_callback(files)
        event.acceptProposedAction()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.config = load_config()
        self.tasks = []
        self.worker = None
        self._init_ui()
        self._load_settings()

    def _init_ui(self):
        self.setWindowTitle("音频转换器 & 加密解密工具")
        self.setMinimumSize(900, 650)
        self.resize(1000, 700)

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setSpacing(8)

        notice_label = QLabel(LEGAL_NOTICE)
        notice_label.setWordWrap(True)
        notice_label.setStyleSheet(
            "QLabel { background: #FFF3CD; color: #856404; "
            "padding: 8px; border-radius: 4px; font-size: 12px; }"
        )
        main_layout.addWidget(notice_label)

        toolbar = QHBoxLayout()
        self.btn_add_files = QPushButton("➕ 添加文件")
        self.btn_add_dir = QPushButton("📁 添加文件夹")
        self.btn_remove = QPushButton("➖ 移除选中")
        self.btn_clear = QPushButton("🗑 清空列表")
        for btn in (self.btn_add_files, self.btn_add_dir, self.btn_remove, self.btn_clear):
            toolbar.addWidget(btn)
        toolbar.addStretch()
        main_layout.addLayout(toolbar)

        self.table = DropTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["文件名", "类型", "状态", "进度", "输出路径"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Fixed)
        self.table.setColumnWidth(3, 120)
        self.table.set_drop_callback(self._on_files_dropped)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        main_layout.addWidget(self.table, stretch=1)

        settings_group = QGroupBox("转换设置")
        settings_layout = QHBoxLayout(settings_group)

        settings_layout.addWidget(QLabel("输出格式:"))
        self.combo_format = QComboBox()
        for label, fmt, desc in SUPPORTED_OUTPUT_FORMATS:
            self.combo_format.addItem(f"{label} ({desc})", fmt)
        settings_layout.addWidget(self.combo_format)

        settings_layout.addWidget(QLabel("音质:"))
        self.combo_bitrate = QComboBox()
        for label, val in BITRATE_PRESETS:
            self.combo_bitrate.addItem(label, val)
        settings_layout.addWidget(self.combo_bitrate)

        settings_layout.addWidget(QLabel("采样率:"))
        self.combo_samplerate = QComboBox()
        for label, val in SAMPLE_RATE_PRESETS:
            self.combo_samplerate.addItem(label, val)
        settings_layout.addWidget(self.combo_samplerate)

        settings_layout.addStretch()
        main_layout.addWidget(settings_group)

        output_group = QGroupBox("输出位置")
        output_layout = QHBoxLayout(output_group)
        self.radio_samedir = QRadioButton("同源目录")
        self.radio_customdir = QRadioButton("指定目录:")
        self.dir_group = QButtonGroup()
        self.dir_group.addButton(self.radio_samedir)
        self.dir_group.addButton(self.radio_customdir)
        self.edit_outputdir = QLineEdit()
        self.edit_outputdir.setPlaceholderText("选择输出目录...")
        self.edit_outputdir.setEnabled(False)
        self.btn_browsedir = QPushButton("浏览...")
        self.btn_browsedir.setEnabled(False)
        output_layout.addWidget(self.radio_samedir)
        output_layout.addWidget(self.radio_customdir)
        output_layout.addWidget(self.edit_outputdir, stretch=1)
        output_layout.addWidget(self.btn_browsedir)
        main_layout.addWidget(output_group)

        decrypt_group = QGroupBox("解密设置")
        decrypt_layout = QHBoxLayout(decrypt_group)
        decrypt_layout.addWidget(QLabel("启用解密器:"))
        self.decrypt_checks = {}
        for fmt_info in get_supported_formats():
            cb = QCheckBox(f"{fmt_info['name']} ({fmt_info['desc']})")
            cb.setChecked(True)
            decrypt_layout.addWidget(cb)
            self.decrypt_checks[fmt_info["name"]] = cb
        self.chk_also_convert = QCheckBox("解密后同时转换格式")
        self.chk_also_convert.setChecked(True)
        decrypt_layout.addWidget(self.chk_also_convert)
        decrypt_layout.addStretch()
        main_layout.addWidget(decrypt_group)

        meta_group = QGroupBox("元数据选项")
        meta_layout = QHBoxLayout(meta_group)
        self.chk_online_fetch = QCheckBox("🌐 元数据不足时联网查找补全")
        self.chk_online_fetch.setChecked(False)
        self.chk_online_fetch.setToolTip(
            "解密后若标题/艺术家/专辑/封面/歌词缺失，\n"
            "自动通过网易云音乐公开API搜索补全并嵌入输出文件。\n"
            "需要联网，仅用于个人元数据补全。"
        )
        self.chk_fetch_image = QCheckBox("📷 嵌入封面图片")
        self.chk_fetch_image.setChecked(True)
        self.chk_fetch_lyrics = QCheckBox("📝 嵌入歌词")
        self.chk_fetch_lyrics.setChecked(True)
        meta_layout.addWidget(self.chk_online_fetch)
        meta_layout.addWidget(self.chk_fetch_image)
        meta_layout.addWidget(self.chk_fetch_lyrics)
        meta_layout.addStretch()
        main_layout.addWidget(meta_group)

        parallel_group = QGroupBox("并行处理")
        parallel_layout = QHBoxLayout(parallel_group)
        parallel_layout.addWidget(QLabel("并行进程数:"))
        self.combo_workers = QComboBox()
        import multiprocessing as _mp
        max_cpu = _mp.cpu_count()
        for i in range(1, max(max_cpu + 1, 5)):
            if i == 1:
                self.combo_workers.addItem("1 (单进程)")
            elif i == max_cpu:
                self.combo_workers.addItem(f"{i} (CPU核心数)")
            else:
                self.combo_workers.addItem(str(i))
        self.combo_workers.setCurrentText(str(max_cpu) if max_cpu <= 4 else "4")
        parallel_layout.addWidget(self.combo_workers)
        parallel_layout.addWidget(QLabel("💡 多进程并行处理多个文件，加速批量转换"))
        parallel_layout.addStretch()
        main_layout.addWidget(parallel_group)

        action_layout = QHBoxLayout()
        self.btn_start = QPushButton("▶ 开始处理")
        self.btn_start.setStyleSheet(
            "QPushButton { background: #28A745; color: white; "
            "font-size: 14px; padding: 8px 24px; border-radius: 4px; }"
            "QPushButton:hover { background: #218838; }"
            "QPushButton:disabled { background: #6c757d; }"
        )
        self.btn_stop = QPushButton("⏹ 停止")
        self.btn_stop.setEnabled(False)
        self.btn_stop.setStyleSheet(
            "QPushButton { background: #DC3545; color: white; "
            "padding: 8px 24px; border-radius: 4px; }"
            "QPushButton:disabled { background: #6c757d; }"
        )
        action_layout.addStretch()
        action_layout.addWidget(self.btn_start)
        action_layout.addWidget(self.btn_stop)
        action_layout.addStretch()
        main_layout.addLayout(action_layout)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMaximumHeight(120)
        self.log_text.setStyleSheet(
            "QTextEdit { background: #1e1e1e; color: #d4d4d4; "
            "font-family: monospace; font-size: 11px; }"
        )
        main_layout.addWidget(self.log_text)

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        ff_ver = get_ffmpeg_version()
        if ff_ver:
            self.status_bar.showMessage(f"就绪 | {ff_ver}")
        else:
            self.status_bar.showMessage("就绪 | ⚠ 未检测到 FFmpeg，请安装或放入 bin/ 目录")

        self.btn_add_files.clicked.connect(self._add_files)
        self.btn_add_dir.clicked.connect(self._add_directory)
        self.btn_remove.clicked.connect(self._remove_selected)
        self.btn_clear.clicked.connect(self._clear_list)
        self.btn_browsedir.clicked.connect(self._browse_output_dir)
        self.btn_start.clicked.connect(self._start_processing)
        self.btn_stop.clicked.connect(self._stop_processing)
        self.radio_customdir.toggled.connect(self._on_dir_mode_changed)

    def _on_dir_mode_changed(self):
        custom = self.radio_customdir.isChecked()
        self.edit_outputdir.setEnabled(custom)
        self.btn_browsedir.setEnabled(custom)

    def _on_files_dropped(self, files):
        self._add_file_list(files)

    def _add_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "选择音频文件", "",
            "音频文件 (*.mp3 *.flac *.wav *.ogg *.aac *.m4a *.wma *.aiff "
            "*.ncm *.kgm *.kgma *.vpr "
            "*.qmc0 *.qmc3 *.qmc4 *.qmc6 *.qmc2 *.qmcflac *.qmcogg "
            "*.mgg *.mgg1 *.mgg0 *.mflac *.mflac0 *.mflac1 *.mflac2 "
            "*.kwm *.kwe *.xm *.xami *.migu *.miguflac *.migump3 "
            ");;所有文件 (*)"
        )
        if files:
            self._add_file_list(files)

    def _add_directory(self):
        d = QFileDialog.getExistingDirectory(self, "选择文件夹")
        if d:
            files = []
            for root, dirs, fnames in os.walk(d):
                for fn in fnames:
                    files.append(os.path.join(root, fn))
            self._add_file_list(files)

    def _add_file_list(self, files):
        for path in files:
            if not os.path.isfile(path):
                continue
            ext = os.path.splitext(path)[1].lower()
            if is_supported_audio(path) or is_encrypted_file(path):
                self._add_table_row(path)

    def _add_table_row(self, path):
        row = self.table.rowCount()
        self.table.insertRow(row)

        self.table.setItem(row, 0, QTableWidgetItem(os.path.basename(path)))

        if is_encrypted_file(path):
            dec = detect_format(path)
            type_text = f"🔒 {dec['name']} ({dec['desc']})"
        elif is_supported_audio(path):
            type_text = f"🎵 {ext.upper()}"
        else:
            type_text = "❓ 未知"
        self.table.setItem(row, 1, QTableWidgetItem(type_text))
        self.table.setItem(row, 2, QTableWidgetItem("等待中"))
        self.table.setItem(row, 4, QTableWidgetItem(path))

        progress = QProgressBar()
        progress.setRange(0, 100)
        progress.setValue(0)
        self.table.setCellWidget(row, 3, progress)

    def _remove_selected(self):
        rows = set()
        for item in self.table.selectedItems():
            rows.add(item.row())
        for row in sorted(rows, reverse=True):
            self.table.removeRow(row)

    def _clear_list(self):
        self.table.setRowCount(0)

    def _browse_output_dir(self):
        d = QFileDialog.getExistingDirectory(self, "选择输出目录")
        if d:
            self.edit_outputdir.setText(d)

    def _get_output_dir(self, input_path):
        if self.radio_customdir.isChecked() and self.edit_outputdir.text():
            return self.edit_outputdir.text()
        return os.path.dirname(input_path)

    def _start_processing(self):
        if self.table.rowCount() == 0:
            QMessageBox.warning(self, "提示", "请先添加文件")
            return

        output_format = self.combo_format.currentData()
        bitrate = self.combo_bitrate.currentData()
        sample_rate = self.combo_samplerate.currentData()

        enabled_decryptors = [
            name for name, cb in self.decrypt_checks.items() if cb.isChecked()
        ]
        if not enabled_decryptors:
            reply = QMessageBox.question(
                self, "确认", "未启用任何解密器，加密文件将被跳过。继续？",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return

        also_convert = self.chk_also_convert.isChecked()
        online_fetch = self.chk_online_fetch.isChecked()
        fetch_image = self.chk_fetch_image.isChecked()
        fetch_lyrics = self.chk_fetch_lyrics.isChecked()

        self.tasks = []
        for row in range(self.table.rowCount()):
            path_item = self.table.item(row, 4)
            if not path_item:
                continue
            input_path = path_item.text()
            self.tasks.append({
                "input_path": input_path,
                "output_dir": self._get_output_dir(input_path),
                "output_format": output_format,
                "bitrate": bitrate,
                "sample_rate": sample_rate,
                "enabled_decryptors": enabled_decryptors,
                "also_convert": also_convert,
                "online_fetch": online_fetch,
                "fetch_image": fetch_image,
                "fetch_lyrics": fetch_lyrics,
            })

        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.log_text.clear()
        self.log_text.append("========== 开始处理 ==========")

        worker_count = int(self.combo_workers.currentText().split()[0])
        self.worker = ConvertWorker(self.tasks, worker_count)
        self.worker.signals.progress.connect(self._on_progress)
        self.worker.signals.finished.connect(self._on_finished)
        self.worker.signals.log.connect(self._on_log)
        self.worker.start()

    def _stop_processing(self):
        if self.worker:
            self.worker.stop()
            self.log_text.append("正在停止...")

    def _on_progress(self, row, progress):
        bar = self.table.cellWidget(row, 3)
        if bar:
            bar.setValue(int(progress * 100))

    def _on_finished(self, row, success, message):
        status_item = self.table.item(row, 2)
        bar = self.table.cellWidget(row, 3)
        if success:
            if status_item:
                status_item.setText("✅ 完成")
                status_item.setForeground(Qt.green)
            if bar:
                bar.setValue(100)
            self.table.item(row, 4).setText(message)
        else:
            if status_item:
                status_item.setText("❌ 失败")
                status_item.setForeground(Qt.red)
            self.log_text.append(f"[错误] 行{row+1}: {message}")

        if row == len(self.tasks) - 1:
            self.btn_start.setEnabled(True)
            self.btn_stop.setEnabled(False)
            self.log_text.append("========== 处理完成 ==========")
            self._save_settings()
            QMessageBox.information(self, "完成", "所有文件处理完成！")

    def _on_log(self, msg):
        self.log_text.append(msg)

    def _load_settings(self):
        cfg = self.config
        idx = self.combo_format.findData(cfg.get("output_format", "mp3"))
        if idx >= 0:
            self.combo_format.setCurrentIndex(idx)
        idx = self.combo_bitrate.findData(cfg.get("bitrate", "320k"))
        if idx >= 0:
            self.combo_bitrate.setCurrentIndex(idx)
        if cfg.get("same_dir", True):
            self.radio_samedir.setChecked(True)
        else:
            self.radio_customdir.setChecked(True)
            self.edit_outputdir.setText(cfg.get("output_dir", ""))

    def _save_settings(self):
        self.config["output_format"] = self.combo_format.currentData()
        self.config["bitrate"] = self.combo_bitrate.currentData()
        self.config["same_dir"] = self.radio_samedir.isChecked()
        self.config["output_dir"] = self.edit_outputdir.text()
        save_config(self.config)

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            reply = QMessageBox.question(
                self, "确认退出", "正在处理中，确定退出？",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                event.ignore()
                return
            self.worker.stop()
            self.worker.wait(3000)
        self._save_settings()
        event.accept()


def run():
    app = QApplication(sys.argv)
    app.setApplicationName("音频转换器")
    app.setStyle("Fusion")

    font = QFont()
    font.setPointSize(10)
    app.setFont(font)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    run()
