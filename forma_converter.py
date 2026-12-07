"""FORMA — Universal image conversion engine."""

from __future__ import annotations

import base64
import io
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from PIL import Image, ImageOps, ImageSequence

SUPPORTED_INPUT_EXTENSIONS: tuple[str, ...] = (
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".gif",
    ".ico",
    ".svg",
    ".bmp",
    ".tif",
    ".tiff",
    ".avif",
    ".ppm",
    ".pgm",
    ".pbm",
    ".tga",
)

SUPPORTED_OUTPUT_FORMATS: tuple[str, ...] = (
    "PNG",
    "JPG",
    "WEBP",
    "SVG",
    "GIF",
    "ICO",
    "AVIF",
    "TIFF",
    "BMP",
    "TGA",
    "PDF",
)

ICO_SIZES: list[tuple[int, int]] = [
    (16, 16),
    (24, 24),
    (32, 32),
    (48, 48),
    (64, 64),
    (128, 128),
    (256, 256),
]


@dataclass
class ConvertOptions:
    """Configuration for a single or batch conversion job."""

    target_format: str = "PNG"
    quality: int = 90
    max_dimension: int | None = None
    preserve_animation: bool = True
    svg_mode: str = "embed"  # "embed" | "trace"
    svg_scale: float = 2.0
    bg_color: tuple[int, int, int] = (255, 255, 255)
    conflict_policy: str = "rename"  # "rename" | "overwrite" | "skip"


@dataclass
class ConvertResult:
    """Outcome of converting a single source file."""

    source: Path
    destination: Path | None
    status: str  # "ok" | "skipped" | "error"
    message: str


def _ensure_qt_app() -> None:
    """Ensure a QGuiApplication exists for QtSvg rendering."""
    from PySide6.QtGui import QGuiApplication

    if QGuiApplication.instance() is None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        QGuiApplication(sys.argv[:1])


def collect_input_files(paths: list[Path], recursive: bool = False) -> list[Path]:
    """Expand files and directories into a deduplicated, sorted list of supported images."""
    found: list[Path] = []
    seen: set[Path] = set()
    exts = set(SUPPORTED_INPUT_EXTENSIONS)

    for raw_path in paths:
        p = Path(raw_path)
        if not p.exists():
            continue
        if p.is_file():
            if p.suffix.lower() in exts:
                resolved = p.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    found.append(p)
        elif p.is_dir():
            iterator = p.rglob("*") if recursive else p.iterdir()
            for child in sorted(iterator):
                if child.is_file() and child.suffix.lower() in exts:
                    resolved = child.resolve()
                    if resolved not in seen:
                        seen.add(resolved)
                        found.append(child)
    return found


def resolve_destination(
    source: Path,
    output_dir: Path | None,
    target_format: str,
    conflict_policy: str,
) -> tuple[Path, bool]:
    """Compute target path and whether to skip based on conflict policy."""
    ext = "." + target_format.lower().lstrip(".")
    if ext == ".jpeg":
        ext = ".jpg"

    base_dir = output_dir if output_dir is not None else source.parent
    base_dir.mkdir(parents=True, exist_ok=True)
    candidate = base_dir / f"{source.stem}{ext}"

    if not candidate.exists() or conflict_policy == "overwrite":
        return candidate, False
    if conflict_policy == "skip":
        return candidate, True

    counter = 1
    while True:
        numbered = base_dir / f"{source.stem}_{counter}{ext}"
        if not numbered.exists():
            return numbered, False
        counter += 1


