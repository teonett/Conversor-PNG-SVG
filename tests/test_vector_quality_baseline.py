import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET

from PIL import Image, ImageDraw

from png_svg.svg_files import SVG_NS, validate_svg
from png_svg.vectorizer import convert
from scripts.fidelity_report import classify_vector_quality, vector_quality_metrics, vector_threshold_failures
from scripts.fidelity_report import vector_thresholds_for_profile


def _svg_fills(path: Path) -> set[str]:
    root = ET.parse(path).getroot()
    return {node.get("fill") for node in root.findall(f".//{{{SVG_NS}}}path")}


class VectorQualityBaselineTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)

    def test_vector_quality_metrics_counts_paths_colors_transitions_and_micro_regions(self):
        svg = self.folder / "quality.svg"
        svg.write_text(
            f"""<?xml version="1.0" encoding="utf-8"?>
<svg xmlns="{SVG_NS}" viewBox="0 0 20 20">
  <path d="M0 0H10V10H0Z" fill="#0033FF" />
  <path d="M11 0H11V10H11Z" fill="#BB7354" />
</svg>
""",
            encoding="utf-8",
        )
        report = self.folder / "quality.colors.json"
        report.write_text(
            json.dumps(
                {
                    "colors": [
                        {
                            "fill": "#0033FF",
                            "source_pixels": 100,
                            "paths": 1,
                            "bbox": [0, 0, 9, 9],
                            "role": "dominant",
                        },
                        {
                            "fill": "#BB7354",
                            "source_pixels": 10,
                            "paths": 1,
                            "bbox": [11, 0, 11, 9],
                            "role": "transition",
                            "suggested_merge": "#0033FF",
                            "applied_merge": "#0033FF",
                        },
                    ]
                }
            ),
            encoding="utf-8",
        )

        metrics = vector_quality_metrics(svg, report)

        self.assertEqual(metrics["paths"], 2)
        self.assertEqual(metrics["colors"], 2)
        self.assertEqual(metrics["transition_colors"], 1)
        self.assertEqual(metrics["micro_regions"], 1)
        self.assertEqual(metrics["suggested_merges"], 1)
        self.assertEqual(metrics["applied_merges"], 1)
        self.assertEqual(metrics["classification"], "limpo e editavel")
        self.assertGreater(metrics["bytes"], 0)

    def test_vector_quality_metrics_includes_source_alpha_analysis(self):
        svg = self.folder / "alpha-analysis.svg"
        svg.write_text(
            f"""<?xml version="1.0" encoding="utf-8"?>
<svg xmlns="{SVG_NS}" viewBox="0 0 20 10">
  <path d="M1 1H8V8H1Z" fill="#0033FF" />
</svg>
""",
            encoding="utf-8",
        )
        report = self.folder / "alpha-analysis.colors.json"
        report.write_text(
            json.dumps(
                {
                    "source_analysis": {
                        "has_tonal_alpha": True,
                        "alpha_bands": {
                            "midtone": {"pixels": 64, "components": 1, "largest_component_pixels": 64}
                        },
                    },
                    "colors": [],
                }
            ),
            encoding="utf-8",
        )

        metrics = vector_quality_metrics(svg, report)

        self.assertTrue(metrics["has_tonal_alpha"])
        self.assertEqual(metrics["midtone_alpha_components"], 1)

    def test_vector_threshold_failures_reports_exceeded_limits(self):
        metrics = {
            "paths": 12,
            "colors": 4,
            "bytes": 4096,
            "transition_colors": 2,
            "micro_regions": 3,
            "narrow_regions": 2,
            "suggested_merges": 1,
        }

        failures = vector_threshold_failures(
            metrics,
            max_paths=10,
            max_colors=3,
            max_transition_colors=1,
            max_micro_regions=2,
            max_narrow_regions=1,
            max_bytes=2048,
        )

        self.assertEqual(
            failures,
            [
                "paths 12 exceeds limit 10",
                "colors 4 exceeds limit 3",
                "bytes 4096 exceeds limit 2048",
                "transition_colors 2 exceeds limit 1",
                "micro_regions 3 exceeds limit 2",
                "narrow_regions 2 exceeds limit 1",
            ],
        )

    def test_vector_threshold_failures_accepts_metrics_within_limits(self):
        metrics = {
            "paths": 4,
            "colors": 2,
            "bytes": 1024,
            "transition_colors": 0,
            "micro_regions": 0,
            "narrow_regions": 0,
            "suggested_merges": 0,
        }

        failures = vector_threshold_failures(
            metrics,
            max_paths=10,
            max_colors=3,
            max_transition_colors=1,
            max_micro_regions=2,
            max_narrow_regions=1,
            max_bytes=2048,
        )

        self.assertEqual(failures, [])

    def test_vector_thresholds_for_profile_are_progressively_more_permissive(self):
        clean = vector_thresholds_for_profile("limpo")
        balanced = vector_thresholds_for_profile("equilibrado")
        faithful = vector_thresholds_for_profile("fiel")

        self.assertLess(clean["max_paths"], balanced["max_paths"])
        self.assertLess(balanced["max_paths"], faithful["max_paths"])
        self.assertLessEqual(clean["max_colors"], balanced["max_colors"])
        self.assertLessEqual(balanced["max_colors"], faithful["max_colors"])
        self.assertEqual(clean["max_transition_colors"], 0)

    def test_classify_vector_quality_names_clean_noisy_heavy_flattened_and_limited_results(self):
        base = {
            "paths": 12,
            "colors": 3,
            "bytes": 4096,
            "transition_colors": 0,
            "micro_regions": 0,
            "narrow_regions": 0,
            "has_tonal_alpha": False,
            "midtone_alpha_pixels": 0,
            "opacity_groups": 0,
        }

        self.assertEqual(classify_vector_quality(base), "limpo e editavel")
        self.assertEqual(classify_vector_quality({**base, "micro_regions": 8}), "ruidoso")
        self.assertEqual(classify_vector_quality({**base, "paths": 420}), "fiel mas pesado")
        self.assertEqual(
            classify_vector_quality({**base, "has_tonal_alpha": True, "midtone_alpha_pixels": 64}),
            "achatado",
        )
        self.assertEqual(classify_vector_quality({**base, "paths": 0}), "aproximacao limitada")

    def test_synthetic_edge_baseline_converts_all_profiles_with_quality_metrics(self):
        source = self.folder / "antialias-edge.png"
        base = Image.new("RGBA", (192, 192), (0, 0, 0, 0))
        draw = ImageDraw.Draw(base)
        draw.rectangle((28, 28, 164, 164), fill="#0033FF")
        draw.rectangle((72, 72, 120, 120), fill=(0, 0, 0, 0))
        image = base.resize((48, 48), Image.Resampling.LANCZOS)
        image.save(source)

        for profile in ("limpo", "equilibrado", "fiel"):
            with self.subTest(profile=profile):
                output = self.folder / f"antialias-edge-{profile}.svg"

                result = convert(str(source), str(output), profile=profile)
                metrics = vector_quality_metrics(output, output.with_suffix(".colors.json"))

                self.assertEqual(result["profile"], profile)
                self.assertGreater(validate_svg(output), 0)
                self.assertGreater(metrics["paths"], 0)
                self.assertGreaterEqual(metrics["colors"], 1)
                self.assertGreater(metrics["bytes"], 0)

    def test_right_angle_baseline_keeps_single_solid_color(self):
        source = self.folder / "right-angle.png"
        output = self.folder / "right-angle.svg"
        image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rectangle((8, 8, 55, 23), fill="#0033FF")
        draw.rectangle((8, 8, 23, 55), fill="#0033FF")
        image.save(source)

        convert(str(source), str(output), profile="fiel", colors=4)
        metrics = vector_quality_metrics(output, output.with_suffix(".colors.json"))

        self.assertEqual(_svg_fills(output), {"#0033FF"})
        self.assertEqual(metrics["colors"], 1)
        self.assertEqual(metrics["transition_colors"], 0)

    def test_narrow_edge_noise_baseline_records_transition_metrics(self):
        source = self.folder / "narrow-edge-noise.png"
        output = self.folder / "narrow-edge-noise.svg"
        image = Image.new("RGBA", (100, 50), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rectangle((5, 5, 69, 44), fill="#0033FF")
        draw.rectangle((72, 5, 94, 44), fill="#FF8A16")
        draw.line((71, 10, 71, 39), fill="#BB7354", width=1)
        image.save(source)

        convert(str(source), str(output), profile="fiel", colors=4)
        metrics = vector_quality_metrics(output, output.with_suffix(".colors.json"))

        self.assertGreaterEqual(metrics["transition_colors"], 1)
        self.assertGreaterEqual(metrics["narrow_regions"], 1)
        self.assertGreaterEqual(metrics["suggested_merges"], 1)

    def test_fiel_profile_merges_narrow_transition_color_in_svg_output(self):
        source = self.folder / "merged-transition.png"
        output = self.folder / "merged-transition.svg"
        image = Image.new("RGBA", (100, 50), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rectangle((5, 5, 69, 44), fill="#0033FF")
        draw.rectangle((72, 5, 94, 44), fill="#FF8A16")
        draw.line((71, 10, 71, 39), fill="#BB7354", width=1)
        image.save(source)

        convert(str(source), str(output), profile="fiel", colors=4)
        report = json.loads(output.with_suffix(".colors.json").read_text(encoding="utf-8"))
        transition = next(entry for entry in report["colors"] if entry["fill"] == "#BB7354")

        self.assertEqual(transition["role"], "transition")
        self.assertEqual(transition["suggested_merge"], "#FF8A16")
        self.assertEqual(transition["applied_merge"], "#FF8A16")
        self.assertNotIn("#BB7354", _svg_fills(output))
        self.assertIn("#FF8A16", _svg_fills(output))

    def test_fiel_profile_preserves_small_real_detail_in_quality_baseline(self):
        source = self.folder / "small-real-detail.png"
        output = self.folder / "small-real-detail.svg"
        image = Image.new("RGBA", (96, 64), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rectangle((8, 8, 87, 55), fill="#0033FF")
        draw.rectangle((4, 4, 8, 4), fill="#F39200")
        image.save(source)

        convert(str(source), str(output), profile="fiel", colors=4)
        metrics = vector_quality_metrics(output, output.with_suffix(".colors.json"))

        self.assertIn("#F39200", _svg_fills(output))
        self.assertGreaterEqual(metrics["colors"], 2)
        self.assertGreaterEqual(metrics["paths"], 2)


if __name__ == "__main__":
    unittest.main()
