"""Perfis de conversao e fidelidade visual."""
from dataclasses import dataclass


@dataclass(frozen=True)
class TraceSettings:
    corner_threshold: int
    length_threshold: int
    max_iterations: int
    splice_threshold: int
    path_precision: int


@dataclass(frozen=True)
class ConversionProfile:
    name: str
    exact_color_limit: int
    exact_scan_pixels: int
    sample_limit: int
    min_color_fraction: float
    merge_distance_sq: int
    mask_smoothing_radius: float
    merge_transition_colors: bool
    trace: TraceSettings


@dataclass(frozen=True)
class ConversionPreset:
    name: str
    quality: str
    colors: int
    profile: str


PROFILES = {
    "limpo": ConversionProfile(
        name="limpo",
        exact_color_limit=0,
        exact_scan_pixels=0,
        sample_limit=200_000,
        min_color_fraction=0.001,
        merge_distance_sq=144,
        mask_smoothing_radius=0.0,
        merge_transition_colors=False,
        trace=TraceSettings(10, 1, 10, 20, 3),
    ),
    "equilibrado": ConversionProfile(
        name="equilibrado",
        exact_color_limit=16,
        exact_scan_pixels=300_000,
        sample_limit=300_000,
        min_color_fraction=0.0005,
        merge_distance_sq=64,
        mask_smoothing_radius=0.6,
        merge_transition_colors=True,
        trace=TraceSettings(8, 1, 12, 15, 4),
    ),
    "fiel": ConversionProfile(
        name="fiel",
        exact_color_limit=32,
        exact_scan_pixels=500_000,
        sample_limit=500_000,
        min_color_fraction=0.0,
        merge_distance_sq=16,
        mask_smoothing_radius=0.8,
        merge_transition_colors=True,
        trace=TraceSettings(5, 1, 16, 10, 4),
    ),
}

PRESETS = {
    "logo-limpo": ConversionPreset(
        name="logo-limpo",
        quality="alta",
        colors=8,
        profile="equilibrado",
    ),
}


def profile_names() -> tuple[str, ...]:
    return tuple(PROFILES)


def preset_names() -> tuple[str, ...]:
    return tuple(PRESETS)


def get_profile(name: str | ConversionProfile) -> ConversionProfile:
    if isinstance(name, ConversionProfile):
        return name
    try:
        return PROFILES[name]
    except KeyError:
        raise ValueError(f"Perfil de conversao invalido: {name}") from None


def resolve_conversion_options(quality: str, colors: int, profile: str,
                               preset: str | None = None) -> tuple[str, int, str]:
    if not preset:
        return quality, colors, profile
    try:
        settings = PRESETS[preset]
    except KeyError:
        raise ValueError(f"Preset de conversao invalido: {preset}") from None
    return settings.quality, settings.colors, settings.profile
