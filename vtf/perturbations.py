"""Real-world visual perturbation pipeline for robustness stress-testing."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Literal

from PIL import Image, ImageEnhance, ImageFilter

PerturbationType = Literal[
    "none",
    "mild_blur",
    "jpeg_artifacts",
    "slight_tilt",
    "low_contrast",
    "combined_stress",
]

ALL_PERTURBATIONS: tuple[PerturbationType, ...] = (
    "none",
    "mild_blur",
    "jpeg_artifacts",
    "slight_tilt",
    "low_contrast",
    "combined_stress",
)


def apply_perturbation(image_path: str | Path, perturbation: PerturbationType) -> Path:
    """Apply a realistic visual degradation in-place on a generated PNG stimulus."""
    path = Path(image_path)
    if perturbation == "none":
        return path
    if perturbation not in ALL_PERTURBATIONS:
        raise ValueError(f"Unknown perturbation '{perturbation}'. Valid: {ALL_PERTURBATIONS}")

    with Image.open(path) as src:
        img = src.convert("RGB")

    if perturbation in ("mild_blur", "combined_stress"):
        img = img.filter(ImageFilter.GaussianBlur(radius=1.4))

    if perturbation in ("slight_tilt", "combined_stress"):
        img = img.rotate(3.5, resample=Image.Resampling.BICUBIC, fillcolor=(248, 250, 252))

    if perturbation in ("low_contrast", "combined_stress"):
        img = ImageEnhance.Contrast(img).enhance(0.55)
        img = ImageEnhance.Brightness(img).enhance(0.90)

    if perturbation in ("jpeg_artifacts", "combined_stress"):
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=18)
        buf.seek(0)
        with Image.open(buf) as degraded:
            img = degraded.convert("RGB")

    img.save(path, format="PNG")
    return path
