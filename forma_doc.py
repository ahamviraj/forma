"""FORMA — Document conversion engine (DOCX <-> PDF, DOC, Image)."""

from __future__ import annotations

import base64
import html
import io
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches
from PIL import Image, ImageOps

from forma_converter import (
    SUPPORTED_INPUT_EXTENSIONS,
    ConvertOptions,
    _ensure_qt_app,
    _flatten_alpha,
    _is_readable_image,
    _render_svg_to_pil,
    _save_pil_frames,
    resolve_destination,
)

SUPPORTED_DOC_INPUT_EXTENSIONS: tuple[str, ...] = (
    ".docx",
    ".doc",
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".jfif",
    ".webp",
    ".gif",
    ".bmp",
    ".tif",
    ".tiff",
    ".avif",
    ".svg",
    ".ico",
    ".tga",
)

SUPPORTED_DOC_OUTPUT_FORMATS: tuple[str, ...] = (
    "PDF",
    "DOCX",
    "DOC",
    "PNG",
    "JPG",
    "WEBP",
    "TIFF",
    "BMP",
)

_IMAGE_OUTPUT_FORMATS = {"PNG", "JPG", "WEBP", "TIFF", "BMP"}
_SUBPROCESS_FLAGS = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

_W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"


@dataclass
class DocConvertOptions:
    """Configuration for a document conversion job."""

    target_format: str = "PDF"
    pdf_to_doc_mode: str = "auto"  # "auto" | "text" | "images"
    page_scale: float = 2.0
    quality: int = 90
    conflict_policy: str = "rename"  # "rename" | "overwrite" | "skip"
    bg_color: tuple[int, int, int] = (255, 255, 255)


@dataclass
class DocConvertResult:
    """Outcome of converting a single document file."""

    source: Path
    destination: Path | None
    status: str  # "ok" | "skipped" | "error"
    message: str


def collect_doc_files(paths: list[Path], recursive: bool = False) -> list[Path]:
    """Expand files and directories into a deduplicated list of supported documents/images."""
    found: list[Path] = []
    seen: set[Path] = set()
    exts = set(SUPPORTED_DOC_INPUT_EXTENSIONS) | set(SUPPORTED_INPUT_EXTENSIONS)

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


def _try_soffice_convert(source: Path, target_ext: str, dest: Path) -> bool:
    """Attempt conversion via LibreOffice if available on PATH."""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        return False
    ext_clean = target_ext.lower().lstrip(".")
    with tempfile.TemporaryDirectory() as tmpdir:
        cmd = [
            soffice,
            "--headless",
            "--convert-to",
            ext_clean,
            "--outdir",
            tmpdir,
            str(source),
        ]
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            creationflags=_SUBPROCESS_FLAGS,
        )
        if res.returncode != 0:
            return False
        produced = Path(tmpdir) / f"{source.stem}.{ext_clean}"
        if not produced.exists():
            matches = list(Path(tmpdir).glob(f"*.{ext_clean}"))
            if not matches:
                return False
            produced = matches[0]
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(produced, dest)
        return True


def _try_word_com_convert(source: Path, target_ext: str, dest: Path) -> bool:
    """Attempt conversion via Microsoft Word COM on Windows if installed."""
    if os.name != "nt":
        return False
    wd_formats = {
        "doc": 0,
        "rtf": 6,
        "docx": 16,
        "pdf": 17,
    }
    fmt_code = wd_formats.get(target_ext.lower().lstrip("."))
    if fmt_code is None:
        return False
    try:
        import pythoncom
        import win32com.client
    except ImportError:
        return False

    pythoncom.CoInitialize()
    word = None
    doc = None
    try:
        word = win32com.client.DispatchEx("Word.Application")
        word.Visible = False
        word.DisplayAlerts = 0
        doc = word.Documents.Open(str(source.resolve()), ReadOnly=True)
        dest.parent.mkdir(parents=True, exist_ok=True)
        doc.SaveAs2(str(dest.resolve()), FileFormat=fmt_code)
        return dest.exists()
    except Exception:
        return False
    finally:
        try:
            if doc is not None:
                doc.Close(False)
        except Exception:
            pass
        try:
            if word is not None:
                word.Quit()
        except Exception:
            pass
        pythoncom.CoUninitialize()


