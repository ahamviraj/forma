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
