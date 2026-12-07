<p align="center">
  <img src="assets/readme-hero.png" alt="FORMA — Universal image conversion, stripped to essentials." width="100%" />
</p>

<h1 align="center">FORMA</h1>

<p align="center">
  <strong>Universal image conversion, stripped to essentials.</strong><br/>
  Minimal Monochrome desktop converter for PNG, JPG, WEBP, SVG, GIF, ICO, AVIF, TIFF, BMP, TGA, and PDF.
</p>

---

## Features

- **Any-to-Any Format Conversion:** `PNG`, `JPG/JPEG`, `WEBP`, `SVG`, `GIF`, `ICO`, `AVIF`, `TIFF`, `BMP`, `TGA`, and `PDF`.
- **Native Input & Output Location Selectors:**
  - Pick individual/multiple files, an entire input folder (with optional subfolder recursion), or drag & drop directly onto the window.
  - Choose a custom output folder or save converted files right next to each source file.
- **Smart Format Handling:**
  - **SVG Input:** Crisp native vector rasterization via `PySide6.QtSvg` with selectable `1x`–`4x` scale (no external Cairo DLLs required on Windows).
  - **SVG Output:** Choose between lossless **Embedded PNG** or **Monochrome Vector Trace**.
  - **Animated `GIF ↔ WEBP`:** Preserves animation frames, durations, and loop count.
  - **Multi-Size `ICO`:** Automatically bundles `16, 24, 32, 48, 64, 128, 256` px icon sizes.
  - **EXIF & Alpha Safe:** Auto-orients EXIF-rotated photos and cleanly composites transparency when converting to `JPG`, `BMP`, or `PDF`.
- **Minimal Monochrome UI:** Dark & Light monochrome themes (`#0A0A0A` / `#FAFAFA`), background batch worker, conflict resolution (`Auto-rename`, `Overwrite`, `Skip`), and live conversion log.

---

## Quick Start

```bash
git clone https://github.com/ahamviraj/forma.git
cd forma
pip install -r requirements.txt
python forma_app.py
```

---

## Brand & Assets

All brand assets live in [`assets/`](assets/):
- [`assets/forma-logo.svg`](assets/forma-logo.svg) & [`assets/forma-logo-light.svg`](assets/forma-logo-light.svg) — Interlocking F-Monogram vector marks
- [`assets/forma-logo.png`](assets/forma-logo.png) & [`assets/forma-icon.png`](assets/forma-icon.png) — High-resolution raster marks
- [`assets/forma.ico`](assets/forma.ico) — Multi-size Windows application icon
- [`assets/readme-hero.png`](assets/readme-hero.png) — Social preview & README hero banner
- [`assets/brand-spec.md`](assets/brand-spec.md) — Color tokens, typography, and grid specification

---

## Running Tests

```bash
python -m unittest discover -s tests -v
```

---

## License

[MIT](LICENSE)
