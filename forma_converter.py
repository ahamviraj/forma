"""FORMA — Universal image and PDF conversion engine."""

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
    ".jfif",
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
    ".qoi",
    ".psd",
    ".jp2",
    ".j2k",
    ".dds",
    ".icns",
    ".apng",
    ".dib",
    ".pcx",
    ".sgi",
    ".xbm",
    ".xpm",
    ".pdf",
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
    pdf_scale: float = 2.0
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


def _is_readable_image(path: Path) -> bool:
    """Return True if Pillow can identify and open the file as an image."""
    try:
        with Image.open(path) as im:
            im.verify()
        return True
    except Exception:
        return False


def collect_input_files(paths: list[Path], recursive: bool = False) -> list[Path]:
    """Expand files and directories into a deduplicated, sorted list of supported images/PDFs."""
    found: list[Path] = []
    seen: set[Path] = set()
    exts = set(SUPPORTED_INPUT_EXTENSIONS)

    for raw_path in paths:
        p = Path(raw_path)
        if not p.exists():
            continue
        if p.is_file():
            if p.suffix.lower() in exts or _is_readable_image(p):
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


def _render_pdf_to_pil_pages(pdf_path: Path, scale: float = 2.0) -> list[Image.Image]:
    """Rasterize each page of a PDF file to an RGBA Pillow Image using PySide6 QtPdf."""
    from PySide6.QtCore import QBuffer, QIODevice, QSize
    from PySide6.QtGui import QImage
    from PySide6.QtPdf import QPdfDocument

    _ensure_qt_app()
    raw_bytes = pdf_path.read_bytes()
    buf = QBuffer()
    buf.setData(raw_bytes)
    buf.open(QIODevice.ReadOnly)

    doc = QPdfDocument()
    try:
        err = doc.load(buf)
        if doc.status() != QPdfDocument.Status.Ready or doc.pageCount() <= 0:
            raise ValueError(f"Invalid or unreadable PDF ({err}): {pdf_path.name}")

        pages: list[Image.Image] = []
        for page_idx in range(doc.pageCount()):
            pt = doc.pagePointSize(page_idx)
            width = max(1, int(round((pt.width() or 595) * scale)))
            height = max(1, int(round((pt.height() or 842) * scale)))
            qimg = doc.render(page_idx, QSize(width, height))
            if qimg.isNull():
                raise ValueError(f"Failed to render page {page_idx + 1} of {pdf_path.name}")

            rgba_qimg = qimg.convertToFormat(QImage.Format.Format_RGBA8888)
            ptr = rgba_qimg.constBits()
            pil_img = Image.frombytes(
                "RGBA",
                (rgba_qimg.width(), rgba_qimg.height()),
                bytes(ptr),
                "raw",
                "RGBA",
                rgba_qimg.bytesPerLine(),
            ).copy()
            pages.append(pil_img)
        return pages
    finally:
        doc.close()
        buf.close()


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


def _save_pil_frames(
    frames: list[Image.Image],
    durations: list[int],
    loop: int,
    dest: Path,
    fmt: str,
    options: ConvertOptions,
) -> str:
    """Save one or more PIL frames to dest in the requested target format."""
    primary = frames[0]

    if fmt == "SVG":
        if options.svg_mode == "trace":
            _save_as_svg_trace(primary, dest)
        else:
            _save_as_svg_embed(primary, dest)
        return f"Converted -> {dest.name}"

    if fmt == "ICO":
        rgba = primary.convert("RGBA")
        max_side = max(rgba.size)
        valid_sizes = [s for s in ICO_SIZES if s[0] <= max(256, max_side)]
        rgba.save(dest, format="ICO", sizes=valid_sizes or [(64, 64)])
        return f"Converted -> {dest.name}"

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
        return f"Converted ({len(frames)} frames) -> {dest.name}"

    if fmt in ("JPG", "BMP", "PDF"):
        rgb = _flatten_alpha(primary, options.bg_color)
        save_kwargs: dict = {}
        if fmt == "JPG":
            save_kwargs["quality"] = options.quality
            save_kwargs["optimize"] = True
        pil_fmt = "JPEG" if fmt == "JPG" else fmt
        rgb.save(dest, format=pil_fmt, **save_kwargs)
        return f"Converted -> {dest.name}"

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

    return f"Converted -> {dest.name}"


