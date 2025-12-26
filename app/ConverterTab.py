import logging
import os
import subprocess
from pathlib import Path
from shutil import which

from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

INITAIL_MUSIC_DIR: str = str(Path.home() / "Music")


class ConverterWorker(QObject):
    progress_log = Signal(str)
    progress_bar = Signal(int)
    finished = Signal()
    error = Signal(str)

    def __init__(self, files, output_dir, target_format, bitrate):
        super().__init__()
        self.files = files
        self.output_dir = output_dir
        self.target_format = target_format
        self.bitrate = bitrate
        self.is_running = True

    def get_ffmpeg_path(self):
        path = which("ffmpeg")
        if path:
            return path
        local_path = os.path.join(os.getcwd(), "ffmpeg.exe")
        if os.path.exists(local_path):
            return local_path
        raise FileNotFoundError("FFmpeg not found!")

    def run(self):
        try:
            ffmpeg_path = self.get_ffmpeg_path()
            total = len(self.files)
            os.makedirs(self.output_dir, exist_ok=True)

            for i, file_path in enumerate(self.files):
                if not self.is_running:
                    break

                p = Path(file_path)
                out_name = f"{p.stem}.{self.target_format}"
                out_path = os.path.join(self.output_dir, out_name)

                self.progress_log.emit(f"⏳ {p.name} -> {out_name}...")

                cmd = [ffmpeg_path, "-y", "-vn", "-i", file_path, "-map_metadata", "0"]
                if self.target_format not in ["wav", "flac"]:
                    cmd.extend(["-b:a", self.bitrate])
                cmd.append(out_path)

                si = subprocess.STARTUPINFO()
                si.dwFlags |= subprocess.STARTF_USESHOWWINDOW

                proc = subprocess.run(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    startupinfo=si,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )

                if proc.returncode == 0:
                    self.progress_log.emit(f"✔️ OK: {out_name}")
                else:
                    self.progress_log.emit(f"⛔ Fail: {p.name}")
                    logging.error(proc.stderr)

                self.progress_bar.emit(int(((i + 1) / total) * 100))

            self.progress_log.emit("Finished.")
        except Exception as e:
            self.error.emit(str(e))
        finally:
            self.finished.emit()

    def stop(self):
        self.is_running = False


class ConverterTab(QWidget):
    def __init__(self):
        super().__init__()
        self.files_to_convert = []
        self.worker = None
        self.stoped_manualy = False
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)

        # File selection
        sel_layout = QHBoxLayout()
        self.lbl_count = QLabel("Files: 0")
        btn_file = QPushButton("Select files")
        btn_file.clicked.connect(self.select_files)
        btn_file.setProperty("class", "blue")
        btn_dir = QPushButton("Select folder")
        btn_dir.clicked.connect(self.select_dir)
        btn_dir.setProperty("class", "blue")
        sel_layout.addWidget(self.lbl_count)
        sel_layout.addWidget(btn_file)
        sel_layout.addWidget(btn_dir)
        layout.addLayout(sel_layout)

        # Settings
        set_layout = QHBoxLayout()
        self.combo_fmt = QComboBox()
        self.combo_fmt.addItems(["mp3", "wav", "flac", "m4a"])
        self.combo_fmt.currentTextChanged.connect(self.on_fmt_change)
        self.combo_bit = QComboBox()
        self.combo_bit.addItems(["320k", "256k", "192k", "128k"])
        set_layout.addWidget(QLabel("Format to convert:"))
        set_layout.addWidget(self.combo_fmt)
        self.lbl_bit = QLabel("Bitrate:")
        set_layout.addWidget(self.lbl_bit)
        set_layout.addWidget(self.combo_bit)
        layout.addLayout(set_layout)

        # Output
        out_layout = QHBoxLayout()
        self.line_out = QLineEdit(str(Path.home() / "Music" / "Converted"))
        btn_out = QPushButton("...")
        btn_out.clicked.connect(self.select_out)
        out_layout.addWidget(QLabel("Destination:"))
        out_layout.addWidget(self.line_out)
        out_layout.addWidget(btn_out)
        layout.addLayout(out_layout)

        btn_layout = QHBoxLayout()

        self.btn_run = QPushButton("Run")
        self.btn_run.setProperty("class", "purple")
        self.btn_run.clicked.connect(self.run)

        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setProperty("class", "red")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self.stop_process)

        btn_layout.addWidget(self.btn_run)
        btn_layout.addWidget(self.btn_stop)
        layout.addLayout(btn_layout)

        # Progress and log
        self.prog = QProgressBar()
        layout.addWidget(self.prog)

        self.log = QTextEdit()
        self.log.setReadOnly(True)
        layout.addWidget(self.log)

    def on_fmt_change(self, txt):
        enabled = txt not in ["wav", "flac"]
        self.combo_bit.setEnabled(enabled)
        self.lbl_bit.setEnabled(enabled)

    def select_files(self):
        fs, _ = QFileDialog.getOpenFileNames(
            self,
            "Select files",
            INITAIL_MUSIC_DIR,
            "Audio (*.mp3 *.wav *.flac *.m4a *.aac)",
        )
        if fs:
            self.files_to_convert = fs
            self.lbl_count.setText(f"Files: {len(fs)}")

    def select_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Select folder", INITAIL_MUSIC_DIR)
        if d:
            self.files_to_convert = [
                os.path.join(r, f)
                for r, _, fs in os.walk(d)
                for f in fs
                if f.endswith((".mp3", ".wav", ".flac", ".m4a"))
            ]
            self.lbl_count.setText(f"Files: {len(self.files_to_convert)}")

    def select_out(self):
        d = QFileDialog.getExistingDirectory(self, "Where to store")
        if d:
            self.line_out.setText(d)

    def run(self):
        if not self.files_to_convert:
            self.log.append("⚠️ No files selected!")
            return

        self.btn_run.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.stoped_manualy = False
        self.log.clear()
        self.prog.setValue(0)

        self.thread = QThread()
        self.worker = ConverterWorker(
            self.files_to_convert,
            self.line_out.text(),
            self.combo_fmt.currentText(),
            self.combo_bit.currentText(),
        )
        self.worker.moveToThread(self.thread)

        self.thread.started.connect(self.worker.run)
        self.worker.progress_log.connect(self.log.append)
        self.worker.progress_bar.connect(self.prog.setValue)

        self.worker.finished.connect(self.on_process_finished)
        self.worker.finished.connect(self.thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.thread.deleteLater)

        self.thread.start()

    def stop_process(self):
        if self.worker:
            self.log.append("⚠️ Stopping process...")
            self.worker.stop()
            self.stoped_manualy = True
            self.btn_stop.setEnabled(False)

    def on_process_finished(self):
        self.btn_run.setEnabled(True)
        self.btn_stop.setEnabled(False)

        if not self.stoped_manualy:
            QMessageBox.information(
                self, "Conversion Complete", "All tasks have finished."
            )
