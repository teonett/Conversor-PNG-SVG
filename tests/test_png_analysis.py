from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from xml.etree import ElementTree as ET

from PIL import Image, ImageDraw

from png_svg.images import inspect_png
from png_svg.vectorizer import convert


class PngAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)

    def test_inspect_png_reports_alpha_bands_and_components(self):
        source = self.folder / "alpha-bands.png"
        image = Image.new("RGBA", (20, 10), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rectangle((1, 1, 8, 8), fill=(0, 51, 255, 255))
        draw.rectangle((11, 1, 18, 8), fill=(0, 51, 255, 128))
        image.save(source)

        report = inspect_png(source)

        self.assertEqual(report["width"], 20)
        self.assertEqual(report["height"], 10)
        self.assertEqual(report["visible_pixels"], 128)
        self.assertEqual(report["alpha_bands"]["opaque"]["pixels"], 64)
        self.assertEqual(report["alpha_bands"]["midtone"]["pixels"], 64)
        self.assertEqual(report["alpha_bands"]["opaque"]["components"], 1)
        self.assertEqual(report["alpha_bands"]["midtone"]["components"], 1)
        self.assertTrue(report["has_tonal_alpha"])

    def test_convert_persists_source_analysis_in_color_report(self):
        source = self.folder / "report-analysis.png"
        output = self.folder / "report-analysis.svg"
        image = Image.new("RGBA", (20, 10), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rectangle((1, 1, 8, 8), fill=(0, 51, 255, 255))
        draw.rectangle((11, 1, 18, 8), fill=(0, 51, 255, 128))
        image.save(source)

        convert(str(source), str(output), profile="fiel", colors=4)

        color_report = json.loads(output.with_suffix(".colors.json").read_text(encoding="utf-8"))
        self.assertTrue(color_report["source_analysis"]["has_tonal_alpha"])
        self.assertEqual(color_report["source_analysis"]["alpha_bands"]["midtone"]["components"], 1)

    def test_convert_preserves_large_midtone_alpha_as_svg_opacity_layer(self):
        source = self.folder / "tonal-alpha.png"
        output = self.folder / "tonal-alpha.svg"
        image = Image.new("RGBA", (24, 12), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rectangle((1, 1, 10, 10), fill=(0, 51, 255, 255))
        draw.rectangle((13, 1, 22, 10), fill=(0, 51, 255, 128))
        image.save(source)

        convert(str(source), str(output), profile="fiel", colors=4)

        root = ET.parse(output).getroot()
        opacities = {
            node.get("opacity")
            for node in root.iter()
            if node.tag.rsplit("}", 1)[-1] in {"g", "path"} and node.get("opacity")
        }
        color_report = json.loads(output.with_suffix(".colors.json").read_text(encoding="utf-8"))
        tonal_layers = [
            layer
            for entry in color_report["colors"]
            for layer in entry.get("tonal_layers", [])
        ]

        self.assertIn("0.502", opacities)
        self.assertIn(
            {"band": "midtone", "opacity": 0.502, "source_pixels": 100},
            tonal_layers,
        )
        self.assertFalse(color_report["colors"][0]["tonal_flattening_risk"])

    def test_convert_filters_tiny_midtone_alpha_components_from_tonal_layer(self):
        source = self.folder / "tonal-alpha-noise.png"
        output = self.folder / "tonal-alpha-noise.svg"
        image = Image.new("RGBA", (24, 12), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rectangle((1, 1, 10, 10), fill=(0, 51, 255, 255))
        draw.rectangle((13, 1, 22, 10), fill=(0, 51, 255, 128))
        draw.point((0, 0), fill=(0, 51, 255, 128))
        image.save(source)

        convert(str(source), str(output), profile="fiel", colors=4)

        color_report = json.loads(output.with_suffix(".colors.json").read_text(encoding="utf-8"))
        tonal_layers = [
            layer
            for entry in color_report["colors"]
            for layer in entry.get("tonal_layers", [])
        ]

        self.assertIn(
            {"band": "midtone", "opacity": 0.502, "source_pixels": 100},
            tonal_layers,
        )
        self.assertNotIn(
            {"band": "midtone", "opacity": 0.502, "source_pixels": 101},
            tonal_layers,
        )

    def test_color_report_records_component_stats_per_color(self):
        source = self.folder / "component-stats.png"
        output = self.folder / "component-stats.svg"
        image = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rectangle((1, 1, 2, 2), fill=(0, 51, 255, 255))
        draw.rectangle((5, 5, 8, 8), fill=(0, 51, 255, 255))
        image.save(source)

        convert(str(source), str(output), profile="fiel", colors=4)

        color_report = json.loads(output.with_suffix(".colors.json").read_text(encoding="utf-8"))
        blue = color_report["colors"][0]
        self.assertEqual(blue["components"], 2)
        self.assertEqual(blue["largest_component_pixels"], 16)
        self.assertEqual(blue["area_fraction"], 0.2)


if __name__ == "__main__":
    unittest.main()
