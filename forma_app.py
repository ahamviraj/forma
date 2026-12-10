"""FORMA — Minimal Monochrome Desktop Image, PDF & Video Tool (PySide6)."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QIcon
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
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
    QTabWidget,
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
    merge_images_to_pdf,
)
from forma_doc import (
    SUPPORTED_DOC_INPUT_EXTENSIONS,
    SUPPORTED_DOC_OUTPUT_FORMATS,
    DocConvertOptions,
    DocConvertResult,
    collect_doc_files,
    convert_doc_batch,
    merge_images_to_doc,
)
from forma_video import (
    SUPPORTED_VIDEO_EXTENSIONS,
    VIDEO_PRESETS,
    VideoCompressOptions,
    VideoCompressResult,
    collect_video_files,
    compress_video_batch,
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
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QListWidget, QTextEdit {
    background-color: #0A0A0A;
    color: #FAFAFA;
    border: 1px solid #262626;
    border-radius: 6px;
    padding: 6px 10px;
    selection-background-color: #FAFAFA;
    selection-color: #0A0A0A;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QListWidget:focus {
    border: 1px solid #525252;
}
QTabWidget::pane {
    border: none;
    background: transparent;
}
QTabBar::tab {
    background-color: #141414;
    color: #737373;
    border: 1px solid #262626;
    border-radius: 6px;
    padding: 7px 18px;
    margin-right: 6px;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 1.2px;
}
QTabBar::tab:selected {
    background-color: #FAFAFA;
    color: #0A0A0A;
    border-color: #FAFAFA;
}
QTabBar::tab:hover:!selected {
    color: #FAFAFA;
    border-color: #404040;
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
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QListWidget, QTextEdit {
    background-color: #FAFAFA;
    color: #0A0A0A;
    border: 1px solid #D4D4D4;
    border-radius: 6px;
    padding: 6px 10px;
    selection-background-color: #0A0A0A;
    selection-color: #FAFAFA;
}
QTabWidget::pane {
    border: none;
    background: transparent;
}
QTabBar::tab {
    background-color: #F5F5F5;
    color: #737373;
    border: 1px solid #D4D4D4;
    border-radius: 6px;
    padding: 7px 18px;
    margin-right: 6px;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 1.2px;
}
QTabBar::tab:selected {
    background-color: #0A0A0A;
    color: #FAFAFA;
    border-color: #0A0A0A;
}
QTabBar::tab:hover:!selected {
    color: #0A0A0A;
    border-color: #A3A3A3;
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
        merge_pdf: bool = False,
    ) -> None:
        super().__init__()
        self._files = files
        self._output_dir = output_dir
        self._options = options
        self._merge_pdf = merge_pdf

    def run(self) -> None:
        if self._merge_pdf and self._options.target_format.upper() == "PDF":
            res = merge_images_to_pdf(self._files, self._output_dir, self._options)
            self.progress.emit(1, 1, res)
            self.finished_batch.emit([res])
            return

        results = convert_batch(
            self._files,
            self._output_dir,
            self._options,
            on_progress=lambda i, n, r: self.progress.emit(i, n, r),
        )
        self.finished_batch.emit(results)


class DocConvertWorker(QThread):
    """Background worker for DOCX/DOC/PDF/Image document conversions."""

    progress = Signal(int, int, object)
    finished_batch = Signal(list)

    def __init__(
        self,
        files: list[Path],
        output_dir: Path | None,
        options: DocConvertOptions,
        merge_images: bool = False,
    ) -> None:
        super().__init__()
        self._files = files
        self._output_dir = output_dir
        self._options = options
        self._merge_images = merge_images

    def run(self) -> None:
        if self._merge_images and self._options.target_format.upper() in ("DOCX", "DOC"):
            res = merge_images_to_doc(self._files, self._output_dir, self._options)
            self.progress.emit(1, 1, res)
            self.finished_batch.emit([res])
            return

        results = convert_doc_batch(
            self._files,
            self._output_dir,
            self._options,
            on_progress=lambda i, n, r: self.progress.emit(i, n, r),
        )
        self.finished_batch.emit(results)


class VideoCompressWorker(QThread):
    """Background worker for 2-pass FFmpeg video compression."""

    file_progress = Signal(int, int, int, str)
    file_done = Signal(int, int, object)
    finished_batch = Signal(list)

    def __init__(
        self,
        files: list[Path],
        output_dir: Path | None,
        options: VideoCompressOptions,
    ) -> None:
        super().__init__()
        self._files = files
        self._output_dir = output_dir
        self._options = options

    def run(self) -> None:
        results = compress_video_batch(
            self._files,
            self._output_dir,
            self._options,
            on_file_progress=lambda i, n, pct, msg: self.file_progress.emit(i, n, pct, msg),
            on_file_done=lambda i, n, r: self.file_done.emit(i, n, r),
        )
        self.finished_batch.emit(results)


class FormaWindow(QMainWindow):
    """Main FORMA desktop window."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("FORMA — Universal Image Converter")
        self.setMinimumSize(840, 760)
        self.setAcceptDrops(True)

        ico_path = ASSETS_DIR / "forma.ico"
        if ico_path.exists():
            self.setWindowIcon(QIcon(str(ico_path)))

        self._dark_mode = True
        self._queued_files: list[Path] = []
        self._queued_docs: list[Path] = []
        self._queued_videos: list[Path] = []
        self._worker: ConvertWorker | None = None
        self._doc_worker: DocConvertWorker | None = None
        self._video_worker: VideoCompressWorker | None = None

        self._build_ui()
        self._apply_theme()

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        main = QVBoxLayout(root)
        main.setContentsMargins(20, 18, 20, 18)
        main.setSpacing(12)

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
        tagline = QLabel("Image, PDF & video processing, stripped to essentials.")
        tagline.setObjectName("Tagline")
        title_col.addWidget(wordmark)
        title_col.addWidget(tagline)
        header.addLayout(title_col)
        header.addStretch()

        self.theme_btn = QPushButton("Light Mode")
        self.theme_btn.clicked.connect(self._toggle_theme)
        header.addWidget(self.theme_btn)
        main.addLayout(header)

        # ── Mode Tabs ───────────────────────────────────────────
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_image_tab(), "IMAGE & PDF")
        self.tabs.addTab(self._build_doc_tab(), "DOCUMENTS")
        self.tabs.addTab(self._build_video_tab(), "VIDEO COMPRESSOR")
        main.addWidget(self.tabs, stretch=1)

    def _build_image_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(12)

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
        self.file_list.setMinimumHeight(105)
        in_lay.addWidget(self.file_list)
        lay.addWidget(in_card)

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
        lay.addWidget(out_card)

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

        # Row 2: SVG Options & Scale
        grid.addWidget(QLabel("SVG Output Mode"), 2, 0)
        self.svg_mode_combo = QComboBox()
        self.svg_mode_combo.addItems(["Embedded PNG (Exact)", "Monochrome Vector Trace"])
        grid.addWidget(self.svg_mode_combo, 2, 1)

        grid.addWidget(QLabel("SVG / PDF Input Scale"), 2, 2)
        self.svg_scale_combo = QComboBox()
        self.svg_scale_combo.addItems(["1x", "2x", "3x", "4x"])
        self.svg_scale_combo.setCurrentText("2x")
        grid.addWidget(self.svg_scale_combo, 2, 3)

        cfg_lay.addLayout(grid)

        chk_row = QHBoxLayout()
        self.anim_chk = QCheckBox("Preserve animation (GIF ↔ WebP)")
        self.anim_chk.setChecked(True)
        self.merge_pdf_chk = QCheckBox("Merge queued images into one multi-page PDF")
        self.merge_pdf_chk.setChecked(False)
        chk_row.addWidget(self.anim_chk)
        chk_row.addSpacing(16)
        chk_row.addWidget(self.merge_pdf_chk)
        chk_row.addStretch()
        cfg_lay.addLayout(chk_row)

        lay.addWidget(cfg_card)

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
        lay.addLayout(action_row)

        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMaximumHeight(115)
        self.log_box.setPlaceholderText("Conversion output log...")
        lay.addWidget(self.log_box)

        self._on_format_changed(self.format_combo.currentText())
        return tab

    def _build_doc_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(12)

        # ── Document Input Card ─────────────────────────────────
        in_card = QFrame()
        in_card.setObjectName("Card")
        in_lay = QVBoxLayout(in_card)
        in_lay.setContentsMargins(14, 12, 14, 12)
        in_lay.setSpacing(8)

        in_top = QHBoxLayout()
        in_title = QLabel("DOCUMENT / IMAGE INPUT")
        in_title.setObjectName("SectionTitle")
        in_top.addWidget(in_title)
        in_top.addStretch()
        self.doc_count_label = QLabel("0 files queued  ·  Drag & drop supported")
        self.doc_count_label.setObjectName("Muted")
        in_top.addWidget(self.doc_count_label)
        in_lay.addLayout(in_top)

        in_btns = QHBoxLayout()
        self.add_docs_btn = QPushButton("Select Files...")
        self.add_docs_btn.clicked.connect(self._select_docs)
        self.add_doc_folder_btn = QPushButton("Select Input Folder...")
        self.add_doc_folder_btn.clicked.connect(self._select_doc_folder)
        self.doc_recursive_chk = QCheckBox("Include subfolders")
        self.doc_clear_btn = QPushButton("Clear")
        self.doc_clear_btn.clicked.connect(self._clear_docs)

        in_btns.addWidget(self.add_docs_btn)
        in_btns.addWidget(self.add_doc_folder_btn)
        in_btns.addWidget(self.doc_recursive_chk)
        in_btns.addStretch()
        in_btns.addWidget(self.doc_clear_btn)
        in_lay.addLayout(in_btns)

        self.doc_list = QListWidget()
        self.doc_list.setMinimumHeight(105)
        in_lay.addWidget(self.doc_list)
        lay.addWidget(in_card)

        # ── Document Output Card ────────────────────────────────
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
        self.doc_same_dir_chk = QCheckBox("Save next to source file (same folder)")
        self.doc_same_dir_chk.toggled.connect(self._on_doc_same_dir_toggled)
        out_top.addWidget(self.doc_same_dir_chk)
        out_lay.addLayout(out_top)

        out_row = QHBoxLayout()
        self.doc_output_edit = QLineEdit()
        self.doc_output_edit.setPlaceholderText("Choose an output folder...")
        self.doc_output_edit.setText(str(Path.home() / "Documents" / "FORMA_Docs"))
        self.doc_browse_out_btn = QPushButton("Browse Output...")
        self.doc_browse_out_btn.clicked.connect(self._select_doc_output_folder)
        out_row.addWidget(self.doc_output_edit)
        out_row.addWidget(self.doc_browse_out_btn)
        out_lay.addLayout(out_row)
        lay.addWidget(out_card)

        # ── Document Conversion Settings Card ───────────────────
        cfg_card = QFrame()
        cfg_card.setObjectName("Card")
        cfg_lay = QVBoxLayout(cfg_card)
        cfg_lay.setContentsMargins(14, 12, 14, 12)
        cfg_lay.setSpacing(10)

        cfg_title = QLabel("DOCUMENT CONVERSION SETTINGS (DOCX ↔ PDF / DOC / IMAGE)")
        cfg_title.setObjectName("SectionTitle")
        cfg_lay.addWidget(cfg_title)

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)

        grid.addWidget(QLabel("Target Format"), 0, 0)
        self.doc_format_combo = QComboBox()
        self.doc_format_combo.addItems(list(SUPPORTED_DOC_OUTPUT_FORMATS))
        self.doc_format_combo.currentTextChanged.connect(self._on_doc_format_changed)
        grid.addWidget(self.doc_format_combo, 0, 1)

        grid.addWidget(QLabel("Image Quality"), 0, 2)
        dq_box = QHBoxLayout()
        self.doc_quality_slider = QSlider(Qt.Horizontal)
        self.doc_quality_slider.setRange(10, 100)
        self.doc_quality_slider.setValue(90)
        self.doc_quality_val = QLabel("90")
        self.doc_quality_val.setFixedWidth(28)
        self.doc_quality_slider.valueChanged.connect(
            lambda v: self.doc_quality_val.setText(str(v))
        )
        dq_box.addWidget(self.doc_quality_slider)
        dq_box.addWidget(self.doc_quality_val)
        grid.addLayout(dq_box, 0, 3)

        grid.addWidget(QLabel("PDF → Word Mode"), 1, 0)
        self.pdf_to_doc_combo = QComboBox()
        self.pdf_to_doc_combo.addItems([
            "Auto (Text or Page Images)",
            "Text Only",
            "Page Images (Exact Visual)",
        ])
        grid.addWidget(self.pdf_to_doc_combo, 1, 1)

        grid.addWidget(QLabel("Page / Image Scale"), 1, 2)
        self.doc_scale_combo = QComboBox()
        self.doc_scale_combo.addItems(["1x", "2x", "3x", "4x"])
        self.doc_scale_combo.setCurrentText("2x")
        grid.addWidget(self.doc_scale_combo, 1, 3)

        grid.addWidget(QLabel("On Conflict"), 2, 0)
        self.doc_conflict_combo = QComboBox()
        self.doc_conflict_combo.addItems(["Auto-rename", "Overwrite", "Skip"])
        grid.addWidget(self.doc_conflict_combo, 2, 1)

        self.merge_doc_chk = QCheckBox("Merge queued images into one DOCX / DOC")
        self.merge_doc_chk.setChecked(False)
        grid.addWidget(self.merge_doc_chk, 2, 2, 1, 2)

        cfg_lay.addLayout(grid)
        lay.addWidget(cfg_card)

        # ── Action & Log ────────────────────────────────────────
        action_row = QHBoxLayout()
        self.doc_progress_bar = QProgressBar()
        self.doc_progress_bar.setValue(0)
        self.doc_progress_bar.setTextVisible(False)
        self.doc_convert_btn = QPushButton("CONVERT")
        self.doc_convert_btn.setObjectName("PrimaryBtn")
        self.doc_convert_btn.setMinimumWidth(160)
        self.doc_convert_btn.clicked.connect(self._start_doc_conversion)

        action_row.addWidget(self.doc_progress_bar, stretch=1)
        action_row.addWidget(self.doc_convert_btn)
        lay.addLayout(action_row)

        self.doc_log_box = QTextEdit()
        self.doc_log_box.setReadOnly(True)
        self.doc_log_box.setMaximumHeight(115)
        self.doc_log_box.setPlaceholderText("Document conversion output log...")
        lay.addWidget(self.doc_log_box)

        self._on_doc_format_changed(self.doc_format_combo.currentText())
        return tab

    def _build_video_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(12)

        # ── Video Input Card ────────────────────────────────────
        in_card = QFrame()
        in_card.setObjectName("Card")
        in_lay = QVBoxLayout(in_card)
        in_lay.setContentsMargins(14, 12, 14, 12)
        in_lay.setSpacing(8)

        in_top = QHBoxLayout()
        in_title = QLabel("VIDEO INPUT")
        in_title.setObjectName("SectionTitle")
        in_top.addWidget(in_title)
        in_top.addStretch()
        self.vid_count_label = QLabel("0 videos queued  ·  Drag & drop supported")
        self.vid_count_label.setObjectName("Muted")
        in_top.addWidget(self.vid_count_label)
        in_lay.addLayout(in_top)

        in_btns = QHBoxLayout()
        self.add_vid_btn = QPushButton("Select Videos...")
        self.add_vid_btn.clicked.connect(self._select_videos)
        self.add_vid_folder_btn = QPushButton("Select Input Folder...")
        self.add_vid_folder_btn.clicked.connect(self._select_video_folder)
        self.vid_recursive_chk = QCheckBox("Include subfolders")
        self.vid_clear_btn = QPushButton("Clear")
        self.vid_clear_btn.clicked.connect(self._clear_videos)

        in_btns.addWidget(self.add_vid_btn)
        in_btns.addWidget(self.add_vid_folder_btn)
        in_btns.addWidget(self.vid_recursive_chk)
        in_btns.addStretch()
        in_btns.addWidget(self.vid_clear_btn)
        in_lay.addLayout(in_btns)

        self.video_list = QListWidget()
        self.video_list.setMinimumHeight(105)
        in_lay.addWidget(self.video_list)
        lay.addWidget(in_card)

        # ── Video Output Card ───────────────────────────────────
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
        self.vid_same_dir_chk = QCheckBox("Save next to source file (same folder)")
        self.vid_same_dir_chk.toggled.connect(self._on_vid_same_dir_toggled)
        out_top.addWidget(self.vid_same_dir_chk)
        out_lay.addLayout(out_top)

        out_row = QHBoxLayout()
        self.vid_output_edit = QLineEdit()
        self.vid_output_edit.setPlaceholderText("Choose an output folder...")
        self.vid_output_edit.setText(str(Path.home() / "Videos" / "FORMA_Compressed"))
        self.vid_browse_out_btn = QPushButton("Browse Output...")
        self.vid_browse_out_btn.clicked.connect(self._select_vid_output_folder)
        out_row.addWidget(self.vid_output_edit)
        out_row.addWidget(self.vid_browse_out_btn)
        out_lay.addLayout(out_row)
        lay.addWidget(out_card)

        # ── Compression Settings Card ───────────────────────────
        cfg_card = QFrame()
        cfg_card.setObjectName("Card")
        cfg_lay = QVBoxLayout(cfg_card)
        cfg_lay.setContentsMargins(14, 12, 14, 12)
        cfg_lay.setSpacing(10)

        cfg_title = QLabel("2-PASS FFMPEG COMPRESSION SETTINGS")
        cfg_title.setObjectName("SectionTitle")
        cfg_lay.addWidget(cfg_title)

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)

        grid.addWidget(QLabel("Target Size (MB)"), 0, 0)
        self.vid_target_mb_spin = QDoubleSpinBox()
        self.vid_target_mb_spin.setRange(0.5, 10000.0)
        self.vid_target_mb_spin.setDecimals(1)
        self.vid_target_mb_spin.setSingleStep(1.0)
        self.vid_target_mb_spin.setValue(25.0)
        self.vid_target_mb_spin.setSuffix(" MB")
        grid.addWidget(self.vid_target_mb_spin, 0, 1)

        grid.addWidget(QLabel("Video Codec"), 0, 2)
        self.vid_codec_combo = QComboBox()
        self.vid_codec_combo.addItems([
            "H.264 (Best Compatibility)",
            "H.265 / HEVC (Smaller / Higher Quality)",
        ])
        grid.addWidget(self.vid_codec_combo, 0, 3)

        grid.addWidget(QLabel("Encoding Preset"), 1, 0)
        self.vid_preset_combo = QComboBox()
        self.vid_preset_combo.addItems(list(VIDEO_PRESETS))
        self.vid_preset_combo.setCurrentText("slow")
        grid.addWidget(self.vid_preset_combo, 1, 1)

        grid.addWidget(QLabel("Max Height"), 1, 2)
        self.vid_height_combo = QComboBox()
        self.vid_height_combo.addItems([
            "Original",
            "2160p (4K)",
            "1440p",
            "1080p",
            "720p",
            "480p",
            "360p",
        ])
        grid.addWidget(self.vid_height_combo, 1, 3)

        grid.addWidget(QLabel("On Conflict"), 2, 0)
        self.vid_conflict_combo = QComboBox()
        self.vid_conflict_combo.addItems(["Auto-rename", "Overwrite", "Skip"])
        grid.addWidget(self.vid_conflict_combo, 2, 1)

        note_lbl = QLabel("Outputs MP4 (+faststart) using 2-pass bitrate targeting.")
        note_lbl.setObjectName("Muted")
        grid.addWidget(note_lbl, 2, 2, 1, 2)

        cfg_lay.addLayout(grid)
        lay.addWidget(cfg_card)

        # ── Action & Log ────────────────────────────────────────
        action_row = QHBoxLayout()
        self.vid_progress_bar = QProgressBar()
        self.vid_progress_bar.setRange(0, 100)
        self.vid_progress_bar.setValue(0)
        self.vid_progress_bar.setTextVisible(False)
        self.compress_btn = QPushButton("COMPRESS")
        self.compress_btn.setObjectName("PrimaryBtn")
        self.compress_btn.setMinimumWidth(160)
        self.compress_btn.clicked.connect(self._start_video_compression)

        action_row.addWidget(self.vid_progress_bar, stretch=1)
        action_row.addWidget(self.compress_btn)
        lay.addLayout(action_row)

        self.vid_log_box = QTextEdit()
        self.vid_log_box.setReadOnly(True)
        self.vid_log_box.setMaximumHeight(115)
        self.vid_log_box.setPlaceholderText("Video compression output log...")
        lay.addWidget(self.vid_log_box)

        return tab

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
        self.merge_pdf_chk.setEnabled(fmt == "PDF")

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
            self.log_box.append("[INFO] No new supported image or PDF files found.")

    def _select_files(self) -> None:
        ext_glob = " ".join(f"*{e}" for e in SUPPORTED_INPUT_EXTENSIONS)
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Select Input Images or PDFs",
            "",
            f"Images & PDF ({ext_glob});;All Files (*.*)",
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
        idx = self.tabs.currentIndex()
        if idx == 1:
            self._add_doc_paths(paths)
        elif idx == 2:
            self._add_video_paths(paths)
        else:
            self._add_paths(paths)

    def _start_conversion(self) -> None:
        if not self._queued_files:
            QMessageBox.information(
                self, "FORMA", "Select at least one input image, PDF, or folder first."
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
        scale = float(self.svg_scale_combo.currentText().rstrip("x"))
        target_fmt = self.format_combo.currentText()
        merge_pdf = target_fmt == "PDF" and self.merge_pdf_chk.isChecked()
        options = ConvertOptions(
            target_format=target_fmt,
            quality=self.quality_slider.value(),
            max_dimension=self.max_dim_spin.value() or None,
            preserve_animation=self.anim_chk.isChecked(),
            svg_mode="trace"
            if self.svg_mode_combo.currentIndex() == 1
            else "embed",
            svg_scale=scale,
            pdf_scale=scale,
            conflict_policy=conflict_map[self.conflict_combo.currentText()],
        )

        self.convert_btn.setEnabled(False)
        self.progress_bar.setRange(0, 1 if merge_pdf else len(self._queued_files))
        self.progress_bar.setValue(0)
        self.log_box.clear()

        self._worker = ConvertWorker(
            list(self._queued_files),
            output_dir,
            options,
            merge_pdf=merge_pdf,
        )
        self._worker.progress.connect(self._on_progress)
        self._worker.finished_batch.connect(self._on_finished)
        self._worker.start()

    # ── Document Converter Handlers ─────────────────────────────
    def _on_doc_same_dir_toggled(self, checked: bool) -> None:
        self.doc_output_edit.setEnabled(not checked)
        self.doc_browse_out_btn.setEnabled(not checked)

    def _on_doc_format_changed(self, fmt: str) -> None:
        self.doc_quality_slider.setEnabled(fmt in ("JPG", "WEBP"))
        is_word = fmt in ("DOCX", "DOC")
        self.pdf_to_doc_combo.setEnabled(is_word)
        self.merge_doc_chk.setEnabled(is_word)

    def _add_doc_paths(self, paths: list[Path]) -> None:
        files = collect_doc_files(paths, recursive=self.doc_recursive_chk.isChecked())
        existing = {p.resolve() for p in self._queued_docs}
        added = 0
        for f in files:
            if f.resolve() not in existing:
                existing.add(f.resolve())
                self._queued_docs.append(f)
                self.doc_list.addItem(str(f))
                added += 1
        self.doc_count_label.setText(
            f"{len(self._queued_docs)} file(s) queued  ·  Drag & drop supported"
        )
        if added == 0 and paths:
            self.doc_log_box.append("[INFO] No new supported document or image files found.")

    def _select_docs(self) -> None:
        ext_glob = " ".join(f"*{e}" for e in SUPPORTED_DOC_INPUT_EXTENSIONS)
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Select Documents or Images",
            "",
            f"Documents & Images ({ext_glob});;All Files (*.*)",
        )
        if files:
            self._add_doc_paths([Path(f) for f in files])

    def _select_doc_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Input Folder")
        if folder:
            self._add_doc_paths([Path(folder)])

    def _select_doc_output_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Output Folder")
        if folder:
            self.doc_output_edit.setText(folder)

    def _clear_docs(self) -> None:
        self._queued_docs.clear()
        self.doc_list.clear()
        self.doc_count_label.setText("0 files queued  ·  Drag & drop supported")
        self.doc_progress_bar.setValue(0)

    def _start_doc_conversion(self) -> None:
        if not self._queued_docs:
            QMessageBox.information(
                self, "FORMA", "Select at least one DOCX, DOC, PDF, or image file first."
            )
            return

        output_dir: Path | None = None
        if not self.doc_same_dir_chk.isChecked():
            out_text = self.doc_output_edit.text().strip()
            if not out_text:
                QMessageBox.warning(
                    self, "FORMA", "Please choose an output folder or enable 'Same folder'."
                )
                return
            output_dir = Path(out_text)

        mode_map = {0: "auto", 1: "text", 2: "images"}
        conflict_map = {
            "Auto-rename": "rename",
            "Overwrite": "overwrite",
            "Skip": "skip",
        }
        target_fmt = self.doc_format_combo.currentText()
        merge_images = target_fmt in ("DOCX", "DOC") and self.merge_doc_chk.isChecked()
        options = DocConvertOptions(
            target_format=target_fmt,
            pdf_to_doc_mode=mode_map[self.pdf_to_doc_combo.currentIndex()],
            page_scale=float(self.doc_scale_combo.currentText().rstrip("x")),
            quality=self.doc_quality_slider.value(),
            conflict_policy=conflict_map[self.doc_conflict_combo.currentText()],
        )

        self.doc_convert_btn.setEnabled(False)
        self.doc_progress_bar.setRange(0, 1 if merge_images else len(self._queued_docs))
        self.doc_progress_bar.setValue(0)
        self.doc_log_box.clear()

        self._doc_worker = DocConvertWorker(
            list(self._queued_docs),
            output_dir,
            options,
            merge_images=merge_images,
        )
        self._doc_worker.progress.connect(self._on_doc_progress)
        self._doc_worker.finished_batch.connect(self._on_doc_finished)
        self._doc_worker.start()

    def _on_doc_progress(self, current: int, total: int, result: DocConvertResult) -> None:
        self.doc_progress_bar.setValue(current)
        tag = result.status.upper()
        self.doc_log_box.append(f"[{tag}] {result.source.name} — {result.message}")

    def _on_doc_finished(self, results: list[DocConvertResult]) -> None:
        self.doc_convert_btn.setEnabled(True)
        ok = sum(1 for r in results if r.status == "ok")
        skipped = sum(1 for r in results if r.status == "skipped")
        err = sum(1 for r in results if r.status == "error")
        self.doc_log_box.append(
            f"\nDone: {ok} converted, {skipped} skipped, {err} error(s)."
        )

    # ── Video Compressor Handlers ───────────────────────────────
    def _on_vid_same_dir_toggled(self, checked: bool) -> None:
        self.vid_output_edit.setEnabled(not checked)
        self.vid_browse_out_btn.setEnabled(not checked)

    def _add_video_paths(self, paths: list[Path]) -> None:
        files = collect_video_files(paths, recursive=self.vid_recursive_chk.isChecked())
        existing = {p.resolve() for p in self._queued_videos}
        added = 0
        for f in files:
            if f.resolve() not in existing:
                existing.add(f.resolve())
                self._queued_videos.append(f)
                self.video_list.addItem(str(f))
                added += 1
        self.vid_count_label.setText(
            f"{len(self._queued_videos)} video(s) queued  ·  Drag & drop supported"
        )
        if added == 0 and paths:
            self.vid_log_box.append("[INFO] No new supported video files found.")

    def _select_videos(self) -> None:
        ext_glob = " ".join(f"*{e}" for e in SUPPORTED_VIDEO_EXTENSIONS)
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Select Input Videos",
            "",
            f"Videos ({ext_glob});;All Files (*.*)",
        )
        if files:
            self._add_video_paths([Path(f) for f in files])

    def _select_video_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Video Folder")
        if folder:
            self._add_video_paths([Path(folder)])

    def _select_vid_output_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Select Output Folder")
        if folder:
            self.vid_output_edit.setText(folder)

    def _clear_videos(self) -> None:
        self._queued_videos.clear()
        self.video_list.clear()
        self.vid_count_label.setText("0 videos queued  ·  Drag & drop supported")
        self.vid_progress_bar.setValue(0)

    def _start_video_compression(self) -> None:
        if not self._queued_videos:
            QMessageBox.information(
                self, "FORMA", "Select at least one input video or folder first."
            )
            return

        output_dir: Path | None = None
        if not self.vid_same_dir_chk.isChecked():
            out_text = self.vid_output_edit.text().strip()
            if not out_text:
                QMessageBox.warning(
                    self, "FORMA", "Please choose an output folder or enable 'Same folder'."
                )
                return
            output_dir = Path(out_text)

        height_map = {
            "Original": None,
            "2160p (4K)": 2160,
            "1440p": 1440,
            "1080p": 1080,
            "720p": 720,
            "480p": 480,
            "360p": 360,
        }
        conflict_map = {
            "Auto-rename": "rename",
            "Overwrite": "overwrite",
            "Skip": "skip",
        }
        options = VideoCompressOptions(
            target_mb=float(self.vid_target_mb_spin.value()),
            codec="h265" if self.vid_codec_combo.currentIndex() == 1 else "h264",
            preset=self.vid_preset_combo.currentText(),
            max_height=height_map[self.vid_height_combo.currentText()],
            conflict_policy=conflict_map[self.vid_conflict_combo.currentText()],
        )

        self.compress_btn.setEnabled(False)
        self.vid_progress_bar.setRange(0, 100 * len(self._queued_videos))
        self.vid_progress_bar.setValue(0)
        self.vid_log_box.clear()

        self._video_worker = VideoCompressWorker(
            list(self._queued_videos), output_dir, options
        )
        self._video_worker.file_progress.connect(self._on_video_progress)
        self._video_worker.file_done.connect(self._on_video_file_done)
        self._video_worker.finished_batch.connect(self._on_video_finished)
        self._video_worker.start()

    def _on_video_progress(self, idx: int, total: int, pct: int, msg: str) -> None:
        overall = (idx - 1) * 100 + pct
        self.vid_progress_bar.setValue(overall)
        if pct == 0:
            self.vid_log_box.append(f"[START {idx}/{total}] {msg}")

    def _on_video_file_done(
        self, idx: int, total: int, result: VideoCompressResult
    ) -> None:
        self.vid_progress_bar.setValue(idx * 100)
        tag = result.status.upper()
        self.vid_log_box.append(f"[{tag}] {result.source.name} — {result.message}")

    def _on_video_finished(self, results: list[VideoCompressResult]) -> None:
        self.compress_btn.setEnabled(True)
        ok = sum(1 for r in results if r.status == "ok")
        skipped = sum(1 for r in results if r.status == "skipped")
        err = sum(1 for r in results if r.status == "error")
        self.vid_log_box.append(
            f"\nDone: {ok} compressed, {skipped} skipped, {err} error(s)."
        )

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
