"""Separação de cores e vetorização de máscaras com VTracer."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal, NotRequired, TypedDict
from xml.etree import ElementTree as ET

import numpy as np
from PIL import Image, ImageFilter
import vtracer

from .images import color_layers, inspect_rgba, load_png
from .profiles import get_profile
from .svg_files import SVG_NS, save_svg

SCALES = {"rapida": 1, "equilibrada": 2, "alta": 4}
MIN_AUTO_MERGE_PIXELS = 10
MIN_TONAL_COMPONENT_PIXELS = 16
ColorRole = Literal["dominant", "minor", "transition"]


class ColorReportEntry(TypedDict):
    fill: str
    source_pixels: int
    paths: int
    bbox: list[int] | None
    components: int
    largest_component_pixels: int
    area_fraction: float
    tonal_flattening_risk: bool
    role: ColorRole
    reason: NotRequired[str]
    suggested_merge: NotRequired[str]
    applied_merge: NotRequired[str]
    tonal_layers: NotRequired[list[dict]]


def convert(input_path: str, output_path: str, quality="alta", colors=8, overwrite=False,
            profile="limpo", color_report=True) -> dict:
    source = Path(input_path).expanduser().resolve()
    output = Path(output_path).expanduser().resolve()
    if quality not in SCALES or not 1 <= colors <= 32:
        raise ValueError("Qualidade ou quantidade de cores inválida.")
    settings = get_profile(profile)
    if output.suffix.lower() != ".svg" or output == source:
        raise ValueError("Informe um destino .svg diferente da entrada.")
    if output.exists() and not overwrite:
        raise ValueError(f"O destino já existe: {output}")
    scale = SCALES[quality]
    rgba = load_png(source, scale)
    source_analysis = inspect_rgba(rgba)
    height, width = rgba.shape[:2]
    layers = color_layers(rgba, colors, settings)
    root = ET.Element(f"{{{SVG_NS}}}svg", width=str(width), height=str(height),
                      viewBox=f"0 0 {width} {height}", preserveAspectRatio="xMidYMid meet")
    ET.SubElement(root, f"{{{SVG_NS}}}title").text = source.stem
    group = ET.SubElement(root, f"{{{SVG_NS}}}g", transform=f"scale({1 / scale})")
    layer_reports = [
        (color, alpha, _color_report_entry("#" + "".join(f"{component:02X}" for component in color),
                                           alpha, width, height))
        for color, alpha in layers
    ]
    report_colors = [entry for _, _, entry in layer_reports]
    _classify_report_colors(report_colors)
    with TemporaryDirectory(prefix="png-svg-") as folder:
        bitmap = Path(folder) / "mask.png"
        traced = Path(folder) / "mask.svg"
        for _color, alpha, report_entry in layer_reports:
            fill = _effective_fill(report_entry, settings.merge_transition_colors)
            extra_sublayers = []
            tonal_sublayers = _tonal_sublayers(alpha, source_analysis, report_entry)
            if tonal_sublayers:
                alpha = tonal_sublayers[0]["alpha"]
                extra_sublayers = tonal_sublayers[1:]
            # A ampliação facilita o ajuste dos contornos; não recupera detalhes perdidos.
            _prepare_binary_mask(alpha, scale, settings.mask_smoothing_radius).save(bitmap)
            vtracer.convert_image_to_svg_py(
                str(bitmap), str(traced), colormode="binary", mode="spline",
                filter_speckle=0, corner_threshold=settings.trace.corner_threshold,
                length_threshold=settings.trace.length_threshold,
                max_iterations=settings.trace.max_iterations,
                splice_threshold=settings.trace.splice_threshold,
                path_precision=settings.trace.path_precision,
            )
            for node in ET.parse(traced).getroot().iter():
                if node.tag.rsplit("}", 1)[-1] == "path" and node.get("d"):
                    # Copia somente geometria, sem imagens ou referências.
                    attributes = {k: node.get(k) for k in ("d", "transform", "fill-rule") if node.get(k)}
                    attributes["fill"] = fill
                    ET.SubElement(group, f"{{{SVG_NS}}}path", attributes)
                    report_entry["paths"] += 1
            for sublayer in extra_sublayers:
                target = ET.SubElement(group, f"{{{SVG_NS}}}g",
                                       {"opacity": _format_opacity(sublayer["opacity"])})
                _prepare_binary_mask(sublayer["alpha"], scale, settings.mask_smoothing_radius).save(bitmap)
                vtracer.convert_image_to_svg_py(
                    str(bitmap), str(traced), colormode="binary", mode="spline",
                    filter_speckle=0, corner_threshold=settings.trace.corner_threshold,
                    length_threshold=settings.trace.length_threshold,
                    max_iterations=settings.trace.max_iterations,
                    splice_threshold=settings.trace.splice_threshold,
                    path_precision=settings.trace.path_precision,
                )
                for node in ET.parse(traced).getroot().iter():
                    if node.tag.rsplit("}", 1)[-1] == "path" and node.get("d"):
                        attributes = {k: node.get(k) for k in ("d", "transform", "fill-rule") if node.get(k)}
                        attributes["fill"] = fill
                        ET.SubElement(target, f"{{{SVG_NS}}}path", attributes)
                        report_entry["paths"] += 1
    count = save_svg(root, output, overwrite)
    result = {"output": str(output), "width": width, "height": height,
              "paths": count, "colors": len(layers), "bytes": output.stat().st_size,
              "profile": settings.name}
    if color_report:
        report_path = output.with_suffix(".colors.json")
        _write_color_report(report_path, source, output, settings.name, quality, colors,
                            report_colors, source_analysis)
        result["color_report"] = str(report_path)
    return result


def _color_report_entry(fill: str, alpha: np.ndarray, width: int, height: int) -> ColorReportEntry:
    visible = alpha >= 128
    ys, xs = np.where(visible)
    source_pixels = int(visible.sum())
    components, largest = _component_stats(visible)
    bbox = None
    if source_pixels:
        bbox = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())]
    area = max(1, width * height)
    fraction = source_pixels / area
    role: ColorRole = "dominant" if fraction >= 0.01 else "minor"
    return {
        "fill": fill,
        "source_pixels": source_pixels,
        "paths": 0,
        "bbox": bbox,
        "components": components,
        "largest_component_pixels": largest,
        "area_fraction": round(fraction, 6),
        "tonal_flattening_risk": False,
        "role": role,
    }


def _prepare_binary_mask(alpha: np.ndarray, scale: int, smoothing_radius: float) -> Image.Image:
    mask = Image.fromarray(alpha)
    if scale > 1:
        mask = mask.resize((alpha.shape[1] * scale, alpha.shape[0] * scale), Image.Resampling.LANCZOS)
    if smoothing_radius > 0:
        mask = mask.filter(ImageFilter.GaussianBlur(radius=smoothing_radius))
    binary = np.where(np.asarray(mask) >= 128, 0, 255).astype("uint8")
    return Image.fromarray(binary)


def _tonal_sublayers(alpha: np.ndarray, source_analysis: dict,
                     report_entry: ColorReportEntry) -> list[dict]:
    if not source_analysis.get("has_tonal_alpha"):
        return []
    opaque = _large_components_mask(alpha >= 192, MIN_TONAL_COMPONENT_PIXELS)
    midtone = _large_components_mask((alpha >= 80) & (alpha < 192), MIN_TONAL_COMPONENT_PIXELS)
    if int(opaque.sum()) < 16 or int(midtone.sum()) < 16:
        report_entry["tonal_flattening_risk"] = report_entry["source_pixels"] >= 16
        return []

    opacity = round(float(np.median(alpha[midtone]) / 255), 3)
    report_entry["tonal_flattening_risk"] = False
    report_entry["tonal_layers"] = [{
        "band": "midtone",
        "opacity": opacity,
        "source_pixels": int(midtone.sum()),
    }]
    return [
        {"band": "opaque", "alpha": np.where(opaque, 255, 0).astype("uint8"), "opacity": None},
        {"band": "midtone", "alpha": np.where(midtone, 255, 0).astype("uint8"), "opacity": opacity},
    ]


def _format_opacity(opacity: float) -> str:
    return f"{opacity:.3f}".rstrip("0").rstrip(".")


def _component_stats(mask: np.ndarray) -> tuple[int, int]:
    if not mask.any():
        return 0, 0
    visited = np.zeros(mask.shape, dtype=bool)
    components = 0
    largest = 0
    height, width = mask.shape
    for y, x in np.argwhere(mask):
        y = int(y)
        x = int(x)
        if visited[y, x]:
            continue
        components += 1
        size = 0
        stack = [(y, x)]
        visited[y, x] = True
        while stack:
            cy, cx = stack.pop()
            size += 1
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < height and 0 <= nx < width and mask[ny, nx] and not visited[ny, nx]:
                    visited[ny, nx] = True
                    stack.append((ny, nx))
        largest = max(largest, size)
    return components, largest


def _large_components_mask(mask: np.ndarray, min_pixels: int) -> np.ndarray:
    if not mask.any():
        return np.zeros(mask.shape, dtype=bool)
    kept = np.zeros(mask.shape, dtype=bool)
    visited = np.zeros(mask.shape, dtype=bool)
    height, width = mask.shape
    for y, x in np.argwhere(mask):
        y = int(y)
        x = int(x)
        if visited[y, x]:
            continue
        pixels = []
        stack = [(y, x)]
        visited[y, x] = True
        while stack:
            cy, cx = stack.pop()
            pixels.append((cy, cx))
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < height and 0 <= nx < width and mask[ny, nx] and not visited[ny, nx]:
                    visited[ny, nx] = True
                    stack.append((ny, nx))
        if len(pixels) >= min_pixels:
            for py, px in pixels:
                kept[py, px] = True
    return kept


def _effective_fill(entry: ColorReportEntry, merge_transition_colors: bool) -> str:
    suggested = entry.get("suggested_merge")
    if (merge_transition_colors and entry["role"] == "transition" and suggested
            and entry["source_pixels"] >= MIN_AUTO_MERGE_PIXELS):
        entry["applied_merge"] = suggested
        return suggested
    return entry["fill"]


def _classify_report_colors(colors: list[ColorReportEntry]) -> None:
    dominant = [entry for entry in colors if entry["role"] == "dominant"]
    for entry in colors:
        bbox = entry.get("bbox")
        if not bbox:
            entry["role"] = "minor"
            entry["reason"] = "no visible source pixels"
            continue
        width = bbox[2] - bbox[0] + 1
        height = bbox[3] - bbox[1] + 1
        if entry["role"] == "dominant":
            entry["reason"] = "covers at least 1% of the image"
            continue
        if _has_narrow_shape(width, height) and dominant:
            entry["role"] = "transition"
            entry["reason"] = "small narrow region matched to closest dominant color by RGB distance"
            merge = _nearest_dominant_color(entry["fill"], dominant)
            if merge:
                entry["suggested_merge"] = merge
        elif _has_narrow_shape(width, height):
            entry["role"] = "minor"
            entry["reason"] = "small narrow region with no dominant color for merge"
        else:
            entry["role"] = "minor"
            entry["reason"] = "small solid region without narrow transition shape"


def _has_narrow_shape(width: int, height: int) -> bool:
    return min(width, height) <= 1 and max(width, height) >= 3


def _nearest_dominant_color(fill: str, dominant: list[ColorReportEntry]) -> str | None:
    candidates = [entry["fill"] for entry in dominant if entry["fill"] != fill]
    if not candidates:
        return None
    source = _hex_to_rgb(fill)
    nearest = min(candidates, key=lambda color: _rgb_distance_sq(source, _hex_to_rgb(color)))
    return nearest


def _hex_to_rgb(fill: str) -> tuple[int, int, int]:
    value = fill.lstrip("#")
    return tuple(int(value[index:index + 2], 16) for index in (0, 2, 4))


def _rgb_distance_sq(first: tuple[int, int, int], second: tuple[int, int, int]) -> int:
    return sum((a - b) ** 2 for a, b in zip(first, second))


def _write_color_report(report_path: Path, source: Path, output: Path, profile: str,
                        quality: str, max_colors: int, colors: list[ColorReportEntry],
                        source_analysis: dict | None = None) -> None:
    report = {
        "schema_version": 1,
        "source": str(source),
        "output": str(output),
        "profile": profile,
        "quality": quality,
        "max_colors": max_colors,
        "colors": colors,
    }
    if source_analysis is not None:
        report["source_analysis"] = source_analysis
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
