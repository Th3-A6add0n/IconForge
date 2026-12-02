"""IconForge - Image to ICO/ICNS Converter (GUI)."""

import os
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QFrame, QPushButton, QProgressBar, QFileDialog, QCheckBox,
    QMessageBox, QGridLayout
)

from . import config
from .converter import convert_any, is_supported_input

APP_STYLE = """
QMainWindow { background: #f4f6fb; }
QLabel#title { font-size: 28px; font-weight: 800; color: #1b2233; }
QLabel#subtitle { font-size: 13px; color: #5a6478; }
QFrame#card { background: #ffffff; border-radius: 16px; border: 1px solid #e2e7f0; }
QPushButton#primary {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #6d5cff, stop:1 #4f46e5);
    color: #ffffff; border: none; border-radius: 12px; padding: 14px 30px;
    font-size: 16px; font-weight: 700;
}
QPushButton#primary:hover { opacity: 0.92; }
QPushButton#primary:disabled { background: #c6cbe0; color: #f2f4fa; }
QPushButton#secondary {
    background: #eef1f8; color: #2d3350; border: none; border-radius: 10px;
    padding: 10px 18px; font-size: 13px; font-weight: 600;
}
QPushButton#secondary:hover { background: #e2e7f4; }
QPushButton#secondary:disabled { background: #eceff6; color: #a3abc0; }
QPushButton#chip {
    background: #ffffff; color: #2d3350; border: 2px solid #dbe1ee; border-radius: 10px;
    padding: 8px 14px; font-size: 12px; font-weight: 700;
}
QPushButton#chip:checked { border-color: #5b50f1; background: #efedff; color: #4338ca; }
QCheckBox { color: #2d3350; font-size: 13px; font-weight: 600; }
QCheckBox::indicator { width: 18px; height: 18px; border-radius: 5px; background: #ffffff; border: 2px solid #c4cce0; }
QCheckBox::indicator:checked { background: #5b50f1; border-color: #5b50f1; }
QProgressBar {
    border: none; border-radius: 8px; background: #e6eaf4;
    max-height: 10px; min-height: 10px; text-align: center; color: transparent;
}
QProgressBar::chunk { border-radius: 8px; background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7c6bff, stop:1 #5b50f1); }
"""