def _extract_run_images(run, doc_part) -> list[tuple[bytes, str]]:
    """Return list of (image_bytes, mime_subtype) embedded in a docx run."""
    images: list[tuple[bytes, str]] = []
    for blip in run._r.findall(f".//{{{_A_NS}}}blip"):
        r_id = blip.get(f"{{{_R_NS}}}embed")
        if not r_id or r_id not in doc_part.related_parts:
            continue
        part = doc_part.related_parts[r_id]
        blob = part.blob
        ctype = getattr(part, "content_type", "image/png")
        subtype = ctype.split("/")[-1].lower()
        if subtype not in ("png", "jpeg", "jpg", "gif", "webp"):
            try:
                with Image.open(io.BytesIO(blob)) as im:
                    buf = io.BytesIO()
                    im.convert("RGBA").save(buf, format="PNG")
                    blob = buf.getvalue()
                    subtype = "png"
            except Exception:
                continue
        images.append((blob, "jpeg" if subtype == "jpg" else subtype))
    return images


def _docx_to_html(doc: Document) -> str:
    """Convert a python-docx Document into clean HTML for QTextDocument rendering."""
    parts: list[str] = [
        "<html><head><style>"
        "body { font-family: 'Segoe UI', Arial, sans-serif; font-size: 11pt; color: #111111; line-height: 1.45; }"
        "h1 { font-size: 20pt; margin: 12px 0 6px 0; }"
        "h2 { font-size: 16pt; margin: 10px 0 5px 0; }"
        "h3 { font-size: 13pt; margin: 8px 0 4px 0; }"
        "p { margin: 4px 0 8px 0; }"
        "table { border-collapse: collapse; width: 100%; margin: 8px 0; }"
        "td, th { border: 1px solid #888888; padding: 5px 8px; vertical-align: top; }"
        "</style></head><body>"
    ]

    align_map = {
        WD_ALIGN_PARAGRAPH.CENTER: "center",
        WD_ALIGN_PARAGRAPH.RIGHT: "right",
        WD_ALIGN_PARAGRAPH.JUSTIFY: "justify",
    }

    body_el = doc.element.body
    para_map = {p._element: p for p in doc.paragraphs}
    table_map = {t._element: t for t in doc.tables}

    for child in body_el:
        tag = child.tag.split("}")[-1]
        if tag == "p" and child in para_map:
            p = para_map[child]
            style_name = (p.style.name or "").lower() if p.style else ""
            html_tag = "p"
            if style_name.startswith("heading 1") or style_name == "title":
                html_tag = "h1"
            elif style_name.startswith("heading 2"):
                html_tag = "h2"
            elif style_name.startswith("heading 3"):
                html_tag = "h3"

            align = align_map.get(p.alignment, "")
            style_attr = f" style='text-align:{align};'" if align else ""

            inline_parts: list[str] = []
            if "list" in style_name:
                inline_parts.append("• ")

            for run in p.runs:
                for blob, subtype in _extract_run_images(run, doc.part):
                    b64 = base64.b64encode(blob).decode("ascii")
                    inline_parts.append(
                        f"<img src='data:image/{subtype};base64,{b64}' style='max-width:520px;' />"
                    )
                txt = html.escape(run.text or "")
                if not txt:
                    continue
                txt = txt.replace("\n", "<br/>")
                if run.bold:
                    txt = f"<b>{txt}</b>"
                if run.italic:
                    txt = f"<i>{txt}</i>"
                if run.underline:
                    txt = f"<u>{txt}</u>"
                inline_parts.append(txt)

            content = "".join(inline_parts) if inline_parts else "&nbsp;"
            parts.append(f"<{html_tag}{style_attr}>{content}</{html_tag}>")

        elif tag == "tbl" and child in table_map:
            tbl = table_map[child]
            parts.append("<table>")
            for r_idx, row in enumerate(tbl.rows):
                parts.append("<tr>")
                cell_tag = "th" if r_idx == 0 else "td"
                for cell in row.cells:
                    cell_txt = html.escape(cell.text).replace("\n", "<br/>") or "&nbsp;"
                    parts.append(f"<{cell_tag}>{cell_txt}</{cell_tag}>")
                parts.append("</tr>")
            parts.append("</table>")

    parts.append("</body></html>")
    return "\n".join(parts)


