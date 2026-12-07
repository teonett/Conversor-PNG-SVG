#!/usr/bin/env python3
"""Compara um PNG original com um SVG renderizado de volta para PNG."""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image

VECTOR_PROFILE_THRESHOLDS = {
    "limpo": {
        "max_paths": 80,
        "max_colors": 4,
        "max_bytes": 120_000,
        "max_transition_colors": 0,
        "max_micro_regions": 2,
        "max_narrow_regions": 1,
    },
    "equilibrado": {
        "max_paths": 160,
        "max_colors": 8,
        "max_bytes": 240_000,
        "max_transition_colors": 2,
        "max_micro_regions": 6,
        "max_narrow_regions": 4,
    },
    "fiel": {
        "max_paths": 320,
        "max_colors": 16,
        "max_bytes": 480_000,
        "max_transition_colors": 4,
        "max_micro_regions": 12,
        "max_narrow_regions": 8,
    },
}


def load_rgba(path: Path) -> np.ndarray:
    with Image.open(path) as image:
        return np.array(image.convert("RGBA"))


def compare_arrays(original: np.ndarray, rendered: np.ndarray) -> dict:
    if original.shape != rendered.shape:
        raise ValueError(f"Dimensoes diferentes: {original.shape} != {rendered.shape}")
    original = normalize_transparent_rgb(original)
    rendered = normalize_transparent_rgb(rendered)
    diff = np.abs(original.astype(np.int16) - rendered.astype(np.int16))
    changed = np.any(diff > 0, axis=2)
    transparency_changed = changed & (original[:, :, 3] != rendered[:, :, 3]) & (
        (original[:, :, 3] == 0) | (rendered[:, :, 3] == 0)
    )
    tonal_changed = changed & (original[:, :, 3] != rendered[:, :, 3]) & ~transparency_changed
    edge_changed = changed & _edge_mask(original[:, :, 3] > 0) & ~transparency_changed & ~tonal_changed
    interior_changed = changed & ~edge_changed & ~transparency_changed & ~tonal_changed
    total = changed.size
    return {
        "width": int(original.shape[1]),
        "height": int(original.shape[0]),
        "changed_pixels": int(changed.sum()),
        "changed_percent": round(float(changed.sum() * 100 / total), 4),
        "mean_abs_rgba": round(float(diff.mean()), 4),
        "max_abs_channel": int(diff.max()),
        "changed_edge_pixels": int(edge_changed.sum()),
        "changed_interior_pixels": int(interior_changed.sum()),
        "changed_transparency_pixels": int(transparency_changed.sum()),
        "changed_tonal_pixels": int(tonal_changed.sum()),
    }


def normalize_transparent_rgb(rgba: np.ndarray) -> np.ndarray:
    normalized = rgba.copy()
    normalized[normalized[:, :, 3] == 0, :3] = 0
    return normalized


def write_preview_images(original: np.ndarray, rendered: np.ndarray, folder: Path, stem: str) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    previews = [
        (folder / f"{stem}_original_checker.png", composite_on_checkerboard(original)),
        (folder / f"{stem}_rendered_checker.png", composite_on_checkerboard(rendered)),
        (folder / f"{stem}_original_dark.png", composite_on_background(original, (0, 0, 0))),
        (folder / f"{stem}_rendered_dark.png", composite_on_background(rendered, (0, 0, 0))),
    ]
    paths = []
    for path, array in previews:
        Image.fromarray(array, "RGBA").save(path)
        paths.append(path)
    return paths