class DropZone(QFrame):
    dropped = Signal(str)

    def __init__(self):
        super().__init__()
        self.setObjectName("card")
        self.setMinimumHeight(180)
        self.setAcceptDrops(True)
        self._reset_style()

        self.title = QLabel("Drag & drop your image here")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title.setStyleSheet("font-size: 17px; font-weight: 700; color: #2b3350; border: none;")

        self.hint = QLabel("PNG · JPG · BMP · GIF · WebP · TIFF · ICO · SVG")
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint.setStyleSheet("color: #8a91a8; font-size: 12px; border: none;")

        self.browse = QPushButton("Browse…")
        self.browse.setObjectName("secondary")
        self.browse.setCursor(Qt.CursorShape.PointingHandCursor)
        self.browse.clicked.connect(self._open_file_dialog)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(10)
        layout.addSpacing(10)
        layout.addWidget(self.title)
        layout.addWidget(self.hint)
        layout.addWidget(self.browse, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(10)

    def _open_file_dialog(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select an image", "",
            "Images (*.png *.jpg *.jpeg *.bmp *.gif *.webp *.tif *.tiff *.ico *.svg *.svgz);;All files (*.*)"
        )
        if path:
            self.dropped.emit(path)

    def _reset_style(self):
        self.setStyleSheet("QFrame#card { border: 2px dashed #b9c2d8; border-radius: 18px; background: #fbfcff; }")

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.setStyleSheet("QFrame#card { border: 2px dashed #5b50f1; border-radius: 18px; background: #eef0ff; }")
        else:
            event.ignore()

    def dragLeaveEvent(self, event):
        self._reset_style()

    def dropEvent(self, event):
        self._reset_style()
        for url in event.mimeData().urls():
            if url.isLocalFile():
                path = url.toLocalFile()
                if is_supported_input(path):
                    self.dropped.emit(path)
                    return
        QMessageBox.warning(self, "Unsupported", "Please drop a supported image file (PNG, JPG, SVG, …).")


class ConversionThread(QThread):
    progress = Signal(int, str)
    finished = Signal(str, object, bool, str)

    def __init__(self, input_path, out_path, sizes, output_format):
        super().__init__()
        self.input_path = input_path
        self.out_path = out_path
        self.sizes = sizes
        self.output_format = output_format

    def run(self):
        try:
            self.progress.emit(20, "Loading image…")
            out_path, resolved = convert_any(self.input_path, self.out_path, self.sizes, self.output_format)
            self.progress.emit(100, "Done")
            self.finished.emit(out_path, resolved, True, "")
        except Exception as e:
            self.finished.emit(self.input_path, None, False, str(e))


class IconForgeApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("IconForge — Image to ICO / ICNS Converter")
        self.setMinimumSize(720, 620)
        self.resize(780, 690)
        self.setStyleSheet(APP_STYLE)

        self.input_path = None
        self.output_format = ".ico"
        self.selected_sizes = set(config.DEFAULT_SIZES)
        self.thread = None
        self.last_output = None

        self._build_icon()
        self._build_ui()

    def _build_icon(self):
        if getattr(sys, "frozen", False):
            base = Path(sys._MEIPASS)
        else:
            base = Path(__file__).resolve().parent.parent
        icon_path = base / "assets" / "app_icon.ico"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(13)

        title = QLabel("IconForge")
        title.setObjectName("title")
        subtitle = QLabel("Convert PNG · JPG · SVG and more into ICO / ICNS icons")
        subtitle.setObjectName("subtitle")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        self.drop_zone = DropZone()
        self.drop_zone.dropped.connect(self._on_file)
        layout.addWidget(self.drop_zone)

        fmt_row = QHBoxLayout()
        fmt_row.setSpacing(8)
        fmt_label = QLabel("Output")
        fmt_label.setStyleSheet("font-weight:700; font-size:13px; color:#2b3350; border:none;")
        fmt_row.addWidget(fmt_label)
        fmt_row.addStretch()
        self.fmt_ico = QPushButton("ICO  (Windows)")
        self.fmt_ico.setObjectName("chip")
        self.fmt_ico.setCheckable(True)
        self.fmt_ico.setChecked(True)
        self.fmt_icns = QPushButton("ICNS  (macOS)")
        self.fmt_icns.setObjectName("chip")
        self.fmt_icns.setCheckable(True)
        self.fmt_ico.clicked.connect(lambda: self._set_format(".ico"))
        self.fmt_icns.clicked.connect(lambda: self._set_format(".icns"))
        fmt_row.addWidget(self.fmt_ico)
        fmt_row.addWidget(self.fmt_icns)
        layout.addLayout(fmt_row)

        presets_row = QHBoxLayout()
        presets_row.setSpacing(7)
        presets_label = QLabel("Preset")
        presets_label.setStyleSheet("font-weight:700; font-size:13px; color:#2b3350; border:none;")
        presets_row.addWidget(presets_label)
        presets_row.addStretch()
        self.preset_chips = {}
        for name, sizes in config.SIZE_PRESETS.items():
            chip = QPushButton(name)
            chip.setObjectName("chip")
            chip.setCheckable(True)
            chip.clicked.connect(lambda _, s=sizes: self._set_sizes(s))
            self.preset_chips[name] = chip
            presets_row.addWidget(chip)
        layout.addLayout(presets_row)

        size_card = QFrame()
        size_card.setObjectName("card")
        size_layout = QVBoxLayout(size_card)
        size_layout.setContentsMargins(16, 12, 16, 14)
        size_layout.setSpacing(8)
        size_title = QLabel("Sizes (px)")
        size_title.setStyleSheet("font-weight:700; font-size:12px; color:#4a5470; border:none;")
        size_layout.addWidget(size_title)
        size_grid = QGridLayout()
        size_grid.setSpacing(8)
        self.size_checks = {}
        for i, s in enumerate(config.ICO_SIZES):
            cb = QCheckBox(f"{s}px")
            cb.setChecked(s in self.selected_sizes)
            cb.toggled.connect(lambda checked, ss=s: self._on_size_toggle(ss, checked))
            self.size_checks[s] = cb
            size_grid.addWidget(cb, i // 7, i % 7)
        size_layout.addLayout(size_grid)
        layout.addWidget(size_card)

        action = QHBoxLayout()
        action.setSpacing(12)
        self.convert_btn = QPushButton("Convert")
        self.convert_btn.setObjectName("primary")
        self.convert_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.convert_btn.clicked.connect(self._convert)
        self.open_btn = QPushButton("Open folder")
        self.open_btn.setObjectName("secondary")
        self.open_btn.setEnabled(False)
        self.open_btn.clicked.connect(self._open_folder)
        action.addWidget(self.convert_btn, 1)
        action.addWidget(self.open_btn)
        layout.addLayout(action)

        self.status = QLabel("Drop an image to begin.")
        self.status.setStyleSheet("color: #5a6478; font-size: 13px; border: none;")
        layout.addWidget(self.status)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.hide()
        layout.addWidget(self.progress)

    def _set_format(self, fmt):
        self.output_format = fmt
        self.fmt_ico.setChecked(fmt == ".ico")
        self.fmt_icns.setChecked(fmt == ".icns")

    def _set_sizes(self, sizes):
        self.selected_sizes = set(sizes)
        for s, cb in self.size_checks.items():
            cb.blockSignals(True)
            cb.setChecked(s in self.selected_sizes)
            cb.blockSignals(False)

    def _on_size_toggle(self, size, checked):
        if checked:
            self.selected_sizes.add(size)
        else:
            self.selected_sizes.discard(size)

    def _on_file(self, path):
        self.input_path = path
        self.status.setStyleSheet("color: #2f6b3a; font-size: 13px; font-weight: 600; border: none;")
        self.status.setText(f"Selected: {Path(path).name}")
        self.progress.setValue(0)
        self.progress.hide()
        self.open_btn.setEnabled(False)

    def _convert(self):
        if not self.input_path:
            QMessageBox.information(self, "No file", "Please choose an image first.")
            return
        if not self.selected_sizes:
            QMessageBox.warning(self, "No sizes", "Select at least one size.")
            return

        out_path = Path(self.input_path).with_suffix(self.output_format)
        sizes = sorted(self.selected_sizes)

        self.convert_btn.setEnabled(False)
        self.open_btn.setEnabled(False)
        self.progress.show()
        self.progress.setValue(5)
        self.status.setStyleSheet("")
        self.status.setText("Converting…")

        self.thread = ConversionThread(self.input_path, str(out_path), sizes, self.output_format)
        self.thread.progress.connect(self._on_progress)
        self.thread.finished.connect(self._on_finished)
        self.thread.start()

    def _on_progress(self, value, label):
        self.progress.setValue(value)
        if label:
            self.status.setText(label)

    def _on_finished(self, path, resolved, success, error):
        self.convert_btn.setEnabled(True)
        self.progress.hide()
        if success:
            self.progress.setValue(100)
            self.last_output = path
            self.open_btn.setEnabled(True)
            self.status.setStyleSheet("color: #2f6b3a; font-weight: 600; border: none;")
            n = len(resolved) if resolved else 0
            self.status.setText(f"Saved: {Path(path).name}  ({n} sizes, {self.output_format})")
        else:
            self.status.setStyleSheet("color: #b91c1c; font-weight: 600; border: none;")
            self.status.setText(f"Failed: {error}")

    def _open_folder(self):
        if not self.last_output:
            return
        import subprocess
        folder = str(Path(self.last_output).parent)
        if sys.platform.startswith("win"):
            os.startfile(folder)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", folder])
        else:
            subprocess.Popen(["xdg-open", folder])


def run_app():
    app = QApplication(sys.argv)
    app.setApplicationName("IconForge")
    app.setOrganizationName("IconForge")
    app.setApplicationVersion(config.APP_VERSION)
    window = IconForgeApp()
    window.show()
    sys.exit(app.exec())