def _html_to_pdf_bytes(html_content: str) -> bytes:
    """Render HTML into multi-page A4 PDF bytes using QTextDocument + QPdfWriter."""
    from PySide6.QtCore import QBuffer, QIODevice, QMarginsF
    from PySide6.QtGui import QPageSize, QPdfWriter, QTextDocument

    _ensure_qt_app()
    buf = QBuffer()
    buf.open(QIODevice.ReadWrite)
    writer = QPdfWriter(buf)
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(QMarginsF(15, 15, 15, 15))

    qdoc = QTextDocument()
    qdoc.setHtml(html_content)
    qdoc.print_(writer)
    del writer

    raw = bytes(buf.data())
    buf.close()
    return raw


def _pdf_bytes_to_pil_pages(pdf_bytes: bytes, scale: float = 2.0) -> list[Image.Image]:
    """Rasterize in-memory PDF bytes to RGBA Pillow Images via QPdfDocument."""
    from PySide6.QtCore import QBuffer, QIODevice, QSize
    from PySide6.QtGui import QImage
    from PySide6.QtPdf import QPdfDocument

    _ensure_qt_app()
    buf = QBuffer()
    buf.setData(pdf_bytes)
    buf.open(QIODevice.ReadOnly)
    doc = QPdfDocument()
    try:
        err = doc.load(buf)
        if doc.status() != QPdfDocument.Status.Ready or doc.pageCount() <= 0:
            raise ValueError(f"Failed to load generated PDF ({err}).")
        pages: list[Image.Image] = []
        for idx in range(doc.pageCount()):
            pt = doc.pagePointSize(idx)
            w = max(1, int(round((pt.width() or 595) * scale)))
            h = max(1, int(round((pt.height() or 842) * scale)))
            qimg = doc.render(idx, QSize(w, h))
            rgba = qimg.convertToFormat(QImage.Format.Format_RGBA8888)
            pil = Image.frombytes(
                "RGBA",
                (rgba.width(), rgba.height()),
                bytes(rgba.constBits()),
                "raw",
                "RGBA",
                rgba.bytesPerLine(),
            ).copy()
            pages.append(pil)
        return pages
    finally:
        doc.close()
        buf.close()


def _rtf_escape(text: str) -> str:
    """Escape a string for RTF output (supporting Unicode via \\uN?)."""
    out: list[str] = []
    for ch in text:
        code = ord(ch)
        if ch in ("\\", "{", "}"):
            out.append("\\" + ch)
        elif ch == "\n":
            out.append("\\line ")
        elif 32 <= code < 128:
            out.append(ch)
        else:
            signed = code if code < 32768 else code - 65536
            out.append(f"\\u{signed}?")
    return "".join(out)


def _docx_to_rtf(doc: Document) -> str:
    """Serialize a python-docx Document to Word-compatible RTF (for .doc output)."""
    lines: list[str] = [r"{\rtf1\ansi\deff0{\fonttbl{\f0 Segoe UI;}}\fs22"]
    body_el = doc.element.body
    para_map = {p._element: p for p in doc.paragraphs}
    table_map = {t._element: t for t in doc.tables}

    for child in body_el:
        tag = child.tag.split("}")[-1]
        if tag == "p" and child in para_map:
            p = para_map[child]
            style_name = (p.style.name or "").lower() if p.style else ""
            prefix = r"\pard\sa120"
            if style_name.startswith("heading 1") or style_name == "title":
                prefix += r"\fs40\b "
            elif style_name.startswith("heading 2"):
                prefix += r"\fs32\b "
            elif style_name.startswith("heading 3"):
                prefix += r"\fs26\b "
            else:
                prefix += r"\fs22 "

            if p.alignment == WD_ALIGN_PARAGRAPH.CENTER:
                prefix += r"\qc "
            elif p.alignment == WD_ALIGN_PARAGRAPH.RIGHT:
                prefix += r"\qr "

            seg: list[str] = [prefix]
            for run in p.runs:
                for blob, _ in _extract_run_images(run, doc.part):
                    try:
                        with Image.open(io.BytesIO(blob)) as im:
                            png_buf = io.BytesIO()
                            im.convert("RGBA").save(png_buf, format="PNG")
                            w, h = im.size
                            png_bytes = png_buf.getvalue()
                        w_twips = int(min(w, 500) * 15)
                        h_twips = int((h * (w_twips / max(1, w))))
                        hex_data = png_bytes.hex()
                        seg.append(
                            rf"{{\pict\pngblip\picw{w}\pich{h}"
                            rf"\picwgoal{w_twips}\pichgoal{h_twips} {hex_data}}}"
                        )
                    except Exception:
                        pass
                txt = _rtf_escape(run.text or "")
                if not txt:
                    continue
                if run.bold:
                    txt = r"{\b " + txt + "}"
                if run.italic:
                    txt = r"{\i " + txt + "}"
                if run.underline:
                    txt = r"{\ul " + txt + "}"
                seg.append(txt)
            seg.append(r"\par")
            lines.append("".join(seg))

        elif tag == "tbl" and child in table_map:
            tbl = table_map[child]
            for row in tbl.rows:
                cols = max(1, len(row.cells))
                col_w = 9000 // cols
                cells_def = "".join(rf"\cellx{(i + 1) * col_w}" for i in range(cols))
                row_rtf = [rf"\trowd\trgaph108{cells_def}"]
                for cell in row.cells:
                    row_rtf.append(r"\intbl " + _rtf_escape(cell.text) + r"\cell")
                row_rtf.append(r"\row")
                lines.append("".join(row_rtf))

    lines.append("}")
    return "\n".join(lines)


