"""IconForge - Image to ICO/ICNS Converter (GUI)."""

import os
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QFrame, QPushButton, QProgressBar, QFileDialog, QCheckBox,
    QMessageBox, QGridLayout, QListWidget, QListWidgetItem, QAbstractItemView,
)

from . import config
from .converter import convert_batch, is_supported_input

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
QPushButton#primary:hover {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #7d6dff, stop:1 #5b50f1);
}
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
QCheckBox:disabled { color: #a3abc0; }
QListWidget#fileList {
    background: #fbfcff; border: 1px solid #e2e7f0; border-radius: 10px;
    padding: 4px; color: #2d3350; font-size: 12px; outline: none;
}
QListWidget#fileList::item { padding: 6px 8px; border-radius: 6px; }
QListWidget#fileList::item:selected { background: #e9e6ff; color: #312e81; }
QProgressBar {
    border: none; border-radius: 8px; background: #e6eaf4;
    max-height: 10px; min-height: 10px; text-align: center; color: transparent;
}
QProgressBar::chunk { border-radius: 8px; background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7c6bff, stop:1 #5b50f1); }
"""


class DropZone(QFrame):
    dropped = Signal(list)

    def __init__(self):
        super().__init__()
        self.setObjectName("card")
        self.setMinimumHeight(150)
        self.setAcceptDrops(True)
        self._reset_style()

        self.title = QLabel("Drag & drop images or folders")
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
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(10)
        layout.addWidget(self.title)
        layout.addWidget(self.hint)
        layout.addWidget(self.browse, 0, Qt.AlignmentFlag.AlignHCenter)

    def _open_file_dialog(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Select images", "",
            "Images (*.png *.jpg *.jpeg *.bmp *.gif *.webp *.tif *.tiff *.ico *.svg *.svgz);;All files (*.*)"
        )
        if paths:
            self.dropped.emit(paths)

    @staticmethod
    def _expand_paths(paths):
        """Expand dropped folders (one level) and keep supported files only."""
        collected = []
        for raw in paths:
            path = Path(raw)
            try:
                if path.is_dir():
                    children = sorted(
                        (p for p in path.iterdir()
                         if p.is_file() and is_supported_input(p)),
                        key=lambda p: p.name.lower(),
                    )
                    collected.extend(str(p) for p in children)
                elif path.is_file() and is_supported_input(path):
                    collected.append(str(path))
            except OSError:
                continue
        return collected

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
        local_paths = [
            url.toLocalFile()
            for url in event.mimeData().urls()
            if url.isLocalFile()
        ]
        paths = self._expand_paths(local_paths)
        if paths:
            event.acceptProposedAction()
            self.dropped.emit(paths)
        else:
            event.ignore()
            QMessageBox.warning(
                self, "Unsupported",
                "Please drop supported image files (PNG, JPG, SVG, …) or a folder containing them.",
            )


class ConversionThread(QThread):
    progress = Signal(int, str)

    def __init__(self, input_paths, sizes, output_format):
        super().__init__()
        self.input_paths = list(input_paths)
        self.sizes = list(sizes)
        self.output_format = output_format
        self.results = []
        self.error = ""

    def run(self):
        try:
            def on_progress(index, total, input_path):
                percent = int(((index - 1) / total) * 100) if total else 0
                self.progress.emit(
                    percent,
                    f"Converting {index} of {total}: {Path(input_path).name}…",
                )

            self.results = convert_batch(
                self.input_paths, self.sizes, self.output_format,
                progress=on_progress,
            )
            self.progress.emit(100, "Done")
        except Exception as e:
            self.error = str(e)


class IconForgeApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("IconForge — Image to ICO / ICNS Converter")
        self.setMinimumSize(720, 660)
        self.resize(840, 730)
        self.setStyleSheet(APP_STYLE)

        self.input_paths = []
        self.output_format = ".ico"
        self.selected_sizes = set(config.DEFAULT_SIZES)
        self.thread = None
        self.busy = False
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
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(10)

        title = QLabel("IconForge")
        title.setObjectName("title")
        subtitle = QLabel("Batch-convert PNG · JPG · SVG and more into ICO / ICNS icons")
        subtitle.setObjectName("subtitle")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        self.drop_zone = DropZone()
        self.drop_zone.dropped.connect(self._on_files)
        layout.addWidget(self.drop_zone)

        self.queue_card = QFrame()
        self.queue_card.setObjectName("card")
        queue_layout = QVBoxLayout(self.queue_card)
        queue_layout.setContentsMargins(16, 12, 16, 12)
        queue_layout.setSpacing(8)

        queue_header = QHBoxLayout()
        queue_header.setSpacing(8)
        self.queue_title = QLabel("Selected images (0)")
        self.queue_title.setStyleSheet("font-weight:700; font-size:12px; color:#4a5470; border:none;")
        self.remove_btn = QPushButton("Remove")
        self.remove_btn.setObjectName("secondary")
        self.remove_btn.setEnabled(False)
        self.remove_btn.clicked.connect(self._remove_selected)
        self.clear_btn = QPushButton("Clear all")
        self.clear_btn.setObjectName("secondary")
        self.clear_btn.setEnabled(False)
        self.clear_btn.clicked.connect(self._clear_files)
        queue_header.addWidget(self.queue_title)
        queue_header.addStretch()
        queue_header.addWidget(self.remove_btn)
        queue_header.addWidget(self.clear_btn)
        queue_layout.addLayout(queue_header)

        self.file_list = QListWidget()
        self.file_list.setObjectName("fileList")
        self.file_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.file_list.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.file_list.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.file_list.setFixedHeight(94)
        self.file_list.itemSelectionChanged.connect(self._update_queue_buttons)
        queue_layout.addWidget(self.file_list)

        self.queue_card.setVisible(False)
        layout.addWidget(self.queue_card)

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
        size_title = QLabel("Sizes (px) · 512 px is ICNS-only")
        size_title.setStyleSheet("font-weight:700; font-size:12px; color:#4a5470; border:none;")
        size_layout.addWidget(size_title)
        size_grid = QGridLayout()
        size_grid.setSpacing(8)
        self.size_checks = {}
        for i, s in enumerate(config.UI_SIZES):
            cb = QCheckBox(f"{s}px")
            cb.setChecked(s in self.selected_sizes)
            cb.setEnabled(self._size_allowed(s))
            if s > config.ICO_MAX_SIZE:
                cb.setToolTip("ICNS only — ICO directory entries max out at 256 px.")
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

        self.status = QLabel("Drop images to begin.")
        self.status.setWordWrap(True)
        self.status.setStyleSheet("color: #5a6478; font-size: 13px; border: none;")
        layout.addWidget(self.status)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.hide()
        layout.addWidget(self.progress)

        self._sync_preset_checks()

    def _size_allowed(self, size):
        return self.output_format == ".icns" or size <= config.ICO_MAX_SIZE

    def _sync_preset_checks(self):
        for name, chip in self.preset_chips.items():
            preset = {
                s for s in config.SIZE_PRESETS[name] if self._size_allowed(s)
            }
            chip.setChecked(preset == self.selected_sizes)

    def _set_busy(self, busy):
        self.busy = busy
        self.convert_btn.setEnabled(not busy)
        self.drop_zone.setEnabled(not busy)
        self.file_list.setEnabled(not busy)
        self.fmt_ico.setEnabled(not busy)
        self.fmt_icns.setEnabled(not busy)
        for chip in self.preset_chips.values():
            chip.setEnabled(not busy)
        for size, cb in self.size_checks.items():
            cb.setEnabled(not busy and self._size_allowed(size))
        self._update_queue_buttons()

    def _update_queue_buttons(self):
        self.remove_btn.setEnabled(
            not self.busy and bool(self.file_list.selectedItems())
        )
        self.clear_btn.setEnabled(not self.busy and self.file_list.count() > 0)
        self.open_btn.setEnabled(not self.busy and self.last_output is not None)

    def _set_format(self, fmt):
        self.output_format = fmt
        self.fmt_ico.setChecked(fmt == ".ico")
        self.fmt_icns.setChecked(fmt == ".icns")

        removed = {s for s in self.selected_sizes if not self._size_allowed(s)}
        self.selected_sizes -= removed
        for size, cb in self.size_checks.items():
            allowed = self._size_allowed(size)
            cb.blockSignals(True)
            cb.setEnabled(allowed)
            if not allowed:
                cb.setChecked(False)
            cb.blockSignals(False)

        if removed:
            self.status.setStyleSheet("color: #b45309; font-size: 13px; font-weight: 600; border: none;")
            self.status.setText(
                f"{fmt} does not support sizes above {config.ICO_MAX_SIZE} px — "
                "those sizes were deselected."
            )
        self._sync_preset_checks()

    def _set_sizes(self, sizes):
        self.selected_sizes = {s for s in sizes if self._size_allowed(s)}
        for s, cb in self.size_checks.items():
            cb.blockSignals(True)
            cb.setChecked(s in self.selected_sizes)
            cb.blockSignals(False)
        self._sync_preset_checks()

    def _on_size_toggle(self, size, checked):
        if checked:
            self.selected_sizes.add(size)
        else:
            self.selected_sizes.discard(size)
        self._sync_preset_checks()

    def _on_files(self, paths):
        if self.busy:
            return

        existing = {
            os.path.normcase(os.path.abspath(path))
            for path in self.input_paths
        }
        added = 0
        for raw in paths:
            path = os.path.abspath(str(raw))
            key = os.path.normcase(path)
            if key in existing or not is_supported_input(path):
                continue
            existing.add(key)
            self.input_paths.append(path)
            item = QListWidgetItem(f"{Path(path).name}  ·  {Path(path).parent}")
            item.setData(Qt.ItemDataRole.UserRole, path)
            item.setToolTip(path)
            self.file_list.addItem(item)
            added += 1

        if added:
            self._refresh_queue()
            self.status.setStyleSheet("color: #2f6b3a; font-size: 13px; font-weight: 600; border: none;")
            self.status.setText(
                f"Added {added} image{'s' if added != 1 else ''} — "
                f"{len(self.input_paths)} ready to convert."
            )
            self.progress.setValue(0)
            self.progress.hide()
        else:
            self.status.setStyleSheet("color: #5a6478; font-size: 13px; border: none;")
            self.status.setText("No new images were added.")

    def _refresh_queue(self):
        count = self.file_list.count()
        self.queue_card.setVisible(count > 0)
        self.queue_title.setText(f"Selected images ({count})")
        noun = "image" if count == 1 else "images"
        self.convert_btn.setText(f"Convert {count} {noun}" if count else "Convert")
        self.drop_zone.title.setText(
            "Drag & drop more images or folders" if count else "Drag & drop images or folders"
        )
        self._update_queue_buttons()

    def _remove_selected(self):
        rows = sorted(
            (self.file_list.row(item) for item in self.file_list.selectedItems()),
            reverse=True,
        )
        for row in rows:
            self.file_list.takeItem(row)
        self.input_paths = [
            self.file_list.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.file_list.count())
        ]
        self._refresh_queue()
        self.status.setStyleSheet("color: #5a6478; font-size: 13px; border: none;")
        if self.input_paths:
            self.status.setText(f"{len(self.input_paths)} image(s) selected.")
        else:
            self.status.setText("Drop images to begin.")

    def _clear_files(self):
        self.file_list.clear()
        self.input_paths = []
        self.last_output = None
        self.progress.setValue(0)
        self.progress.hide()
        self._refresh_queue()
        self.status.setStyleSheet("color: #5a6478; font-size: 13px; border: none;")
        self.status.setText("Drop images to begin.")

    def _convert(self):
        if not self.input_paths:
            QMessageBox.information(self, "No files", "Please choose at least one image first.")
            return

        sizes = sorted(s for s in self.selected_sizes if self._size_allowed(s))
        if not sizes:
            QMessageBox.warning(self, "No sizes", "Select at least one size.")
            return

        self._set_busy(True)
        self.last_output = None
        self.open_btn.setEnabled(False)
        self.progress.setValue(0)
        self.progress.show()
        self.status.setStyleSheet("")
        self.status.setText(
            f"Converting {len(self.input_paths)} image"
            f"{'s' if len(self.input_paths) != 1 else ''}…"
        )

        self.thread = ConversionThread(self.input_paths, sizes, self.output_format)
        self.thread.progress.connect(self._on_progress)
        self.thread.finished.connect(self._on_batch_finished)
        self.thread.start()

    def _on_progress(self, value, label):
        self.progress.setValue(value)
        if label:
            self.status.setText(label)

    def _on_batch_finished(self):
        thread = self.thread
        self.thread = None
        if thread is None:
            return

        results = list(thread.results)
        fatal_error = thread.error
        thread.deleteLater()

        self._set_busy(False)
        self.progress.hide()

        if fatal_error:
            self.status.setStyleSheet("color: #b91c1c; font-size: 13px; font-weight: 600; border: none;")
            self.status.setText(f"Conversion failed: {fatal_error}")
            QMessageBox.critical(self, "Conversion failed", fatal_error)
            return

        succeeded = [r for r in results if r.ok]
        failed = [r for r in results if not r.ok]

        if succeeded:
            self.last_output = succeeded[-1].output_path
            self.progress.setValue(100)
            self.open_btn.setEnabled(True)

        if failed:
            self.status.setStyleSheet("color: #b45309; font-size: 13px; font-weight: 600; border: none;")
            if succeeded:
                self.status.setText(
                    f"Converted {len(succeeded)} of {len(results)} images — "
                    f"{len(failed)} failed."
                )
            else:
                self.status.setText(
                    f"Conversion failed for {len(failed)} "
                    f"image{'s' if len(failed) != 1 else ''}."
                )
            self._show_failures(failed)
        elif succeeded:
            n_sizes = len(succeeded[0].sizes or [])
            self.status.setStyleSheet("color: #2f6b3a; font-size: 13px; font-weight: 600; border: none;")
            self.status.setText(
                f"Saved {len(succeeded)} icon{'s' if len(succeeded) != 1 else ''} "
                f"({self.output_format}, {n_sizes} size{'s' if n_sizes != 1 else ''} each)."
            )
        else:
            self.status.setText("No images to convert.")

    def _show_failures(self, failed):
        lines = [
            f"• {Path(r.input_path).name}: {r.error}"
            for r in failed[:10]
        ]
        if len(failed) > 10:
            lines.append(f"…and {len(failed) - 10} more.")
        QMessageBox.warning(self, "Conversion issues", "\n".join(lines))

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

    def closeEvent(self, event):
        if self.thread is not None and self.thread.isRunning():
            self.thread.requestInterruption()
            if not self.thread.wait(3000):
                self.thread.terminate()
                self.thread.wait()
        super().closeEvent(event)


def run_app():
    app = QApplication(sys.argv)
    app.setApplicationName("IconForge")
    app.setOrganizationName("IconForge")
    app.setApplicationVersion(config.APP_VERSION)
    window = IconForgeApp()
    window.show()
    sys.exit(app.exec())
