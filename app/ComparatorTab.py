import json
import os
import subprocess
import sys
from pathlib import Path
from shutil import which

from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

INITAIL_MUSIC_DIR: str = str(Path.home() / "Music")


class TrackInfo:
    """Class for storing information about a track"""

    def __init__(self, path, artist, title, duration):
        self.path = path
        self.artist = (artist or "Unknown").strip()
        self.title = (title or Path(path).stem).strip()
        self.duration = float(duration or 0)

    def is_match(self, other, check_artist=True, check_title=True, check_duration=True):
        """
        Match logic based on selected criteria.
        """

        artists_match = True
        if check_artist:
            artists_match = self.artist.lower() == other.artist.lower()

        titles_match = True
        if check_title:
            titles_match = self.title.lower() == other.title.lower()

        duration_match = True
        if check_duration:
            duration_match = abs(self.duration - other.duration) < 2.0

        return artists_match and titles_match and duration_match


class ScannerWorker(QObject):
    """Scans a folder and extracts metadata via ffprobe"""

    progress = Signal(str)
    scan_finished = Signal(list, str)

    def __init__(self, folder, folder_id):
        super().__init__()
        self.folder = folder
        self.folder_id = folder_id

    def get_ffprobe_path(self):
        path = which("ffprobe")
        if path:
            return path

        local_path = os.path.join(os.getcwd(), "ffprobe.exe")
        if os.path.exists(local_path):
            return local_path

        ffmpeg_p = which("ffmpeg")
        if ffmpeg_p:
            probe_p = os.path.join(os.path.dirname(ffmpeg_p), "ffprobe.exe")
            if os.path.exists(probe_p):
                return probe_p

        return None

    def run(self):
        ffprobe_path = self.get_ffprobe_path()
        if not ffprobe_path:
            self.progress.emit("⛔ FFprobe not found! Cannot scan metadata.")
            self.scan_finished.emit([], self.folder_id)
            return

        tracks = []
        extensions = (".mp3", ".wav", ".flac", ".m4a", ".ogg", ".aac")

        files = []
        for root, _, filenames in os.walk(self.folder):
            for f in filenames:
                if f.lower().endswith(extensions):
                    files.append(os.path.join(root, f))

        total = len(files)
        self.progress.emit(
            f"Starting scan of Folder {self.folder_id} ({total} files)..."
        )

        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        ten_percent_step = max(1, total // 10)

        for idx, file_path in enumerate(files):
            try:
                cmd = [
                    ffprobe_path,
                    "-v",
                    "quiet",
                    "-print_format",
                    "json",
                    "-show_format",
                    "-show_entries",
                    "format=duration,tags:stream=duration,tags",
                    file_path,
                ]

                # Log for Development only
                # if idx == 0:
                #    self.progress.emit(f"Executing CMD: {cmd}")

                proc = subprocess.run(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    startupinfo=si,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )

                if proc.returncode != 0:
                    tracks.append(TrackInfo(file_path, "", "", 0))
                    continue

                data = json.loads(proc.stdout)
                fmt = data.get("format", {})
                tags = fmt.get("tags", {})

                artist = tags.get("artist", tags.get("ARTIST", ""))
                title = tags.get("title", tags.get("TITLE", ""))
                duration = fmt.get("duration", 0)

                tracks.append(TrackInfo(file_path, artist, title, duration))
            except Exception:
                tracks.append(TrackInfo(file_path, "", "", 0))

            if (idx + 1) % ten_percent_step == 0:
                self.progress.emit(f"📂 Scanning {self.folder_id}: {idx}/{total}")

        self.progress.emit(f"Folder {self.folder_id} scanned.")
        self.scan_finished.emit(tracks, self.folder_id)


class DetailsDialog(QDialog):
    """Window with result tables"""

    def __init__(self, common, unique_a, unique_b, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Comparison Details")
        self.resize(900, 600)

        layout = QVBoxLayout(self)
        tabs = QTabWidget()

        tabs.addTab(
            self.create_table(common, is_common=True), f"Matches ({len(common)})"
        )
        tabs.addTab(
            self.create_table(unique_a), f"Unique in Folder 1 ({len(unique_a)})"
        )
        tabs.addTab(
            self.create_table(unique_b), f"Unique in Folder 2 ({len(unique_b)})"
        )

        layout.addWidget(tabs)

        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        layout.addWidget(btn_close)

    def create_table(self, data_list, is_common=False):
        table = QTableWidget()
        cols = ["Artist", "Title", "Duration", "Path"]
        if is_common:
            cols.append("Path (Folder 2)")

        table.setColumnCount(len(cols))
        table.setHorizontalHeaderLabels(cols)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        table.setRowCount(len(data_list))

        for row, item in enumerate(data_list):
            if is_common:
                t1, t2 = item
                self.set_row(
                    table, row, t1.artist, t1.title, t1.duration, t1.path, t2.path
                )
            else:
                t = item
                self.set_row(table, row, t.artist, t.title, t.duration, t.path)
        return table

    def set_row(self, table, row, art, tit, dur, path1, path2=None):
        def m_sec(sec):
            return f"{int(sec) // 60}:{int(sec) % 60:02d}"

        table.setItem(row, 0, QTableWidgetItem(art))
        table.setItem(row, 1, QTableWidgetItem(tit))
        table.setItem(row, 2, QTableWidgetItem(m_sec(dur)))
        table.setItem(row, 3, QTableWidgetItem(path1))
        if path2:
            table.setItem(row, 4, QTableWidgetItem(path2))


class ComparatorTab(QWidget):
    def __init__(self):
        super().__init__()
        self.tracks_a = []
        self.tracks_b = []
        self.scanned_count = 0
        self.active_scans = []

        # Results
        self.res_common = []
        self.res_unique_a = []
        self.res_unique_b = []

        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)

        # Folder A
        hb1 = QHBoxLayout()
        hb1.addWidget(QLabel("<b>Folder 1:</b>"))
        self.line_a = QLineEdit()
        btn_browse_a = QPushButton("Browse")
        btn_browse_a.clicked.connect(lambda: self.select_dir(self.line_a))

        hb1.addWidget(self.line_a)
        hb1.addWidget(btn_browse_a)
        layout.addLayout(hb1)

        # Folder B
        hb2 = QHBoxLayout()
        hb2.addWidget(QLabel("<b>Folder 2:</b>"))
        self.line_b = QLineEdit()
        btn_browse_b = QPushButton("Browse")
        btn_browse_b.clicked.connect(lambda: self.select_dir(self.line_b))

        hb2.addWidget(self.line_b)
        hb2.addWidget(btn_browse_b)
        layout.addLayout(hb2)

        # --- Comparison Criteria Settings ---
        criteria_layout = QHBoxLayout()
        criteria_layout.addWidget(QLabel("<b>Compare by:</b>"))

        self.chk_artist = QCheckBox("Artist")
        self.chk_artist.setChecked(True)  # Default Checked

        self.chk_title = QCheckBox("Title")
        self.chk_title.setChecked(True)  # Default Checked

        self.chk_duration = QCheckBox("Duration")
        self.chk_duration.setChecked(True)  # Default Checked

        criteria_layout.addWidget(self.chk_artist)
        criteria_layout.addWidget(self.chk_title)
        criteria_layout.addWidget(self.chk_duration)
        criteria_layout.addStretch()

        layout.addLayout(criteria_layout)

        # Compare Button
        self.btn_compare = QPushButton("Start comprarison")
        self.btn_compare.setProperty("class", "purple")

        self.btn_compare.clicked.connect(self.start_scan)
        layout.addWidget(self.btn_compare)

        # Stats
        stat_box = QWidget()
        stat_box.setProperty("class", "statArea")
        stat_layout = QHBoxLayout(stat_box)

        self.lbl_match = QLabel("Matched: -")
        self.lbl_match.setProperty("class", "matched")
        self.lbl_uniq_a = QLabel("Unique (1): -")
        self.lbl_uniq_a.setProperty("class", "unique")
        self.lbl_uniq_b = QLabel("Unique in folder 2: -")
        self.lbl_uniq_b.setProperty("class", "unique")
        stat_layout.addWidget(self.lbl_match)
        stat_layout.addWidget(self.lbl_uniq_a)
        stat_layout.addWidget(self.lbl_uniq_b)
        layout.addWidget(stat_box)

        # Details Button
        self.btn_details = QPushButton("Show Detailed List")
        self.btn_details.setProperty("class", "blue")
        self.btn_details.setEnabled(False)
        self.btn_details.clicked.connect(self.show_details)
        layout.addWidget(self.btn_details)

        # Log
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        layout.addWidget(self.log)

    def select_dir(self, line_edit):
        d = QFileDialog.getExistingDirectory(self, "Select Folder", INITAIL_MUSIC_DIR)
        if d:
            line_edit.setText(d)

    def start_scan(self):
        path_a = self.line_a.text()
        path_b = self.line_b.text()

        if not path_a or not path_b:
            QMessageBox.warning(self, "Error", "Please select both folders!")
            return

        # Ensure at least one criteria is selected
        if not (
            self.chk_artist.isChecked()
            or self.chk_title.isChecked()
            or self.chk_duration.isChecked()
        ):
            QMessageBox.warning(
                self, "Error", "Please select at least one comparison criteria!"
            )
            return

        self.log.clear()
        self.tracks_a = []
        self.tracks_b = []
        self.scanned_count = 0
        self.btn_compare.setEnabled(False)
        self.btn_details.setEnabled(False)

        self.log.append("Starting scan...")

        # Scan A
        self.scan_folder(path_a, "A")
        # Scan B
        self.scan_folder(path_b, "B")

    def scan_folder(self, path, folder_id):
        thread = QThread()
        worker = ScannerWorker(path, folder_id)
        worker.moveToThread(thread)

        self.active_scans.append((thread, worker))

        thread.started.connect(worker.run)
        worker.progress.connect(self.log.append)
        worker.scan_finished.connect(self.on_scan_finished)

        worker.scan_finished.connect(thread.quit)
        worker.scan_finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)

        thread.start()

    def on_scan_finished(self, tracks, folder_id):
        if folder_id == "A":
            self.tracks_a = tracks
        else:
            self.tracks_b = tracks

        self.scanned_count += 1
        self.log.append(
            f"Folder {folder_id} scan completed. {len(tracks)} tracks found."
        )

        # When both scans are done
        if self.scanned_count == 2:
            self.log.append("Both folders scanned. Performing comparison...")
            self.perform_comparison()
            self.btn_compare.setEnabled(True)

    def perform_comparison(self):
        self.log.append("🔄 Analyzing data...")

        # Get settings from Checkboxes
        check_artist = self.chk_artist.isChecked()
        check_title = self.chk_title.isChecked()
        check_duration = self.chk_duration.isChecked()

        matches = []
        uniq_a = []
        temp_b = self.tracks_b[:]

        for t_a in self.tracks_a:
            found = False
            for t_b in temp_b:
                # Pass flags to is_match
                if t_a.is_match(t_b, check_artist, check_title, check_duration):
                    matches.append((t_a, t_b))
                    temp_b.remove(t_b)
                    found = True
                    break
            if not found:
                uniq_a.append(t_a)

        uniq_b = temp_b

        self.res_common = matches
        self.res_unique_a = uniq_a
        self.res_unique_b = uniq_b

        self.lbl_match.setText(f"Matched: {len(matches)}")
        self.lbl_uniq_a.setText(f"Unique (1): {len(uniq_a)}")
        self.lbl_uniq_b.setText(f"Unique (2): {len(uniq_b)}")

        self.btn_details.setEnabled(True)
        self.log.append("Comparison completed!")

    def show_details(self):
        dlg = DetailsDialog(self.res_common, self.res_unique_a, self.res_unique_b, self)
        dlg.exec()