def _rtf_to_docx(raw_text: str) -> Document:
    """Parse basic RTF text and embedded PNG/JPEG pictures into a python-docx Document."""
    doc = Document()

    # Extract any embedded \pict hex blocks or plain text paragraphs
    # Strip header groups like \fonttbl, \colortbl, \stylesheet
    cleaned = re.sub(r"\{\\(?:fonttbl|colortbl|stylesheet|info)[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", "", raw_text)
    pict_pattern = re.compile(r"\{\\pict[^}]*?\\(pngblip|jpegblip)[^}]*?\s+([0-9a-fA-F\s]+)\}")

    pos = 0
    for match in pict_pattern.finditer(cleaned):
        before = cleaned[pos:match.start()]
        _append_rtf_text_to_doc(doc, before)
        hex_str = re.sub(r"\s+", "", match.group(2))
        try:
            img_bytes = bytes.fromhex(hex_str)
            doc.add_picture(io.BytesIO(img_bytes), width=Inches(5.5))
        except Exception:
            pass
        pos = match.end()

    _append_rtf_text_to_doc(doc, cleaned[pos:])
    if not doc.paragraphs:
        doc.add_paragraph("")
    return doc


def _append_rtf_text_to_doc(doc: Document, rtf_chunk: str) -> None:
    """Convert RTF text chunk into paragraphs on doc."""
    text = rtf_chunk.replace("\\par", "\n").replace("\\line", "\n")
    text = re.sub(r"\\u(-?\d+)\?", lambda m: chr(int(m.group(1)) & 0xFFFF), text)
    text = re.sub(r"\\[a-zA-Z]+-?\d*\s?", "", text)
    text = text.replace("{", "").replace("}", "")
    for line in text.splitlines():
        stripped = line.strip()
        if stripped:
            doc.add_paragraph(stripped)


def _extract_ole2_doc_text(raw: bytes) -> list[str]:
    """Best-effort pure-Python text extraction from legacy binary .doc bytes."""
    # Look for UTF-16LE runs or ASCII/CP1252 printable runs
    paragraphs: list[str] = []
    # Try UTF-16LE sequences of >= 6 readable chars
    utf16_runs = re.findall(rb"(?:[\x20-\x7e]\x00){6,}", raw)
    if utf16_runs:
        for run in utf16_runs:
            txt = run.decode("utf-16le", errors="ignore").strip()
            if txt and not txt.startswith(("Root Entry", "WordDocument", "Microsoft")):
                paragraphs.append(txt)
    if not paragraphs:
        ascii_runs = re.findall(rb"[\x20-\x7e\r\n]{8,}", raw)
        for run in ascii_runs:
            txt = run.decode("cp1252", errors="ignore").strip()
            if txt and not any(k in txt for k in ("Root Entry", "Word.Document", "MSWordDoc")):
                paragraphs.append(txt)
    return paragraphs or ["(Legacy binary .doc content could not be parsed without Word/LibreOffice.)"]


