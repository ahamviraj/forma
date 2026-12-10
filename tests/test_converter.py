"""Tests for FORMA image conversion engine and GUI initialization."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from forma_converter import (
    ConvertOptions,
    collect_input_files,
    convert_batch,
    convert_image,
    merge_images_to_pdf,
)
from forma_doc import (
    DocConvertOptions,
    collect_doc_files,
    convert_document,
    merge_images_to_doc,
)
from forma_video import (
    VideoCompressOptions,
    calculate_bitrates,
    check_ffmpeg_dependencies,
    collect_video_files,
    compress_video,
    resolve_video_destination,
)

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_SVG = ROOT / "assets" / "forma-logo.svg"
SAMPLE_PNG = ROOT / "assets" / "forma-icon.png"


class TestFormaConverter(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.out_dir = Path(self.tmp.name) / "out"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_svg_to_multiple_formats(self) -> None:
        for fmt in ("PNG", "JPG", "WEBP", "ICO", "AVIF", "BMP", "TIFF"):
            res = convert_image(
                SAMPLE_SVG,
                self.out_dir,
                ConvertOptions(target_format=fmt, svg_scale=0.5),
            )
            self.assertEqual(res.status, "ok", res.message)
            self.assertIsNotNone(res.destination)
            self.assertTrue(res.destination.exists())

    def test_png_to_svg_embed_and_trace(self) -> None:
        res_embed = convert_image(
            SAMPLE_PNG,
            self.out_dir,
            ConvertOptions(target_format="SVG", svg_mode="embed", max_dimension=128),
        )
        self.assertEqual(res_embed.status, "ok", res_embed.message)
        self.assertIn("data:image/png;base64,", res_embed.destination.read_text("utf-8"))

        res_trace = convert_image(
            SAMPLE_PNG,
            self.out_dir / "traced",
            ConvertOptions(target_format="SVG", svg_mode="trace", max_dimension=64),
        )
        self.assertEqual(res_trace.status, "ok", res_trace.message)
        self.assertIn("<rect ", res_trace.destination.read_text("utf-8"))

    def test_animated_gif_to_webp_preserves_frames(self) -> None:
        anim_gif = Path(self.tmp.name) / "anim.gif"
        f1 = Image.new("RGBA", (32, 32), (10, 10, 10, 255))
        f2 = Image.new("RGBA", (32, 32), (250, 250, 250, 255))
        f1.save(anim_gif, save_all=True, append_images=[f2], duration=120, loop=0)

        res = convert_image(
            anim_gif,
            self.out_dir,
            ConvertOptions(target_format="WEBP", preserve_animation=True),
        )
        self.assertEqual(res.status, "ok", res.message)
        with Image.open(res.destination) as out_im:
            self.assertTrue(getattr(out_im, "is_animated", False))
            self.assertEqual(out_im.n_frames, 2)

    def test_conflict_policies(self) -> None:
        r1 = convert_image(SAMPLE_PNG, self.out_dir, ConvertOptions(target_format="PNG"))
        self.assertEqual(r1.status, "ok")

        r_skip = convert_image(
            SAMPLE_PNG,
            self.out_dir,
            ConvertOptions(target_format="PNG", conflict_policy="skip"),
        )
        self.assertEqual(r_skip.status, "skipped")

        r_rename = convert_image(
            SAMPLE_PNG,
            self.out_dir,
            ConvertOptions(target_format="PNG", conflict_policy="rename"),
        )
        self.assertEqual(r_rename.status, "ok")
        self.assertEqual(r_rename.destination.name, "forma-icon_1.png")

    def test_collect_and_batch(self) -> None:
        files = collect_input_files([ROOT / "assets"], recursive=False)
        self.assertGreaterEqual(len(files), 3)
        results = convert_batch(
            files[:2],
            self.out_dir,
            ConvertOptions(target_format="WEBP", max_dimension=128),
        )
        self.assertEqual(len(results), 2)
        self.assertTrue(all(r.status == "ok" for r in results))

    def test_any_image_extension_to_pdf_and_merge(self) -> None:
        custom_img = Path(self.tmp.name) / "photo.customimg"
        Image.new("RGBA", (64, 48), (20, 120, 220, 200)).save(custom_img, format="PNG")

        queued = collect_input_files([custom_img, SAMPLE_SVG])
        self.assertEqual(len(queued), 2)

        res_single = convert_image(
            custom_img,
            self.out_dir,
            ConvertOptions(target_format="PDF"),
        )
        self.assertEqual(res_single.status, "ok", res_single.message)
        self.assertTrue(res_single.destination.exists())
        self.assertEqual(res_single.destination.suffix, ".pdf")

        res_merge = merge_images_to_pdf(
            queued,
            self.out_dir,
            ConvertOptions(target_format="PDF", max_dimension=128),
        )
        self.assertEqual(res_merge.status, "ok", res_merge.message)
        self.assertTrue(res_merge.destination.exists())
        self.assertIn("2 page(s)", res_merge.message)

    def test_pdf_to_images_single_and_multipage(self) -> None:
        pdf_path = Path(self.tmp.name) / "multipage.pdf"
        p1 = Image.new("RGB", (120, 80), (200, 40, 40))
        p2 = Image.new("RGB", (120, 80), (40, 200, 40))
        p1.save(pdf_path, format="PDF", save_all=True, append_images=[p2])

        queued = collect_input_files([pdf_path])
        self.assertEqual(queued, [pdf_path])

        res_png = convert_image(
            pdf_path,
            self.out_dir,
            ConvertOptions(target_format="PNG", pdf_scale=1.0),
        )
        self.assertEqual(res_png.status, "ok", res_png.message)
        page1 = self.out_dir / "multipage_page_1.png"
        page2 = self.out_dir / "multipage_page_2.png"
        self.assertTrue(page1.exists())
        self.assertTrue(page2.exists())
        with Image.open(page1) as im1, Image.open(page2) as im2:
            self.assertEqual(im1.size, (120, 80))
            self.assertEqual(im2.size, (120, 80))

    def test_video_compressor_logic_and_ffmpeg(self) -> None:
        v_kbps, a_kbps = calculate_bitrates(target_mb=10.0, duration=60.0, has_audio=True)
        self.assertGreater(v_kbps, 50)
        self.assertEqual(a_kbps, 128)

        with self.assertRaises(ValueError):
            calculate_bitrates(target_mb=0.05, duration=600.0, has_audio=True)

        fake_vid = Path(self.tmp.name) / "clip.mp4"
        fake_vid.write_bytes(b"0")
        self.assertEqual(collect_video_files([fake_vid]), [fake_vid])
        dest, skip = resolve_video_destination(fake_vid, self.out_dir, 25.0, "rename")
        self.assertFalse(skip)
        self.assertEqual(dest.name, "clip_compressed_25MB.mp4")

        import subprocess

        ffmpeg_path, _ = check_ffmpeg_dependencies()
        sample_vid = Path(self.tmp.name) / "sample.mp4"
        subprocess.run(
            [
                ffmpeg_path, "-y",
                "-f", "lavfi", "-i", "testsrc=duration=1:size=160x120:rate=10",
                "-c:v", "libx264", "-pix_fmt", "yuv420p",
                str(sample_vid),
            ],
            check=True,
            capture_output=True,
        )
        res = compress_video(
            sample_vid,
            self.out_dir,
            VideoCompressOptions(target_mb=1.0, codec="h264", preset="ultrafast"),
        )
        self.assertEqual(res.status, "ok", res.message)
        self.assertIsNotNone(res.destination)
        self.assertTrue(res.destination.exists())

    def test_docx_doc_pdf_image_roundtrips(self) -> None:
        from docx import Document

        # Build a rich DOCX with heading, bold text, table, and embedded image
        src_docx = Path(self.tmp.name) / "sample.docx"
        doc = Document()
        doc.add_heading("FORMA Document Test", level=1)
        p = doc.add_paragraph("Regular and ")
        r = p.add_run("bold")
        r.bold = True
        tbl = doc.add_table(rows=2, cols=2)
        tbl.cell(0, 0).text = "Col A"
        tbl.cell(0, 1).text = "Col B"
        tbl.cell(1, 0).text = "1"
        tbl.cell(1, 1).text = "2"
        doc.add_picture(str(SAMPLE_PNG))
        doc.save(str(src_docx))

        self.assertEqual(collect_doc_files([src_docx]), [src_docx])

        # DOCX -> PDF
        r_pdf = convert_document(src_docx, self.out_dir, DocConvertOptions(target_format="PDF"))
        self.assertEqual(r_pdf.status, "ok", r_pdf.message)
        self.assertTrue(r_pdf.destination.exists())
        self.assertGreater(r_pdf.destination.stat().st_size, 1000)

        # DOCX -> PNG
        r_img = convert_document(
            src_docx,
            self.out_dir,
            DocConvertOptions(target_format="PNG", page_scale=1.0),
        )
        self.assertEqual(r_img.status, "ok", r_img.message)
        self.assertTrue(r_img.destination.exists())

        # DOCX -> DOC -> DOCX
        r_doc = convert_document(src_docx, self.out_dir, DocConvertOptions(target_format="DOC"))
        self.assertEqual(r_doc.status, "ok", r_doc.message)
        self.assertTrue(r_doc.destination.exists())

        r_back_docx = convert_document(
            r_doc.destination,
            self.out_dir / "from_doc",
            DocConvertOptions(target_format="DOCX"),
        )
        self.assertEqual(r_back_docx.status, "ok", r_back_docx.message)
        reloaded = Document(str(r_back_docx.destination))
        joined = "\n".join(par.text for par in reloaded.paragraphs)
        self.assertIn("FORMA Document Test", joined)

        # PDF -> DOCX & DOC
        r_pdf_docx = convert_document(
            r_pdf.destination,
            self.out_dir / "from_pdf",
            DocConvertOptions(target_format="DOCX", page_scale=1.0),
        )
        self.assertEqual(r_pdf_docx.status, "ok", r_pdf_docx.message)
        self.assertTrue(r_pdf_docx.destination.exists())

        # Image -> DOCX & Merge Images -> DOC
        r_img_docx = convert_document(
            SAMPLE_PNG,
            self.out_dir / "from_img",
            DocConvertOptions(target_format="DOCX"),
        )
        self.assertEqual(r_img_docx.status, "ok", r_img_docx.message)
        self.assertTrue(r_img_docx.destination.exists())

        r_merge_doc = merge_images_to_doc(
            [SAMPLE_PNG, SAMPLE_SVG],
            self.out_dir / "merged",
            DocConvertOptions(target_format="DOC"),
        )
        self.assertEqual(r_merge_doc.status, "ok", r_merge_doc.message)
        self.assertTrue(r_merge_doc.destination.exists())

    def test_gui_window_instantiates_offscreen(self) -> None:
        import subprocess
        import sys

        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "from PySide6.QtWidgets import QApplication; "
                    "from forma_app import FormaWindow; "
                    "app = QApplication([]); "
                    "w = FormaWindow(); "
                    "assert w.windowTitle() == 'FORMA — Universal Image Converter'; "
                    "assert w.tabs.count() == 3; "
                    "w.close(); w.deleteLater(); app.processEvents()"
                ),
            ],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)


if __name__ == "__main__":
    unittest.main()