def _convert_pdf_source(
    source: Path,
    output_dir: Path | None,
    fmt: str,
    options: ConvertOptions,
) -> ConvertResult:
    """Convert a single-page or multi-page PDF source to the target format."""
    if fmt == "PDF" and options.max_dimension is None:
        dest, should_skip = resolve_destination(
            source, output_dir, fmt, options.conflict_policy
        )
        if should_skip:
            return ConvertResult(source, dest, "skipped", "Destination exists (skipped)")
        dest.write_bytes(source.read_bytes())
        return ConvertResult(source, dest, "ok", f"Copied PDF -> {dest.name}")

    pages = _render_pdf_to_pil_pages(source, scale=options.pdf_scale)
    pages = [_resize_if_needed(p, options.max_dimension) for p in pages]

    if len(pages) == 1:
        dest, should_skip = resolve_destination(
            source, output_dir, fmt, options.conflict_policy
        )
        if should_skip:
            return ConvertResult(source, dest, "skipped", "Destination exists (skipped)")
        msg = _save_pil_frames([pages[0]], [100], 0, dest, fmt, options)
        return ConvertResult(source, dest, "ok", msg)

    if fmt == "PDF":
        dest, should_skip = resolve_destination(
            source, output_dir, fmt, options.conflict_policy
        )
        if should_skip:
            return ConvertResult(source, dest, "skipped", "Destination exists (skipped)")
        rgb_pages = [_flatten_alpha(p, options.bg_color) for p in pages]
        rgb_pages[0].save(dest, format="PDF", save_all=True, append_images=rgb_pages[1:])
        return ConvertResult(source, dest, "ok", f"Converted ({len(pages)} pages) -> {dest.name}")

    pad = len(str(len(pages)))
    saved_paths: list[Path] = []
    skipped_count = 0
    for idx, page in enumerate(pages, start=1):
        page_stub = source.with_name(f"{source.stem}_page_{idx:0{pad}d}{source.suffix}")
        dest, should_skip = resolve_destination(
            page_stub, output_dir, fmt, options.conflict_policy
        )
        if should_skip:
            skipped_count += 1
            continue
        _save_pil_frames([page], [100], 0, dest, fmt, options)
        saved_paths.append(dest)

    if not saved_paths:
        return ConvertResult(
            source, None, "skipped", f"All {skipped_count} page(s) exist (skipped)"
        )
    summary = f"Converted {len(saved_paths)} page(s) -> {saved_paths[0].name}"
    if len(saved_paths) > 1:
        summary += f" .. {saved_paths[-1].name}"
    if skipped_count:
        summary += f" ({skipped_count} skipped)"
    return ConvertResult(source, saved_paths[0], "ok", summary)


def convert_image(
    source: Path,
    output_dir: Path | None,
    options: ConvertOptions,
) -> ConvertResult:
    """Convert a single image or PDF file according to options."""
    source = Path(source)
    fmt = options.target_format.upper().strip()
    if fmt == "JPEG":
        fmt = "JPG"

    try:
        if source.suffix.lower() == ".pdf":
            return _convert_pdf_source(source, output_dir, fmt, options)

        dest, should_skip = resolve_destination(
            source, output_dir, fmt, options.conflict_policy
        )
        if should_skip:
            return ConvertResult(source, dest, "skipped", "Destination exists (skipped)")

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
        msg = _save_pil_frames(frames, durations, loop, dest, fmt, options)
        return ConvertResult(source, dest, "ok", msg)

    except Exception as exc:
        return ConvertResult(source, None, "error", f"{source.name}: {exc}")


def merge_images_to_pdf(
    sources: list[Path],
    output_dir: Path | None,
    options: ConvertOptions,
) -> ConvertResult:
    """Combine multiple image or PDF files into a single multi-page PDF."""
    if not sources:
        return ConvertResult(Path("."), None, "error", "No input files to merge.")

    first = Path(sources[0])
    stub = first.with_name(f"{first.stem}_merged.pdf")
    dest, should_skip = resolve_destination(
        stub, output_dir, "PDF", options.conflict_policy
    )
    if should_skip:
        return ConvertResult(first, dest, "skipped", "Destination exists (skipped)")

    try:
        pdf_pages: list[Image.Image] = []
        for raw_src in sources:
            src = Path(raw_src)
            ext = src.suffix.lower()
            if ext == ".pdf":
                rendered = _render_pdf_to_pil_pages(src, scale=options.pdf_scale)
                for p in rendered:
                    resized = _resize_if_needed(p, options.max_dimension)
                    pdf_pages.append(_flatten_alpha(resized, options.bg_color))
            elif ext == ".svg":
                img = _render_svg_to_pil(src, scale=options.svg_scale)
                resized = _resize_if_needed(img, options.max_dimension)
                pdf_pages.append(_flatten_alpha(resized, options.bg_color))
            else:
                with Image.open(src) as raw_im:
                    raw_im.seek(0)
                    transposed = ImageOps.exif_transpose(raw_im).copy()
                resized = _resize_if_needed(transposed, options.max_dimension)
                pdf_pages.append(_flatten_alpha(resized, options.bg_color))

        if not pdf_pages:
            return ConvertResult(first, None, "error", "No pages produced for PDF merge.")

        pdf_pages[0].save(
            dest,
            format="PDF",
            save_all=True,
            append_images=pdf_pages[1:],
        )
        return ConvertResult(
            first,
            dest,
            "ok",
            f"Merged {len(sources)} file(s) ({len(pdf_pages)} page(s)) -> {dest.name}",
        )
    except Exception as exc:
        return ConvertResult(first, None, "error", f"Merge failed: {exc}")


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