def _load_as_docx_document(source: Path) -> Document:
    """Load a .docx or .doc file into a python-docx Document object."""
    ext = source.suffix.lower()
    if ext == ".docx":
        return Document(str(source))

    raw = source.read_bytes()
    # 1. ZIP-based .docx renamed to .doc
    if raw[:4] == b"PK\x03\x04":
        return Document(io.BytesIO(raw))

    # 2. RTF-formatted .doc
    if raw.lstrip()[:5] == b"{\\rtf":
        return _rtf_to_docx(raw.decode("cp1252", errors="ignore"))

    # 3. HTML-formatted .doc
    head_lower = raw[:256].lstrip().lower()
    if head_lower.startswith((b"<html", b"<!doctype", b"<body")):
        txt = re.sub(r"<[^>]+>", "\n", raw.decode("utf-8", errors="ignore"))
        doc = Document()
        for line in txt.splitlines():
            s = html.unescape(line).strip()
            if s:
                doc.add_paragraph(s)
        return doc

    # 4. Binary OLE2 .doc: try external office tool first, else pure-Python fallback
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_docx = Path(tmpdir) / f"{source.stem}.docx"
        if _try_word_com_convert(source, "docx", tmp_docx) or _try_soffice_convert(source, "docx", tmp_docx):
            return Document(str(tmp_docx))

    doc = Document()
    for para in _extract_ole2_doc_text(raw):
        doc.add_paragraph(para)
    return doc


