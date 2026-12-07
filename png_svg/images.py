"""Leitura de PNG e identificação da paleta visível."""
from pathlib import Path
from collections import deque
import warnings

import numpy as np
from PIL import Image

from .profiles import ConversionProfile, get_profile

MAX_PIXELS = 20_000_000
MAX_SCALED_PIXELS = 32_000_000
MIN_TONAL_ALPHA_PIXELS = 16


def load_png(path: Path, scale: int) -> np.ndarray:
    if not path.is_file():
        raise ValueError(f"Arquivo não encontrado: {path}")
    if path.suffix.lower() != ".png":
        raise ValueError("A entrada deve ter extensão .png.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(path) as image:
            if image.format != "PNG":
                raise ValueError("O conteúdo do arquivo não é um PNG.")
            if getattr(image, "n_frames", 1) != 1:
                raise ValueError("PNG animado não é suportado; exporte um único quadro.")
            w, h = image.size
            if w * h > MAX_PIXELS or w * h * scale * scale > MAX_SCALED_PIXELS:
                raise ValueError("Imagem acima do limite de pixels. Reduza a qualidade ou a resolução.")
            image.verify()
        with Image.open(path) as image:
            image.load()
            return np.array(image.convert("RGBA"))


def inspect_png(path: Path) -> dict:
    """Return a compact RGBA/alpha summary used by quality reports."""
    return inspect_rgba(load_png(path, 1))


def inspect_rgba(rgba: np.ndarray) -> dict:
    height, width = rgba.shape[:2]
    alpha = rgba[:, :, 3]
    visible = alpha > 0
    bands = {
        "opaque": alpha >= 192,
        "midtone": (alpha >= 80) & (alpha < 192),
        "edge_antialias": (alpha > 0) & (alpha < 80),
        "transparent": alpha == 0,
    }
    alpha_bands = {
        name: _band_summary(mask)
        for name, mask in bands.items()
    }
    has_tonal_alpha = (
        alpha_bands["opaque"]["pixels"] >= MIN_TONAL_ALPHA_PIXELS
        and alpha_bands["midtone"]["pixels"] >= MIN_TONAL_ALPHA_PIXELS
        and alpha_bands["midtone"]["components"] <= max(1, alpha_bands["midtone"]["pixels"] // 8)
    )
    return {
        "width": int(width),
        "height": int(height),
        "total_pixels": int(width * height),
        "visible_pixels": int(visible.sum()),
        "unique_alpha_values": int(np.unique(alpha).size),
        "alpha_bands": alpha_bands,
        "has_tonal_alpha": bool(has_tonal_alpha),
    }


def _band_summary(mask: np.ndarray) -> dict:
    pixels = int(mask.sum())
    components, largest = _component_stats(mask)
    return {
        "pixels": pixels,
        "components": components,
        "largest_component_pixels": largest,
    }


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
        queue = deque([(y, x)])
        visited[y, x] = True
        while queue:
            cy, cx = queue.popleft()
            size += 1
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < height and 0 <= nx < width and mask[ny, nx] and not visited[ny, nx]:
                    visited[ny, nx] = True
                    queue.append((ny, nx))
        largest = max(largest, size)
    return components, largest


def color_layers(rgba: np.ndarray, max_colors: int, profile: str | ConversionProfile = "limpo") -> list:
    """Quantiza cores e mantém a cor original mais frequente em cada grupo."""
    settings = get_profile(profile)
    visible = rgba[:, :, 3] >= 128
    if not visible.any():
        raise ValueError("A imagem não contém pixels com opacidade igual ou superior a 50%.")
    rgb = rgba[:, :, :3]
    visible_rgb = rgb[visible]
    if settings.exact_color_limit and len(visible_rgb) <= settings.exact_scan_pixels:
        exact_colors, exact_counts = np.unique(visible_rgb, axis=0, return_counts=True)
        if len(exact_colors) <= min(max_colors, settings.exact_color_limit):
            order = np.argsort(exact_counts)[::-1]
            palette = [tuple(int(x) for x in exact_colors[index]) for index in order]
            return _layers_for_palette(rgba, rgb, visible, palette)
    # Pixels opacos evitam transformar franjas de antialias em cores extras.
    # Uma arte inteiramente semitransparente usa a região visível como alternativa.
    opaque = rgba[:, :, 3] == 255
    sample = rgb[opaque] if opaque.any() else rgb[visible]
    # Amostragem determinística limita memória durante a descoberta das cores.
    sample = sample[::max(1, (len(sample) + settings.sample_limit - 1) // settings.sample_limit)]
    quantized = Image.fromarray(sample.reshape(1, -1, 3)).quantize(
        colors=max_colors, method=Image.Quantize.MEDIANCUT,
        dither=Image.Dither.NONE,
    )
    labels = np.array(quantized).reshape(-1)
    candidates = []
    for count, index in quantized.getcolors():
        members = sample[labels == index]
        colors, counts = np.unique(members, axis=0, return_counts=True)
        modal = colors[counts.argmax()]
        candidates.append((count, tuple(int(x) for x in modal)))
    palette = []
    minimum_count = max(1, int(len(sample) * settings.min_color_fraction))
    for count, color in sorted(candidates, key=lambda x: x[0], reverse=True):
        if palette and count < minimum_count:
            continue
        if all(sum((a - b) ** 2 for a, b in zip(color, other)) > settings.merge_distance_sq for other in palette):
            palette.append(color)
    return _layers_for_palette(rgba, rgb, visible, palette)


def _layers_for_palette(rgba: np.ndarray, rgb: np.ndarray, visible: np.ndarray, palette: list) -> list:
    pixels = rgb.reshape(-1, 3)
    assignments = np.empty(len(pixels), dtype=np.uint16)
    for start in range(0, len(pixels), 131_072):
        block = pixels[start:start + 131_072].astype(np.int32)
        distances = np.stack([np.sum((block - c) ** 2, axis=1) for c in palette], axis=1)
        assignments[start:start + len(block)] = distances.argmin(axis=1)
    assignments = assignments.reshape(visible.shape)
    layers = []
    for index, color in enumerate(palette):
        selected = assignments == index
        if (selected & visible).any():
            layers.append((color, np.where(selected, rgba[:, :, 3], 0).astype("uint8")))
    return layers