def _render_svg_to_pil(svg_path: Path, scale: float = 2.0) -> Image.Image:
    """Rasterize an SVG file to an RGBA Pillow Image using PySide6 QtSvg."""
    from PySide6.QtCore import QBuffer, QIODevice, QRectF, Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    _ensure_qt_app()
    renderer = QSvgRenderer(str(svg_path))
    if not renderer.isValid():
        raise ValueError(f"Invalid or unreadable SVG: {svg_path.name}")

    default_size = renderer.defaultSize()
    width = max(1, int(round((default_size.width() or 512) * scale)))
    height = max(1, int(round((default_size.height() or 512) * scale)))

    qimg = QImage(width, height, QImage.Format_ARGB32)
    qimg.fill(Qt.transparent)
    painter = QPainter(qimg)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
    renderer.render(painter, QRectF(0, 0, width, height))
    painter.end()

    buf = QBuffer()
    buf.open(QIODevice.ReadWrite)
    qimg.save(buf, "PNG")
    raw = bytes(buf.data())
    buf.close()

    with Image.open(io.BytesIO(raw)) as im:
        return im.convert("RGBA")


def _resize_if_needed(img: Image.Image, max_dim: int | None) -> Image.Image:
    """Downscale image proportionally if max_dim is set and exceeded."""
    if not max_dim or max_dim <= 0:
        return img
    w, h = img.size
    if max(w, h) <= max_dim:
        return img
    copy = img.copy()
    copy.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
    return copy


def _flatten_alpha(img: Image.Image, bg_color: tuple[int, int, int]) -> Image.Image:
    """Composite transparent images onto a solid RGB background."""
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, bg_color)
        bg.paste(rgba, mask=rgba.split()[3])
        return bg
    return img.convert("RGB")


def _save_as_svg_embed(img: Image.Image, dest: Path) -> None:
    """Wrap raster image as a lossless base64-embedded SVG."""
    rgba = img.convert("RGBA")
    buf = io.BytesIO()
    rgba.save(buf, format="PNG", optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    w, h = rgba.size
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {w} {h}" width="{w}" height="{h}">\n'
        f'  <image width="{w}" height="{h}" href="data:image/png;base64,{b64}"/>\n'
        f"</svg>\n"
    )
    dest.write_text(svg, encoding="utf-8")


def _save_as_svg_trace(img: Image.Image, dest: Path) -> None:
    """Convert image into a crisp monochrome horizontal-run vector SVG."""
    gray = _flatten_alpha(img, (255, 255, 255)).convert("L")
    w, h = gray.size
    # Cap trace resolution to keep SVG lightweight and fast
    max_trace = 256
    if max(w, h) > max_trace:
        gray.thumbnail((max_trace, max_trace), Image.Resampling.LANCZOS)
        w, h = gray.size

    pixels = gray.load()
    rects: list[str] = []
    for y in range(h):
        x = 0
        while x < w:
            if pixels[x, y] < 128:
                start = x
                while x < w and pixels[x, y] < 128:
                    x += 1
                rects.append(f'<rect x="{start}" y="{y}" width="{x - start}" height="1"/>')
            else:
                x += 1

    body = "\n    ".join(rects)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {w} {h}" width="{w}" height="{h}" shape-rendering="crispEdges">\n'
        f'  <g fill="#0A0A0A">\n    {body}\n  </g>\n'
        f"</svg>\n"
    )
    dest.write_text(svg, encoding="utf-8")