def _save_docx_to_doc(doc: Document, dest: Path) -> None:
    """Save a python-docx Document as a .doc file (Word/LibreOffice if present, else RTF .doc)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_docx = Path(tmpdir) / f"{dest.stem}.docx"
        doc.save(str(tmp_docx))
        if _try_word_com_convert(tmp_docx, "doc", dest) or _try_soffice_convert(tmp_docx, "doc", dest):
            return

    rtf = _docx_to_rtf(doc)
    dest.write_text(rtf, encoding="ascii", errors="ignore")


def _pdf_to_docx_document(pdf_path: Path, options: DocConvertOptions) -> Document:
    """Convert a PDF file into a python-docx Document (text, page images, or auto)."""
    from PySide6.QtCore import QBuffer, QIODevice, QSize
    from PySide6.QtGui import QImage
    from PySide6.QtPdf import QPdfDocument

    _ensure_qt_app()
    raw = pdf_path.read_bytes()
    buf = QBuffer()
    buf.setData(raw)
    buf.open(QIODevice.ReadOnly)
    qpdf = QPdfDocument()
    doc = Document()

    try:
        err = qpdf.load(buf)
        if qpdf.status() != QPdfDocument.Status.Ready or qpdf.pageCount() <= 0:
            raise ValueError(f"Invalid or unreadable PDF ({err}): {pdf_path.name}")

        page_count = qpdf.pageCount()
        mode = options.pdf_to_doc_mode.lower()

        for idx in range(page_count):
            if idx > 0:
                doc.add_page_break()

            extracted = qpdf.getAllText(idx).text().strip() if mode in ("auto", "text") else ""
            if mode == "text" or (mode == "auto" and extracted):
                if extracted:
                    for line in extracted.splitlines():
                        if line.strip():
                            doc.add_paragraph(line.strip())
                else:
                    doc.add_paragraph(f"[Page {idx + 1}: no selectable text]")
            else:
                pt = qpdf.pagePointSize(idx)
                w = max(1, int(round((pt.width() or 595) * options.page_scale)))
                h = max(1, int(round((pt.height() or 842) * options.page_scale)))
                qimg = qpdf.render(idx, QSize(w, h))
                rgba = qimg.convertToFormat(QImage.Format.Format_RGBA8888)
                pil_img = Image.frombytes(
                    "RGBA",
                    (rgba.width(), rgba.height()),
                    bytes(rgba.constBits()),
                    "raw",
                    "RGBA",
                    rgba.bytesPerLine(),
                )
                png_buf = io.BytesIO()
                pil_img.save(png_buf, format="PNG")
                png_buf.seek(0)
                doc.add_picture(png_buf, width=Inches(6.5))

        return doc
    finally:
        qpdf.close()
        buf.close()


def _image_to_pil(source: Path, scale: float = 2.0) -> Image.Image:
    """Load any supported image (including SVG) into a Pillow Image."""
    if source.suffix.lower() == ".svg":
        return _render_svg_to_pil(source, scale=scale)
    with Image.open(source) as im:
        im.seek(0)
        return ImageOps.exif_transpose(im).copy()


def _images_to_docx_document(sources: list[Path], options: DocConvertOptions) -> Document:
    """Create a python-docx Document containing one or more images."""
    doc = Document()
    for idx, src in enumerate(sources):
        if idx > 0:
            doc.add_page_break()
        pil_img = _image_to_pil(src, scale=options.page_scale)
        rgb = _flatten_alpha(pil_img, options.bg_color)
        png_buf = io.BytesIO()
        rgb.save(png_buf, format="PNG")
        png_buf.seek(0)
        doc.add_picture(png_buf, width=Inches(6.5))
    return doc


def convert_document(
    source: Path,
    output_dir: Path | None,
    options: DocConvertOptions,
) -> DocConvertResult:
    """Convert a single DOCX, DOC, PDF, or Image file to the target document/image format."""
    source = Path(source)
    fmt = options.target_format.upper().strip()
    if fmt == "JPEG":
        fmt = "JPG"

    src_ext = source.suffix.lower()

    try:
        # Handle PDF -> Image via forma_converter for consistency
        if src_ext == ".pdf" and fmt in _IMAGE_OUTPUT_FORMATS:
            from forma_converter import convert_image

            res = convert_image(
                source,
                output_dir,
                ConvertOptions(
                    target_format=fmt,
                    quality=options.quality,
                    pdf_scale=options.page_scale,
                    bg_color=options.bg_color,
                    conflict_policy=options.conflict_policy,
                ),
            )
            return DocConvertResult(res.source, res.destination, res.status, res.message)

        # Handle Image -> PDF via forma_converter
        if src_ext not in (".docx", ".doc", ".pdf") and fmt == "PDF":
            from forma_converter import convert_image

            res = convert_image(
                source,
                output_dir,
                ConvertOptions(
                    target_format="PDF",
                    svg_scale=options.page_scale,
                    bg_color=options.bg_color,
                    conflict_policy=options.conflict_policy,
                ),
            )
            return DocConvertResult(res.source, res.destination, res.status, res.message)

        # Handle Image -> Image
        if src_ext not in (".docx", ".doc", ".pdf") and fmt in _IMAGE_OUTPUT_FORMATS:
            from forma_converter import convert_image

            res = convert_image(
                source,
                output_dir,
                ConvertOptions(
                    target_format=fmt,
                    quality=options.quality,
                    svg_scale=options.page_scale,
                    bg_color=options.bg_color,
                    conflict_policy=options.conflict_policy,
                ),
            )
            return DocConvertResult(res.source, res.destination, res.status, res.message)

        dest, should_skip = resolve_destination(
            source, output_dir, fmt, options.conflict_policy
        )
        if should_skip and fmt not in _IMAGE_OUTPUT_FORMATS:
            return DocConvertResult(source, dest, "skipped", "Destination exists (skipped)")

        # ── PDF -> DOCX / DOC ───────────────────────────────────
        if src_ext == ".pdf":
            if fmt == "PDF":
                if should_skip:
                    return DocConvertResult(source, dest, "skipped", "Destination exists (skipped)")
                dest.write_bytes(source.read_bytes())
                return DocConvertResult(source, dest, "ok", f"Copied PDF -> {dest.name}")
            doc = _pdf_to_docx_document(source, options)
            if fmt == "DOCX":
                doc.save(str(dest))
            else:
                _save_docx_to_doc(doc, dest)
            return DocConvertResult(source, dest, "ok", f"Converted -> {dest.name}")

        # ── Image -> DOCX / DOC ─────────────────────────────────
        if src_ext not in (".docx", ".doc"):
            doc = _images_to_docx_document([source], options)
            if fmt == "DOCX":
                doc.save(str(dest))
            else:
                _save_docx_to_doc(doc, dest)
            return DocConvertResult(source, dest, "ok", f"Converted -> {dest.name}")

        # ── DOCX / DOC -> DOCX / DOC / PDF / Image ──────────────
        doc = _load_as_docx_document(source)

        if fmt == "DOCX":
            doc.save(str(dest))
            return DocConvertResult(source, dest, "ok", f"Converted -> {dest.name}")

        if fmt == "DOC":
            _save_docx_to_doc(doc, dest)
            return DocConvertResult(source, dest, "ok", f"Converted -> {dest.name}")

        if fmt == "PDF":
            if not (
                _try_word_com_convert(source, "pdf", dest)
                or _try_soffice_convert(source, "pdf", dest)
            ):
                pdf_bytes = _html_to_pdf_bytes(_docx_to_html(doc))
                dest.write_bytes(pdf_bytes)
            return DocConvertResult(source, dest, "ok", f"Converted -> {dest.name}")

        if fmt in _IMAGE_OUTPUT_FORMATS:
            pdf_bytes: bytes | None = None
            with tempfile.TemporaryDirectory() as tmpdir:
                tmp_pdf = Path(tmpdir) / f"{source.stem}.pdf"
                if _try_word_com_convert(source, "pdf", tmp_pdf) or _try_soffice_convert(source, "pdf", tmp_pdf):
                    pdf_bytes = tmp_pdf.read_bytes()
            if pdf_bytes is None:
                pdf_bytes = _html_to_pdf_bytes(_docx_to_html(doc))

            pages = _pdf_bytes_to_pil_pages(pdf_bytes, scale=options.page_scale)
            img_opts = ConvertOptions(
                target_format=fmt,
                quality=options.quality,
                bg_color=options.bg_color,
                conflict_policy=options.conflict_policy,
            )
            if len(pages) == 1:
                if should_skip:
                    return DocConvertResult(source, dest, "skipped", "Destination exists (skipped)")
                msg = _save_pil_frames([pages[0]], [100], 0, dest, fmt, img_opts)
                return DocConvertResult(source, dest, "ok", msg)

            pad = len(str(len(pages)))
            saved: list[Path] = []
            skipped = 0
            for idx, page in enumerate(pages, start=1):
                stub = source.with_name(f"{source.stem}_page_{idx:0{pad}d}{source.suffix}")
                p_dest, p_skip = resolve_destination(stub, output_dir, fmt, options.conflict_policy)
                if p_skip:
                    skipped += 1
                    continue
                _save_pil_frames([page], [100], 0, p_dest, fmt, img_opts)
                saved.append(p_dest)
            if not saved:
                return DocConvertResult(source, None, "skipped", f"All {skipped} page(s) skipped")
            summary = f"Converted {len(saved)} page(s) -> {saved[0].name}"
            if len(saved) > 1:
                summary += f" .. {saved[-1].name}"
            return DocConvertResult(source, saved[0], "ok", summary)

        return DocConvertResult(source, None, "error", f"Unsupported target format: {fmt}")

    except Exception as exc:
        return DocConvertResult(source, None, "error", f"{source.name}: {exc}")


def merge_images_to_doc(
    sources: list[Path],
    output_dir: Path | None,
    options: DocConvertOptions,
) -> DocConvertResult:
    """Combine multiple queued images into a single DOCX or DOC file."""
    if not sources:
        return DocConvertResult(Path("."), None, "error", "No input files to merge.")
    fmt = options.target_format.upper().strip()
    if fmt not in ("DOCX", "DOC"):
        return DocConvertResult(Path(sources[0]), None, "error", f"Cannot merge into {fmt}.")

    first = Path(sources[0])
    stub = first.with_name(f"{first.stem}_merged.{fmt.lower()}")
    dest, should_skip = resolve_destination(stub, output_dir, fmt, options.conflict_policy)
    if should_skip:
        return DocConvertResult(first, dest, "skipped", "Destination exists (skipped)")

    try:
        doc = _images_to_docx_document([Path(s) for s in sources], options)
        if fmt == "DOCX":
            doc.save(str(dest))
        else:
            _save_docx_to_doc(doc, dest)
        return DocConvertResult(
            first,
            dest,
            "ok",
            f"Merged {len(sources)} image(s) -> {dest.name}",
        )
    except Exception as exc:
        return DocConvertResult(first, None, "error", f"Merge failed: {exc}")


def convert_doc_batch(
    files: list[Path],
    output_dir: Path | None,
    options: DocConvertOptions,
    on_progress: Callable[[int, int, DocConvertResult], None] | None = None,
) -> list[DocConvertResult]:
    """Convert a list of document/image files sequentially with progress callback."""
    results: list[DocConvertResult] = []
    total = len(files)
    for idx, file_path in enumerate(files, start=1):
        res = convert_document(file_path, output_dir, options)
        results.append(res)
        if on_progress is not None:
            on_progress(idx, total, res)
    return results