def composite_on_checkerboard(rgba: np.ndarray, tile: int = 8) -> np.ndarray:
    height, width = rgba.shape[:2]
    yy, xx = np.indices((height, width))
    light = ((yy // tile + xx // tile) % 2 == 0)
    background = np.where(light[:, :, None], 238, 190).astype(np.uint8)
    return composite_on_background(rgba, background)


def composite_on_background(rgba: np.ndarray, background) -> np.ndarray:
    normalized = normalize_transparent_rgb(rgba).astype(np.float32)
    alpha = normalized[:, :, 3:4] / 255.0
    if isinstance(background, tuple):
        bg = np.zeros_like(normalized[:, :, :3])
        bg[:, :] = background
    else:
        bg = background.astype(np.float32)
    rgb = normalized[:, :, :3] * alpha + bg * (1.0 - alpha)
    return np.dstack([np.rint(rgb).astype(np.uint8), np.full(rgba.shape[:2], 255, dtype=np.uint8)])


def _edge_mask(visible: np.ndarray) -> np.ndarray:
    edge = np.zeros_like(visible, dtype=bool)
    edge[1:, :] |= visible[1:, :] != visible[:-1, :]
    edge[:-1, :] |= visible[:-1, :] != visible[1:, :]
    edge[:, 1:] |= visible[:, 1:] != visible[:, :-1]
    edge[:, :-1] |= visible[:, :-1] != visible[:, 1:]
    return edge & visible


def threshold_failures(report: dict, max_changed_percent=None, max_mean_abs_rgba=None) -> list[str]:
    failures = []
    if max_changed_percent is not None and report["changed_percent"] > max_changed_percent:
        failures.append(f"changed_percent {report['changed_percent']} exceeds limit {max_changed_percent}")
    if max_mean_abs_rgba is not None and report["mean_abs_rgba"] > max_mean_abs_rgba:
        failures.append(f"mean_abs_rgba {report['mean_abs_rgba']} exceeds limit {max_mean_abs_rgba}")
    return failures


def vector_quality_metrics(svg: Path, color_report: Path | None = None) -> dict:
    root = ET.parse(svg).getroot()
    paths = []
    fills = set()
    for element in root.iter():
        if element.tag.rsplit("}", 1)[-1] == "path" and element.get("d", "").strip():
            paths.append(element)
            fill = element.get("fill")
            if fill:
                fills.add(fill)

    metrics = {
        "paths": len(paths),
        "colors": len(fills),
        "bytes": svg.stat().st_size,
        "opacity_groups": sum(
            1 for element in root.iter()
            if element.tag.rsplit("}", 1)[-1] == "g" and element.get("opacity")
        ),
        "transition_colors": 0,
        "minor_colors": 0,
        "micro_regions": 0,
        "narrow_regions": 0,
        "suggested_merges": 0,
        "applied_merges": 0,
        "has_tonal_alpha": False,
        "midtone_alpha_pixels": 0,
        "midtone_alpha_components": 0,
    }
    if color_report is None or not color_report.exists():
        metrics["classification"] = classify_vector_quality(metrics)
        return metrics

    report = json.loads(color_report.read_text(encoding="utf-8"))
    source_analysis = report.get("source_analysis", {})
    midtone = source_analysis.get("alpha_bands", {}).get("midtone", {})
    metrics["has_tonal_alpha"] = bool(source_analysis.get("has_tonal_alpha", False))
    metrics["midtone_alpha_pixels"] = int(midtone.get("pixels", 0))
    metrics["midtone_alpha_components"] = int(midtone.get("components", 0))
    for entry in report.get("colors", []):
        role = entry.get("role")
        if role == "transition":
            metrics["transition_colors"] += 1
        elif role == "minor":
            metrics["minor_colors"] += 1
        if entry.get("suggested_merge"):
            metrics["suggested_merges"] += 1
        if entry.get("applied_merge"):
            metrics["applied_merges"] += 1
        bbox = entry.get("bbox")
        if not bbox:
            continue
        width = bbox[2] - bbox[0] + 1
        height = bbox[3] - bbox[1] + 1
        if min(width, height) <= 1:
            metrics["narrow_regions"] += 1
        if role != "dominant" and (entry.get("source_pixels", 0) <= 16 or min(width, height) <= 1):
            metrics["micro_regions"] += 1
    metrics["classification"] = classify_vector_quality(metrics)
    return metrics


def vector_threshold_failures(metrics: dict, max_paths=None, max_colors=None, max_bytes=None,
                              max_transition_colors=None, max_micro_regions=None,
                              max_narrow_regions=None) -> list[str]:
    limits = [
        ("paths", max_paths),
        ("colors", max_colors),
        ("bytes", max_bytes),
        ("transition_colors", max_transition_colors),
        ("micro_regions", max_micro_regions),
        ("narrow_regions", max_narrow_regions),
    ]
    failures = []
    for key, limit in limits:
        if limit is not None and metrics[key] > limit:
            failures.append(f"{key} {metrics[key]} exceeds limit {limit}")
    return failures


def vector_thresholds_for_profile(profile: str) -> dict:
    try:
        return dict(VECTOR_PROFILE_THRESHOLDS[profile])
    except KeyError:
        raise ValueError(f"Perfil de conversao invalido: {profile}") from None


def classify_vector_quality(metrics: dict) -> str:
    if metrics.get("paths", 0) <= 0 or metrics.get("colors", 0) <= 0:
        return "aproximacao limitada"
    if (
        metrics.get("has_tonal_alpha")
        and metrics.get("midtone_alpha_pixels", 0) > 0
        and metrics.get("opacity_groups", 0) == 0
    ):
        return "achatado"
    if (
        metrics.get("transition_colors", 0) > 2
        or metrics.get("micro_regions", 0) > 6
        or metrics.get("narrow_regions", 0) > 4
    ):
        return "ruidoso"
    if metrics.get("paths", 0) > 320 or metrics.get("bytes", 0) > 480_000:
        return "fiel mas pesado"
    return "limpo e editavel"


def render_svg(svg: Path, png: Path, width: int, height: int) -> None:
    try:
        import cairosvg
    except ImportError:
        raise SystemExit(
            "Instale cairosvg para usar esta ferramenta opcional: "
            "python -m pip install cairosvg"
        ) from None
    cairosvg.svg2png(url=str(svg), write_to=str(png), output_width=width, output_height=height)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compara um PNG original com um SVG renderizado e informa diferencas visuais simples."
    )
    parser.add_argument("png", type=Path, nargs="?", help="PNG original")
    parser.add_argument("svg", type=Path, nargs="?", help="SVG gerado")
    parser.add_argument("--vector", type=Path, help="Calcula apenas metricas vetoriais do SVG informado")
    parser.add_argument("--color-report", type=Path,
                        help="Caminho opcional do .colors.json usado no modo --vector")
    parser.add_argument("--perfil", choices=tuple(VECTOR_PROFILE_THRESHOLDS),
                        help="Aplica thresholds vetoriais do perfil informado no modo --vector")
    parser.add_argument("--json", action="store_true", help="Imprime o relatorio em JSON")
    parser.add_argument("--max-changed-percent", type=float, help="Falha se changed_percent ultrapassar esse limite")
    parser.add_argument("--max-mean-abs-rgba", type=float, help="Falha se mean_abs_rgba ultrapassar esse limite")
    parser.add_argument("--preview-dir", type=Path, help="Pasta para PNGs de conferencia em fundo quadriculado e escuro")
    args = parser.parse_args()
    if args.vector:
        color_report = args.color_report or args.vector.with_suffix(".colors.json")
        report = vector_quality_metrics(args.vector, color_report)
        failures = []
        if args.perfil:
            failures = vector_threshold_failures(report, **vector_thresholds_for_profile(args.perfil))
            report["threshold_profile"] = args.perfil
            report["threshold_failures"] = failures
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            for key, value in report.items():
                print(f"{key}: {value}")
        for failure in failures:
            print(f"FAIL: {failure}", file=sys.stderr)
        return 1 if failures else 0
    if not args.png or not args.svg:
        parser.error("informe o PNG original e o SVG gerado")
    original = load_rgba(args.png)
    with TemporaryDirectory(prefix="png-svg-fidelity-") as folder:
        rendered_path = Path(folder) / "rendered.png"
        render_svg(args.svg, rendered_path, original.shape[1], original.shape[0])
        rendered = load_rgba(rendered_path)
        report = compare_arrays(original, rendered)
        if args.preview_dir:
            paths = write_preview_images(original, rendered, args.preview_dir, args.png.stem)
            report["preview_files"] = [str(path) for path in paths]
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for key, value in report.items():
            print(f"{key}: {value}")
    failures = threshold_failures(report, args.max_changed_percent, args.max_mean_abs_rgba)
    for failure in failures:
        print(f"FAIL: {failure}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