def convert_image(
    source: Path,
    output_dir: Path | None,
    options: ConvertOptions,
) -> ConvertResult:
    """Convert a single image file according to options."""
    source = Path(source)
    fmt = options.target_format.upper().strip()
    if fmt == "JPEG":
        fmt = "JPG"

    dest, should_skip = resolve_destination(
        source, output_dir, fmt, options.conflict_policy
    )
    if should_skip:
        return ConvertResult(source, dest, "skipped", "Destination exists (skipped)")

    try:
        # Handle SVG -> SVG directly when embed/copy isn't needed
        if source.suffix.lower() == ".svg":
            if fmt == "SVG" and options.max_dimension is None and options.svg_mode == "embed":
                dest.write_bytes(source.read_bytes())
                return ConvertResult(source, dest, "ok", f"Copied SVG -> {dest.name}")
            base_img = _render_svg_to_pil(source, scale=options.svg_scale)
            frames: list[Image.Image] = [base_img]
            durations: list[int] = [100]
            loop = 0
        else:
            with Image.open(source) as raw_im:
                is_animated = getattr(raw_im, "is_animated", False) and raw_im.n_frames > 1
                if is_animated and options.preserve_animation and fmt in ("GIF", "WEBP"):
                    frames = []
                    durations = []
                    for frame in ImageSequence.Iterator(raw_im):
                        frames.append(frame.convert("RGBA"))
                        durations.append(int(frame.info.get("duration", raw_im.info.get("duration", 100))))
                    loop = int(raw_im.info.get("loop", 0))
                else:
                    raw_im.seek(0)
                    transposed = ImageOps.exif_transpose(raw_im)
                    frames = [transposed.copy()]
                    durations = [100]
                    loop = 0

        # Apply optional resize to all frames
        frames = [_resize_if_needed(f, options.max_dimension) for f in frames]
        primary = frames[0]

        if fmt == "SVG":
            if options.svg_mode == "trace":
                _save_as_svg_trace(primary, dest)
            else:
                _save_as_svg_embed(primary, dest)
            return ConvertResult(source, dest, "ok", f"Converted -> {dest.name}")

        if fmt == "ICO":
            rgba = primary.convert("RGBA")
            max_side = max(rgba.size)
            valid_sizes = [s for s in ICO_SIZES if s[0] <= max(256, max_side)]
            rgba.save(dest, format="ICO", sizes=valid_sizes or [(64, 64)])
            return ConvertResult(source, dest, "ok", f"Converted -> {dest.name}")

        if fmt in ("GIF", "WEBP") and len(frames) > 1 and options.preserve_animation:
            if fmt == "WEBP":
                frames[0].save(
                    dest,
                    format="WEBP",
                    save_all=True,
                    append_images=frames[1:],
                    duration=durations,
                    loop=loop,
                    quality=options.quality,
                )
            else:
                frames[0].save(
                    dest,
                    format="GIF",
                    save_all=True,
                    append_images=frames[1:],
                    duration=durations,
                    loop=loop,
                    disposal=2,
                )
            return ConvertResult(
                source, dest, "ok", f"Converted ({len(frames)} frames) -> {dest.name}"
            )

        if fmt in ("JPG", "BMP", "PDF"):
            rgb = _flatten_alpha(primary, options.bg_color)
            save_kwargs: dict = {}
            if fmt == "JPG":
                save_kwargs["quality"] = options.quality
                save_kwargs["optimize"] = True
            pil_fmt = "JPEG" if fmt == "JPG" else fmt
            rgb.save(dest, format=pil_fmt, **save_kwargs)
            return ConvertResult(source, dest, "ok", f"Converted -> {dest.name}")

        if fmt == "WEBP":
            primary.save(dest, format="WEBP", quality=options.quality)
        elif fmt == "AVIF":
            primary.save(dest, format="AVIF", quality=options.quality)
        elif fmt == "PNG":
            primary.save(dest, format="PNG", optimize=True)
        elif fmt == "TIFF":
            primary.save(dest, format="TIFF", compression="tiff_deflate")
        elif fmt == "GIF":
            primary.convert("RGBA").save(dest, format="GIF")
        elif fmt == "TGA":
            primary.convert("RGBA").save(dest, format="TGA")
        else:
            primary.save(dest, format=fmt)

        return ConvertResult(source, dest, "ok", f"Converted -> {dest.name}")

    except Exception as exc:
        return ConvertResult(source, None, "error", f"{source.name}: {exc}")


def convert_batch(
    files: list[Path],
    output_dir: Path | None,
    options: ConvertOptions,
    on_progress: Callable[[int, int, ConvertResult], None] | None = None,
) -> list[ConvertResult]:
    """Convert a list of files sequentially with optional progress callback."""
    results: list[ConvertResult] = []
    total = len(files)
    for idx, file_path in enumerate(files, start=1):
        res = convert_image(file_path, output_dir, options)
        results.append(res)
        if on_progress is not None:
            on_progress(idx, total, res)
    return results
