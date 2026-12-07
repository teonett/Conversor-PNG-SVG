from pathlib import Path
import json
from queue import Queue
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from PIL import Image, ImageDraw

from png_svg.gui import App
from png_svg.profiles import resolve_conversion_options
from png_svg.svg_files import SVG_NS
from png_svg.vectorizer import convert


def svg_fills(path: Path) -> set[str]:
    root = ET.parse(path).getroot()
    return {node.get("fill") for node in root.findall(f".//{{{SVG_NS}}}path")}


class FidelityProfileTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)

    def test_fiel_profile_preserves_small_intentional_color_regions(self):
        source = self.folder / "marca.png"
        output = self.folder / "marca.svg"
        image = Image.new("RGBA", (100, 100), "#FFFFFF")
        draw = ImageDraw.Draw(image)
        draw.rectangle((10, 10, 89, 89), fill="#1A5FB4")
        draw.rectangle((2, 2, 6, 2), fill="#F39200")
        image.save(source)

        result = convert(str(source), str(output), profile="fiel")

        self.assertEqual(result["profile"], "fiel")
        self.assertIn("#F39200", svg_fills(output))

    def test_limpo_profile_keeps_default_conversion_contract(self):
        source = self.folder / "icone.png"
        output = self.folder / "icone.svg"
        image = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rectangle((4, 4, 27, 27), fill="#FFFFFF")
        image.save(source)

        result = convert(str(source), str(output), profile="limpo")

        self.assertEqual(result["profile"], "limpo")
        self.assertEqual(svg_fills(output), {"#FFFFFF"})

    def test_color_report_is_written_by_default(self):
        source = self.folder / "default-report.png"
        output = self.folder / "default-report.svg"
        Image.new("RGBA", (16, 16), "#0033FF").save(source)

        result = convert(str(source), str(output))

        report_path = output.with_suffix(".colors.json")
        self.assertEqual(result["color_report"], str(report_path))
        self.assertTrue(report_path.exists())

    def test_color_report_is_overwritten_after_successful_overwrite(self):
        source = self.folder / "overwrite-report.png"
        output = self.folder / "overwrite-report.svg"
        Image.new("RGBA", (16, 16), "#0033FF").save(source)
        convert(str(source), str(output))
        report_path = output.with_suffix(".colors.json")
        report_path.write_text('{"profile":"stale"}', encoding="utf-8")

        convert(str(source), str(output), overwrite=True, profile="fiel")
        report = json.loads(report_path.read_text(encoding="utf-8"))

        self.assertEqual(report["profile"], "fiel")
        self.assertIn("colors", report)

    def test_cli_accepts_fidelity_profile_option(self):
        source = self.folder / "cli.png"
        Image.new("RGBA", (16, 16), "#F39200").save(source)
        root = Path(__file__).resolve().parent.parent

        result = subprocess.run(
            [sys.executable, str(root / "converter_png_svg.py"), str(source), "--perfil", "fiel"],
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(source.with_suffix(".svg").exists())
        self.assertTrue(source.with_suffix(".colors.json").exists())

    def test_cli_can_write_color_report(self):
        source = self.folder / "cli-report.png"
        Image.new("RGBA", (16, 16), "#0033FF").save(source)
        root = Path(__file__).resolve().parent.parent

        result = subprocess.run(
            [
                sys.executable,
                str(root / "converter_png_svg.py"),
                str(source),
                "--perfil",
                "fiel",
                "--relatorio-cores",
            ],
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(source.with_suffix(".colors.json").exists())

    def test_logo_limpo_preset_maps_to_clean_logo_options(self):
        quality, colors, profile = resolve_conversion_options(
            "rapida",
            32,
            "fiel",
            preset="logo-limpo",
        )

        self.assertEqual((quality, colors, profile), ("alta", 8, "equilibrado"))

    def test_cli_logo_limpo_preset_overrides_technical_options(self):
        source = self.folder / "cli-preset.png"
        Image.new("RGBA", (16, 16), "#0033FF").save(source)
        root = Path(__file__).resolve().parent.parent

        result = subprocess.run(
            [
                sys.executable,
                str(root / "converter_png_svg.py"),
                str(source),
                "--preset",
                "logo-limpo",
                "--qualidade",
                "rapida",
                "--cores",
                "32",
                "--perfil",
                "fiel",
            ],
            capture_output=True,
            text=True,
        )
        report = json.loads(source.with_suffix(".colors.json").read_text(encoding="utf-8"))

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(report["profile"], "equilibrado")
        self.assertEqual(report["quality"], "alta")
        self.assertEqual(report["max_colors"], 8)

    def test_gui_process_passes_selected_fidelity_profile_to_service(self):
        source = self.folder / "gui-profile.png"
        source.write_bytes(b"fake")
        output_folder = self.folder / "out"
        app = App.__new__(App)
        app.events = Queue()

        with patch("png_svg.gui.run_conversion") as run_conversion:
            run_conversion.return_value = {"paths": 1, "colors": 1, "bytes": 123}

            app.process([source], output_folder, "alta", 8, False, "fiel")

        run_conversion.assert_called_once_with(
            source,
            output_folder / "gui-profile.svg",
            "alta",
            8,
            False,
            profile="fiel",
        )

    def test_gui_process_applies_logo_limpo_preset_before_calling_service(self):
        source = self.folder / "gui-preset.png"
        source.write_bytes(b"fake")
        output_folder = self.folder / "out"
        app = App.__new__(App)
        app.events = Queue()

        with patch("png_svg.gui.run_conversion") as run_conversion:
            run_conversion.return_value = {"paths": 1, "colors": 1, "bytes": 123}

            app.process([source], output_folder, "rapida", 32, False, "fiel", "logo-limpo")

        run_conversion.assert_called_once_with(
            source,
            output_folder / "gui-preset.svg",
            "alta",
            8,
            False,
            profile="equilibrado",
        )

    def test_optional_fidelity_report_script_has_help_without_extra_dependencies(self):
        root = Path(__file__).resolve().parent.parent

        result = subprocess.run(
            [sys.executable, str(root / "scripts" / "fidelity_report.py"), "--help"],
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Compara", result.stdout)

    def test_color_report_records_applied_colors_and_regions(self):
        source = self.folder / "marca.png"
        output = self.folder / "marca.svg"
        image = Image.new("RGBA", (40, 20), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rectangle((2, 2, 18, 17), fill="#0033FF")
        draw.rectangle((22, 4, 36, 15), fill="#FF8A16")
        image.save(source)

        result = convert(str(source), str(output), profile="fiel", color_report=True)
        report_path = output.with_suffix(".colors.json")
        report = json.loads(report_path.read_text(encoding="utf-8"))

        self.assertEqual(result["color_report"], str(report_path))
        self.assertEqual(report["source"], str(source.resolve()))
        self.assertEqual(report["output"], str(output.resolve()))
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["profile"], "fiel")
        colors = {entry["fill"]: entry for entry in report["colors"]}
        self.assertEqual(set(colors), {"#0033FF", "#FF8A16"})
        self.assertGreater(colors["#0033FF"]["source_pixels"], colors["#FF8A16"]["source_pixels"])
        self.assertGreaterEqual(colors["#0033FF"]["paths"], 1)
        self.assertEqual(colors["#0033FF"]["bbox"], [2, 2, 18, 17])
        self.assertEqual(colors["#0033FF"]["role"], "dominant")

    def test_color_report_marks_narrow_minor_color_as_transition(self):
        source = self.folder / "transicao.png"
        output = self.folder / "transicao.svg"
        image = Image.new("RGBA", (100, 50), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rectangle((5, 5, 69, 44), fill="#0033FF")
        draw.rectangle((72, 5, 94, 44), fill="#FF8A16")
        draw.line((71, 10, 71, 39), fill="#BB7354", width=1)
        image.save(source)

        convert(str(source), str(output), profile="fiel")
        report = json.loads(output.with_suffix(".colors.json").read_text(encoding="utf-8"))
        colors = {entry["fill"]: entry for entry in report["colors"]}

        self.assertEqual(colors["#BB7354"]["role"], "transition")
        self.assertEqual(colors["#BB7354"]["suggested_merge"], "#FF8A16")
        self.assertIn("narrow", colors["#BB7354"]["reason"])
        self.assertIn("RGB distance", colors["#BB7354"]["reason"])

    def test_color_report_keeps_small_solid_region_as_minor(self):
        source = self.folder / "minor-solid.png"
        output = self.folder / "minor-solid.svg"
        image = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rectangle((10, 10, 89, 39), fill="#0033FF")
        draw.rectangle((20, 60, 21, 61), fill="#BB7354")
        image.save(source)

        convert(str(source), str(output), profile="fiel")
        report = json.loads(output.with_suffix(".colors.json").read_text(encoding="utf-8"))
        colors = {entry["fill"]: entry for entry in report["colors"]}

        self.assertEqual(colors["#BB7354"]["role"], "minor")
        self.assertNotIn("suggested_merge", colors["#BB7354"])
        self.assertIn("solid", colors["#BB7354"]["reason"])

    def test_color_report_does_not_suggest_merge_without_dominant_color(self):
        source = self.folder / "no-dominant.png"
        output = self.folder / "no-dominant.svg"
        image = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.line((20, 20, 20, 69), fill="#BB7354", width=1)
        image.save(source)

        convert(str(source), str(output), profile="fiel")
        report = json.loads(output.with_suffix(".colors.json").read_text(encoding="utf-8"))
        color = report["colors"][0]

        self.assertEqual(color["role"], "minor")
        self.assertNotIn("suggested_merge", color)
        self.assertIn("no dominant", color["reason"])

    def test_color_report_includes_reason_for_all_color_roles(self):
        source = self.folder / "reasons.png"
        output = self.folder / "reasons.svg"
        image = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rectangle((10, 10, 89, 39), fill="#0033FF")
        draw.line((90, 10, 90, 39), fill="#BB7354", width=1)
        draw.rectangle((20, 60, 21, 61), fill="#FF8A16")
        image.save(source)

        convert(str(source), str(output), profile="fiel")
        report = json.loads(output.with_suffix(".colors.json").read_text(encoding="utf-8"))

        self.assertEqual({entry["role"] for entry in report["colors"]}, {"dominant", "transition", "minor"})
        for entry in report["colors"]:
            self.assertIn("reason", entry)
            self.assertTrue(entry["reason"])


if __name__ == "__main__":
    unittest.main()
