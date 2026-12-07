"""FORMA — Minimal Monochrome Desktop Image Converter (PySide6)."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QIcon, QPixmap
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSlider,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from forma_converter import (
    SUPPORTED_INPUT_EXTENSIONS,
    SUPPORTED_OUTPUT_FORMATS,
    ConvertOptions,
    ConvertResult,
    collect_input_files,
    convert_batch,
)

APP_DIR = Path(__file__).resolve().parent
ASSETS_DIR = APP_DIR / "assets"

DARK_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #0A0A0A;
    color: #FAFAFA;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}
QFrame#Card {
    background-color: #141414;
    border: 1px solid #262626;
    border-radius: 8px;
}
QLabel#SectionTitle {
    color: #A3A3A3;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 1.4px;
    background: transparent;
}
QLabel#Wordmark {
    color: #FAFAFA;
    font-size: 20px;
    font-weight: 700;
    letter-spacing: 5px;
    background: transparent;
}
QLabel#Tagline {
    color: #737373;
    font-size: 12px;
    background: transparent;
}
QLabel#Muted {
    color: #A3A3A3;
    background: transparent;
}
QLineEdit, QComboBox, QSpinBox, QListWidget, QTextEdit {
    background-color: #0A0A0A;
    color: #FAFAFA;
    border: 1px solid #262626;
    border-radius: 6px;
    padding: 6px 10px;
    selection-background-color: #FAFAFA;
    selection-color: #0A0A0A;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QListWidget:focus {
    border: 1px solid #525252;
}
QListWidget, QTextEdit {
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 12px;
}
QPushButton {
    background-color: #1C1C1C;
    color: #FAFAFA;
    border: 1px solid #2E2E2E;
    border-radius: 6px;
    padding: 7px 14px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #262626;
    border-color: #404040;
}
QPushButton:pressed {
    background-color: #141414;
}
QPushButton:disabled {
    color: #525252;
    border-color: #1F1F1F;
}
QPushButton#PrimaryBtn {
    background-color: #FAFAFA;
    color: #0A0A0A;
    border: 1px solid #FAFAFA;
    font-weight: 700;
    letter-spacing: 1.5px;
    padding: 10px 20px;
}
QPushButton#PrimaryBtn:hover {
    background-color: #E5E5E5;
}
QPushButton#PrimaryBtn:disabled {
    background-color: #262626;
    color: #525252;
    border-color: #262626;
}
QCheckBox {
    spacing: 8px;
    color: #D4D4D4;
    background: transparent;
}
QCheckBox::indicator {
    width: 15px;
    height: 15px;
    border: 1px solid #404040;
    border-radius: 3px;
    background: #0A0A0A;
}
QCheckBox::indicator:checked {
    background: #FAFAFA;
    border-color: #FAFAFA;
}
QSlider::groove:horizontal {
    height: 4px;
    background: #262626;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background: #FAFAFA;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
}
QProgressBar {
    background-color: #141414;
    border: 1px solid #262626;
    border-radius: 4px;
    height: 8px;
    text-align: center;
}
QProgressBar::chunk {
    background-color: #FAFAFA;
    border-radius: 3px;
}
"""

LIGHT_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #FAFAFA;
    color: #0A0A0A;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}
