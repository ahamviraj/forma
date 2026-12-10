<p align="center">
  <img src="assets/readme-hero.png" alt="FORMA — Universal Media & Document Suite" width="100%" />
</p>

<div align="center">

# F O R M A

**Universal image, PDF, document, and video processing — stripped to essentials.**

[![GitHub Release](https://img.shields.io/github/v/release/ahamviraj/forma?style=for-the-badge&color=0A0A0A&labelColor=FAFAFA)](https://github.com/ahamviraj/forma/releases)
[![Python](https://img.shields.io/badge/Python-3.11%2B-0A0A0A?style=for-the-badge&logo=python&logoColor=FAFAFA&labelColor=141414)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/UI-PySide6-0A0A0A?style=for-the-badge&logo=qt&logoColor=FAFAFA&labelColor=141414)](https://doc.qt.io/qtforpython-6/)
[![FFmpeg](https://img.shields.io/badge/Video-2--Pass%20FFmpeg-0A0A0A?style=for-the-badge&logo=ffmpeg&logoColor=FAFAFA&labelColor=141414)](https://ffmpeg.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-0A0A0A?style=for-the-badge&labelColor=FAFAFA)](LICENSE)

<br/>

[Features](#-the-forma-suite) · [Conversion Matrix](#-conversion-matrix) · [Architecture](#-architecture) · [Quick Start](#-quick-start) · [Releases](https://github.com/ahamviraj/forma/releases)

</div>

---

## ✦ The FORMA Suite

FORMA is a **Minimal Monochrome** desktop studio built with **PySide6**, **Pillow**, **python-docx**, and **FFmpeg** — engineered for fast, offline, batch-first file conversion and compression with zero clutter.

<table>
  <tr>
    <td width="33%" valign="top">
      <h3>01 · Image &amp; PDF</h3>
      <p>Convert between <b>PNG, JPG, WEBP, SVG, GIF, ICO, AVIF, TIFF, BMP, TGA,</b> and <b>PDF</b> — plus <i>any</i> Pillow-readable image extension.</p>
      <ul>
        <li><b>Image ↔ PDF:</b> Single-page, multi-page PDF extraction, or merge queued images into one PDF</li>
        <li><b>Vector SVG:</b> Native <code>QtSvg</code> rasterization (1x–4x) &amp; PNG-embed / monochrome trace output</li>
        <li><b>Animated GIF ↔ WEBP:</b> Preserves frames, durations &amp; loop count</li>
        <li><b>EXIF &amp; Alpha Safe:</b> Auto-orientation &amp; clean background compositing</li>
      </ul>
    </td>
    <td width="33%" valign="top">
      <h3>02 · Documents</h3>
      <p>Bidirectional conversion across <b>DOCX, DOC, PDF,</b> and <b>Images</b> with zero mandatory Office installation.</p>
      <ul>
        <li><b>DOCX → PDF / Image:</b> Preserves headings, bold/italic/underline, tables &amp; inline images</li>
        <li><b>DOCX ↔ DOC:</b> Word-compatible RTF/OLE2 handling (plus Word COM / LibreOffice fast-path if installed)</li>
        <li><b>PDF → DOCX / DOC:</b> Auto mode extracts text or embeds high-res page snapshots</li>
        <li><b>Images → DOCX / DOC:</b> Single or merged multi-page documents</li>
      </ul>
    </td>
    <td width="33%" valign="top">
      <h3>03 · Video Compressor</h3>
      <p>Precision <b>2-Pass FFmpeg</b> video compression targeting exact output file sizes in MB with minimal quality loss.</p>
      <ul>
        <li><b>Exact MB Targeting:</b> Dynamic video + AAC audio bitrate calculation with MP4 container margin</li>
        <li><b>H.264 &amp; H.265 (HEVC):</b> Maximum compatibility or smaller/higher-efficiency encodes</li>
        <li><b>Resolution Scaling:</b> Optional downscale (4K → 1080p / 720p / 480p / 360p)</li>
        <li><b>Live Progress:</b> Real-time Pass 1/2 progress bar &amp; savings telemetry</li>
      </ul>
    </td>
  </tr>
</table>

---

## ⚡ Conversion Matrix

| Module | Supported Inputs | Supported Outputs | Highlights |
| :--- | :--- | :--- | :--- |
| **Image & PDF** | `PNG` `JPG` `WEBP` `SVG` `GIF` `ICO` `AVIF` `TIFF` `BMP` `TGA` `PDF` + *any image ext* | `PNG` `JPG` `WEBP` `SVG` `GIF` `ICO` `AVIF` `TIFF` `BMP` `TGA` `PDF` | Merge to PDF, multi-page PDF → images, multi-size `ICO`, animated `GIF ↔ WEBP` |
| **Documents** | `DOCX` `DOC` `PDF` + *any image ext* | `PDF` `DOCX` `DOC` `PNG` `JPG` `WEBP` `TIFF` `BMP` | Pure-Python/QtPdf engine + optional Word/LibreOffice acceleration |
| **Video Compressor** | `MP4` `MKV` `MOV` `AVI` `WEBM` `FLV` `WMV` `M4V` `TS` `3GP` | `MP4` (`libx264` / `libx265` + `aac` + `faststart`) | 2-pass bitrate targeting, presets (`ultrafast`–`veryslow`), batch queue |

---

## ◈ Architecture

```mermaid
flowchart LR
    UI["FORMA Desktop UI\n(PySide6 · Dark & Light Monochrome)"]
    UI --> T1["IMAGE & PDF\nforma_converter.py"]
    UI --> T2["DOCUMENTS\nforma_doc.py"]
    UI --> T3["VIDEO COMPRESSOR\nforma_video.py"]

    T1 --> E1["Pillow · QtSvg · QtPdf"]
    T2 --> E2["python-docx · QTextDocument · QPdfWriter · QtPdf"]
    T3 --> E3["2-Pass FFmpeg & FFprobe"]
```

---

## 🚀 Quick Start

### 1. Clone & Install

```bash
git clone https://github.com/ahamviraj/forma.git
cd forma
pip install -r requirements.txt
```

> [!NOTE]
> **Video Compression** requires [`ffmpeg` and `ffprobe`](https://ffmpeg.org/download.html) to be available on your system `PATH`. Image, PDF, and Document conversions work out of the box with zero external binaries.

### 2. Launch FORMA

```bash
python forma_app.py
```

On Windows, you can also double-click [`forma.bat`](forma.bat).

<details>
<summary><b>Project Structure &amp; Brand Assets</b></summary>

```text
FORMA/
├── forma_app.py          # Minimal Monochrome PySide6 desktop GUI (3-tab suite)
├── forma_converter.py    # Image (any extension) <-> PDF & raster/vector engine
├── forma_doc.py          # DOCX <-> PDF / DOC / Image conversion engine
├── forma_video.py        # 2-pass FFmpeg target-MB video compression engine
├── forma.bat             # Windows launcher
├── requirements.txt      # Pillow, PySide6, python-docx
├── tests/
│   └── test_converter.py # Automated unit & integration test suite
└── assets/
    ├── forma-logo.svg / forma-logo-light.svg
    ├── forma-logo.png / forma-icon.png / forma.ico
    ├── readme-hero.png
    └── brand-spec.md     # Color tokens, typography, and grid specification
```

</details>

---

## 🧪 Running Tests

```bash
python -m unittest discover -s tests -v
```

---

## 📄 License

Released under the [MIT License](LICENSE).
