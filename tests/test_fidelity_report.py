import unittest
from pathlib import Path
import json
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

from png_svg.svg_files import SVG_NS
from scripts.fidelity_report import compare_arrays, threshold_failures, write_preview_images


class FidelityReportTests(unittest.TestCase):
    def test_threshold_failures_accepts_report_within_limits(self):
        report = {"changed_percent": 0.25, "mean_abs_rgba": 1.5}

        failures = threshold_failures(
            report,
            max_changed_percent=0.5,
            max_mean_abs_rgba=2.0,
        )

        self.assertEqual(failures, [])

    def test_threshold_failures_reports_exceeded_limits(self):
        report = {"changed_percent": 1.25, "mean_abs_rgba": 4.5}

        failures = threshold_failures(
            report,
            max_changed_percent=1.0,
            max_mean_abs_rgba=4.0,
        )

        self.assertEqual(
            failures,
            [
                "changed_percent 1.25 exceeds limit 1.0",
                "mean_abs_rgba 4.5 exceeds limit 4.0",
            ],
        )

    def test_compare_arrays_ignores_rgb_when_alpha_is_zero(self):
        original = np.array([[[255, 0, 0, 0]]], dtype=np.uint8)
        rendered = np.array([[[0, 255, 0, 0]]], dtype=np.uint8)

        report = compare_arrays(original, rendered)

        self.assertEqual(report["changed_pixels"], 0)
        self.assertEqual(report["mean_abs_rgba"], 0.0)

    def test_compare_arrays_classifies_difference_regions(self):
        original = np.zeros((7, 7, 4), dtype=np.uint8)
        rendered = original.copy()
        original[1:6, 1:6] = [0, 51, 255, 255]
        rendered[1:6, 1:6] = [0, 51, 255, 255]
        rendered[1, 3] = [255, 0, 0, 255]
        rendered[3, 4] = [255, 0, 0, 255]
        rendered[1, 1] = [0, 51, 255, 0]
        rendered[3, 3] = [0, 51, 255, 128]

        report = compare_arrays(original, rendered)

        self.assertEqual(report["changed_pixels"], 4)
        self.assertEqual(report["changed_edge_pixels"], 1)
        self.assertEqual(report["changed_interior_pixels"], 1)
        self.assertEqual(report["changed_transparency_pixels"], 1)
        self.assertEqual(report["changed_tonal_pixels"], 1)

    def test_write_preview_images_creates_checkerboard_and_dark_pngs(self):
        original = np.array(
            [
                [[0, 51, 255, 255], [255, 0, 0, 0]],
                [[0, 51, 255, 128], [0, 0, 0, 0]],
            ],
            dtype=np.uint8,
        )
        rendered = original.copy()
        with TemporaryDirectory() as folder:
            paths = write_preview_images(original, rendered, Path(folder), "sample")

            self.assertEqual(
                sorted(path.name for path in paths),
                [
                    "sample_original_checker.png",
                    "sample_original_dark.png",
                    "sample_rendered_checker.png",
                    "sample_rendered_dark.png",
                ],
            )
            for path in paths:
                self.assertTrue(path.exists())
                with Image.open(path) as image:
                    self.assertEqual(image.mode, "RGBA")

    def test_cli_can_emit_vector_quality_json_without_rendering_svg(self):
        with TemporaryDirectory() as folder:
            root = Path(__file__).resolve().parent.parent
            svg = Path(folder) / "quality.svg"
            svg.write_text(
                f"""<?xml version="1.0" encoding="utf-8"?>
<svg xmlns="{SVG_NS}" viewBox="0 0 20 20">
  <path d="M0 0H10V10H0Z" fill="#0033FF" />
</svg>
""",
                encoding="utf-8",
            )
            report = svg.with_suffix(".colors.json")
            report.write_text(json.dumps({"colors": []}), encoding="utf-8")

            result = subprocess.run(
                [
                    sys.executable,
                    str(root / "scripts" / "fidelity_report.py"),
                    "--vector",
                    str(svg),
                    "--json",
                ],
                capture_output=True,
                text=True,
            )
            payload = json.loads(result.stdout)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(payload["paths"], 1)
            self.assertEqual(payload["colors"], 1)
            self.assertEqual(payload["classification"], "limpo e editavel")

    def test_cli_vector_profile_thresholds_return_failure_when_exceeded(self):
        with TemporaryDirectory() as folder:
            root = Path(__file__).resolve().parent.parent
            svg = Path(folder) / "noisy.svg"
            paths = "\n".join(
                f'  <path d="M{i} 0H{i + 1}V1H{i}Z" fill="#0033FF" />'
                for i in range(81)
            )
            svg.write_text(
                f"""<?xml version="1.0" encoding="utf-8"?>
<svg xmlns="{SVG_NS}" viewBox="0 0 100 10">
{paths}
</svg>
""",
                encoding="utf-8",
            )

            result = subprocess.run(
                [
                    sys.executable,
                    str(root / "scripts" / "fidelity_report.py"),
                    "--vector",
                    str(svg),
                    "--perfil",
                    "limpo",
                ],
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 1)
            self.assertIn("paths 81 exceeds limit 80", result.stderr)

    def test_cli_vector_accepts_explicit_color_report_path(self):
        with TemporaryDirectory() as folder:
            root = Path(__file__).resolve().parent.parent
            svg = Path(folder) / "quality.svg"
            svg.write_text(
                f"""<?xml version="1.0" encoding="utf-8"?>
<svg xmlns="{SVG_NS}" viewBox="0 0 20 10">
  <path d="M1 1H8V8H1Z" fill="#0033FF" />
</svg>
""",
                encoding="utf-8",
            )
            report = Path(folder) / "reports" / "quality-report.json"
            report.parent.mkdir()
            report.write_text(
                json.dumps(
                    {
                        "source_analysis": {
                            "has_tonal_alpha": True,
                            "alpha_bands": {
                                "midtone": {"pixels": 64, "components": 1}
                            },
                        },
                        "colors": [],
                    }
                ),
                encoding="utf-8",
            )

            result = subprocess.run(
                [
                    sys.executable,
                    str(root / "scripts" / "fidelity_report.py"),
                    "--vector",
                    str(svg),
                    "--color-report",
                    str(report),
                    "--json",
                ],
                capture_output=True,
                text=True,
            )
            payload = json.loads(result.stdout)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(payload["has_tonal_alpha"])
            self.assertEqual(payload["midtone_alpha_pixels"], 64)


if __name__ == "__main__":
    unittest.main()