QFrame#Card {
    background-color: #FFFFFF;
    border: 1px solid #E5E5E5;
    border-radius: 8px;
}
QLabel#SectionTitle {
    color: #737373;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 1.4px;
    background: transparent;
}
QLabel#Wordmark {
    color: #0A0A0A;
    font-size: 20px;
    font-weight: 700;
    letter-spacing: 5px;
    background: transparent;
}
QLabel#Tagline {
    color: #737373;
    font-size: 12px;
    background: transparent;
}
QLabel#Muted {
    color: #525252;
    background: transparent;
}
QLineEdit, QComboBox, QSpinBox, QListWidget, QTextEdit {
    background-color: #FAFAFA;
    color: #0A0A0A;
    border: 1px solid #D4D4D4;
    border-radius: 6px;
    padding: 6px 10px;
    selection-background-color: #0A0A0A;
    selection-color: #FAFAFA;
}
QListWidget, QTextEdit {
    font-family: "Cascadia Mono", "Consolas", monospace;
    font-size: 12px;
}
QPushButton {
    background-color: #F5F5F5;
    color: #0A0A0A;
    border: 1px solid #D4D4D4;
    border-radius: 6px;
    padding: 7px 14px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #E5E5E5;
}
QPushButton#PrimaryBtn {
    background-color: #0A0A0A;
    color: #FAFAFA;
    border: 1px solid #0A0A0A;
    font-weight: 700;
    letter-spacing: 1.5px;
    padding: 10px 20px;
}
QPushButton#PrimaryBtn:hover {
    background-color: #262626;
}
QPushButton#PrimaryBtn:disabled {
    background-color: #E5E5E5;
    color: #A3A3A3;
    border-color: #E5E5E5;
}
QCheckBox {
    spacing: 8px;
    color: #262626;
    background: transparent;
}
QCheckBox::indicator {
    width: 15px;
    height: 15px;
    border: 1px solid #A3A3A3;
    border-radius: 3px;
    background: #FFFFFF;
}
QCheckBox::indicator:checked {
    background: #0A0A0A;
    border-color: #0A0A0A;
}
QSlider::groove:horizontal {
    height: 4px;
    background: #E5E5E5;
    border-radius: 2px;
}
QSlider::handle:horizontal {
    background: #0A0A0A;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
}
QProgressBar {
    background-color: #F5F5F5;
    border: 1px solid #E5E5E5;
    border-radius: 4px;
    height: 8px;
    text-align: center;
}
QProgressBar::chunk {
    background-color: #0A0A0A;
    border-radius: 3px;
}
"""


class ConvertWorker(QThread):
    """Background worker to keep the GUI responsive during batch conversions."""

    progress = Signal(int, int, object)
    finished_batch = Signal(list)

    def __init__(
        self,
        files: list[Path],
        output_dir: Path | None,
        options: ConvertOptions,
    ) -> None:
        super().__init__()
        self._files = files
        self._output_dir = output_dir
        self._options = options

    def run(self) -> None:
        results = convert_batch(
            self._files,
            self._output_dir,
            self._options,
            on_progress=lambda i, n, r: self.progress.emit(i, n, r),
        )
        self.finished_batch.emit(results)


class FormaWindow(QMainWindow):
    """Main FORMA desktop window."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("FORMA — Universal Image Converter")
        self.setMinimumSize(820, 720)
        self.setAcceptDrops(True)

        ico_path = ASSETS_DIR / "forma.ico"
        if ico_path.exists():
            self.setWindowIcon(QIcon(str(ico_path)))

        self._dark_mode = True
        self._queued_files: list[Path] = []
        self._worker: ConvertWorker | None = None

        self._build_ui()
        self._apply_theme()

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        main = QVBoxLayout(root)
        main.setContentsMargins(20, 18, 20, 18)
        main.setSpacing(14)

        # ── Header ──────────────────────────────────────────────
        header = QHBoxLayout()
        svg_logo = ASSETS_DIR / "forma-logo.svg"
        if svg_logo.exists():
            logo = QSvgWidget(str(svg_logo))
            logo.setFixedSize(40, 40)
            header.addWidget(logo)

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        wordmark = QLabel("FORMA")
        wordmark.setObjectName("Wordmark")
        tagline = QLabel("Universal image conversion, stripped to essentials.")
        tagline.setObjectName("Tagline")
        title_col.addWidget(wordmark)
        title_col.addWidget(tagline)
        header.addLayout(title_col)
        header.addStretch()

        self.theme_btn = QPushButton("Light Mode")
        self.theme_btn.clicked.connect(self._toggle_theme)
        header.addWidget(self.theme_btn)
        main.addLayout(header)

        # ── Input Location Card ─────────────────────────────────
        in_card = QFrame()
        in_card.setObjectName("Card")
        in_lay = QVBoxLayout(in_card)
        in_lay.setContentsMargins(14, 12, 14, 12)
        in_lay.setSpacing(8)

        in_top = QHBoxLayout()
        in_title = QLabel("INPUT LOCATION")
        in_title.setObjectName("SectionTitle")
        in_top.addWidget(in_title)
        in_top.addStretch()
        self.count_label = QLabel("0 files queued  ·  Drag & drop supported")
        self.count_label.setObjectName("Muted")
        in_top.addWidget(self.count_label)
        in_lay.addLayout(in_top)

        in_btns = QHBoxLayout()
        self.add_files_btn = QPushButton("Select Files...")
        self.add_files_btn.clicked.connect(self._select_files)
        self.add_folder_btn = QPushButton("Select Input Folder...")
        self.add_folder_btn.clicked.connect(self._select_input_folder)
        self.recursive_chk = QCheckBox("Include subfolders")
        self.clear_btn = QPushButton("Clear")
        self.clear_btn.clicked.connect(self._clear_files)

        in_btns.addWidget(self.add_files_btn)
        in_btns.addWidget(self.add_folder_btn)
        in_btns.addWidget(self.recursive_chk)
        in_btns.addStretch()
        in_btns.addWidget(self.clear_btn)
        in_lay.addLayout(in_btns)

        self.file_list = QListWidget()
        self.file_list.setMinimumHeight(110)
        in_lay.addWidget(self.file_list)
        main.addWidget(in_card)

        # ── Output Location Card ────────────────────────────────
        out_card = QFrame()
        out_card.setObjectName("Card")
        out_lay = QVBoxLayout(out_card)
        out_lay.setContentsMargins(14, 12, 14, 12)
        out_lay.setSpacing(8)

        out_top = QHBoxLayout()
        out_title = QLabel("OUTPUT LOCATION")
        out_title.setObjectName("SectionTitle")
        out_top.addWidget(out_title)
        out_top.addStretch()
        self.same_dir_chk = QCheckBox("Save next to source file (same folder)")
        self.same_dir_chk.toggled.connect(self._on_same_dir_toggled)
        out_top.addWidget(self.same_dir_chk)
        out_lay.addLayout(out_top)

        out_row = QHBoxLayout()
        self.output_edit = QLineEdit()
        self.output_edit.setPlaceholderText("Choose an output folder...")
        self.output_edit.setText(str(Path.home() / "Pictures" / "FORMA_Output"))
        self.browse_out_btn = QPushButton("Browse Output...")
        self.browse_out_btn.clicked.connect(self._select_output_folder)
        out_row.addWidget(self.output_edit)
        out_row.addWidget(self.browse_out_btn)
        out_lay.addLayout(out_row)
        main.addWidget(out_card)

        # ── Conversion Settings Card ────────────────────────────
        cfg_card = QFrame()
        cfg_card.setObjectName("Card")
        cfg_lay = QVBoxLayout(cfg_card)
        cfg_lay.setContentsMargins(14, 12, 14, 12)
        cfg_lay.setSpacing(10)

        cfg_title = QLabel("CONVERSION SETTINGS")
        cfg_title.setObjectName("SectionTitle")
        cfg_lay.addWidget(cfg_title)

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)

        # Row 0: Target Format & Quality
        grid.addWidget(QLabel("Target Format"), 0, 0)
        self.format_combo = QComboBox()
        self.format_combo.addItems(list(SUPPORTED_OUTPUT_FORMATS))
        self.format_combo.currentTextChanged.connect(self._on_format_changed)
        grid.addWidget(self.format_combo, 0, 1)

        grid.addWidget(QLabel("Quality"), 0, 2)
        q_box = QHBoxLayout()
        self.quality_slider = QSlider(Qt.Horizontal)
        self.quality_slider.setRange(10, 100)
        self.quality_slider.setValue(90)
        self.quality_val = QLabel("90")
        self.quality_val.setFixedWidth(28)
        self.quality_slider.valueChanged.connect(
            lambda v: self.quality_val.setText(str(v))
        )
        q_box.addWidget(self.quality_slider)
        q_box.addWidget(self.quality_val)
        grid.addLayout(q_box, 0, 3)

        # Row 1: Max Dimension & Conflict Policy
        grid.addWidget(QLabel("Max Dimension (px)"), 1, 0)
        self.max_dim_spin = QSpinBox()
        self.max_dim_spin.setRange(0, 16384)
        self.max_dim_spin.setSpecialValueText("Original")
        self.max_dim_spin.setValue(0)
        grid.addWidget(self.max_dim_spin, 1, 1)

        grid.addWidget(QLabel("On Conflict"), 1, 2)
        self.conflict_combo = QComboBox()
        self.conflict_combo.addItems(["Auto-rename", "Overwrite", "Skip"])
        grid.addWidget(self.conflict_combo, 1, 3)

        # Row 2: SVG Options & Animation
        grid.addWidget(QLabel("SVG Output Mode"), 2, 0)
        self.svg_mode_combo = QComboBox()
        self.svg_mode_combo.addItems(["Embedded PNG (Exact)", "Monochrome Vector Trace"])
        grid.addWidget(self.svg_mode_combo, 2, 1)

        grid.addWidget(QLabel("SVG Input Scale"), 2, 2)
        self.svg_scale_combo = QComboBox()
        self.svg_scale_combo.addItems(["1x", "2x", "3x", "4x"])
        self.svg_scale_combo.setCurrentText("2x")
        grid.addWidget(self.svg_scale_combo, 2, 3)

        cfg_lay.addLayout(grid)

        self.anim_chk = QCheckBox("Preserve animation when converting GIF ↔ WebP")
        self.anim_chk.setChecked(True)
        cfg_lay.addWidget(self.anim_chk)

        main.addWidget(cfg_card)

        # ── Action & Log ────────────────────────────────────────
        action_row = QHBoxLayout()
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.convert_btn = QPushButton("CONVERT")
        self.convert_btn.setObjectName("PrimaryBtn")
        self.convert_btn.setMinimumWidth(160)
        self.convert_btn.clicked.connect(self._start_conversion)

        action_row.addWidget(self.progress_bar, stretch=1)
        action_row.addWidget(self.convert_btn)
        main.addLayout(action_row)

        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMaximumHeight(120)
        self.log_box.setPlaceholderText("Conversion output log...")
        main.addWidget(self.log_box)

        self._on_format_changed(self.format_combo.currentText())

    def _apply_theme(self) -> None:
        self.setStyleSheet(DARK_STYLESHEET if self._dark_mode else LIGHT_STYLESHEET)
        self.theme_btn.setText("Light Mode" if self._dark_mode else "Dark Mode")

    def _toggle_theme(self) -> None:
        self._dark_mode = not self._dark_mode
        self._apply_theme()

    def _on_same_dir_toggled(self, checked: bool) -> None:
        self.output_edit.setEnabled(not checked)
        self.browse_out_btn.setEnabled(not checked)

    def _on_format_changed(self, fmt: str) -> None:
        lossy = fmt in ("JPG", "WEBP", "AVIF")
        self.quality_slider.setEnabled(lossy)
        self.svg_mode_combo.setEnabled(fmt == "SVG")

    def _add_paths(self, paths: list[Path]) -> None:
        files = collect_input_files(paths, recursive=self.recursive_chk.isChecked())
        existing = {p.resolve() for p in self._queued_files}
        added = 0
        for f in files:
            if f.resolve() not in existing:
                existing.add(f.resolve())
                self._queued_files.append(f)
                self.file_list.addItem(str(f))
                added += 1
        self.count_label.setText(
            f"{len(self._queued_files)} file(s) queued  ·  Drag & drop supported"
        )
        if added == 0 and paths:
            self.log_box.append("[INFO] No new supported image files found.")

    def _select_files(self) -> None:
        ext_glob = " ".join(f"*{e}" for e in SUPPORTED_INPUT_EXTENSIONS)
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Select Input Images",
            "",
            f"Images ({ext_glob});;All Files (*.*)",
        )
        if files:
            self._add_paths([Path(f) for f in files])

    def _select_input_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Input Folder")
        if folder:
            self._add_paths([Path(folder)])

    def _select_output_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Output Folder")
        if folder:
            self.output_edit.setText(folder)

    def _clear_files(self) -> None:
        self._queued_files.clear()
        self.file_list.clear()
        self.count_label.setText("0 files queued  ·  Drag & drop supported")
        self.progress_bar.setValue(0)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        urls = event.mimeData().urls()
        paths = [Path(u.toLocalFile()) for u in urls if u.isLocalFile()]
        self._add_paths(paths)

    def _start_conversion(self) -> None:
        if not self._queued_files:
            QMessageBox.information(
                self, "FORMA", "Select at least one input image or folder first."
            )
            return

        output_dir: Path | None = None
        if not self.same_dir_chk.isChecked():
            out_text = self.output_edit.text().strip()
            if not out_text:
                QMessageBox.warning(
                    self, "FORMA", "Please choose an output folder or enable 'Same folder'."
                )
                return
            output_dir = Path(out_text)

        conflict_map = {
            "Auto-rename": "rename",
            "Overwrite": "overwrite",
            "Skip": "skip",
        }
        options = ConvertOptions(
            target_format=self.format_combo.currentText(),
            quality=self.quality_slider.value(),
            max_dimension=self.max_dim_spin.value() or None,
            preserve_animation=self.anim_chk.isChecked(),
            svg_mode="trace"
            if self.svg_mode_combo.currentIndex() == 1
            else "embed",
            svg_scale=float(self.svg_scale_combo.currentText().rstrip("x")),
            conflict_policy=conflict_map[self.conflict_combo.currentText()],
        )

        self.convert_btn.setEnabled(False)
        self.progress_bar.setRange(0, len(self._queued_files))
        self.progress_bar.setValue(0)
        self.log_box.clear()

        self._worker = ConvertWorker(list(self._queued_files), output_dir, options)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished_batch.connect(self._on_finished)
        self._worker.start()

    def _on_progress(self, current: int, total: int, result: ConvertResult) -> None:
        self.progress_bar.setValue(current)
        tag = result.status.upper()
        self.log_box.append(f"[{tag}] {result.source.name} — {result.message}")

    def _on_finished(self, results: list[ConvertResult]) -> None:
        self.convert_btn.setEnabled(True)
        ok = sum(1 for r in results if r.status == "ok")
        skipped = sum(1 for r in results if r.status == "skipped")
        err = sum(1 for r in results if r.status == "error")
        self.log_box.append(
            f"\nDone: {ok} converted, {skipped} skipped, {err} error(s)."
        )


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("FORMA")
    win = FormaWindow()
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
