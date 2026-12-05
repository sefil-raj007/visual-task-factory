"""Base utilities and abstractions for synthetic visual task generators."""

from __future__ import annotations

import abc
import hashlib
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from vtf.models import Difficulty, VisualTask

NAMED_COLORS: dict[str, tuple[int, int, int]] = {
    "red": (220, 38, 38),
    "blue": (37, 99, 235),
    "green": (22, 163, 74),
    "amber": (217, 119, 6),
    "purple": (147, 51, 234),
    "teal": (13, 148, 136),
    "pink": (219, 39, 119),
    "slate": (71, 85, 105),
}

COLOR_HEX: dict[str, str] = {
    name: f"#{r:02X}{g:02X}{b:02X}" for name, (r, g, b) in NAMED_COLORS.items()
}


def load_font(size: int = 20, bold: bool = False) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    """Load a crisp TrueType font across Windows/Linux/macOS with safe fallback."""
    candidates = (
        [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def draw_shape(
    draw: ImageDraw.ImageDraw,
    shape: str,
    cx: float,
    cy: float,
    radius: float,
    fill: tuple[int, int, int],
    outline: tuple[int, int, int] = (15, 23, 42),
    outline_width: int = 3,
) -> None:
    """Draw a clean geometric shape centered at (cx, cy)."""
    if shape == "circle":
        draw.ellipse(
            [cx - radius, cy - radius, cx + radius, cy + radius],
            fill=fill,
            outline=outline,
            width=outline_width,
        )
    elif shape == "square":
        r = radius * 0.92
        draw.rectangle(
            [cx - r, cy - r, cx + r, cy + r],
            fill=fill,
            outline=outline,
            width=outline_width,
        )
    elif shape == "triangle":
        pts = [
            (cx, cy - radius * 1.05),
            (cx - radius * 0.98, cy + radius * 0.85),
            (cx + radius * 0.98, cy + radius * 0.85),
        ]
        draw.polygon(pts, fill=fill, outline=outline, width=outline_width)
    elif shape == "diamond":
        pts = [
            (cx, cy - radius * 1.05),
            (cx + radius * 0.95, cy),
            (cx, cy + radius * 1.05),
            (cx - radius * 0.95, cy),
        ]
        draw.polygon(pts, fill=fill, outline=outline, width=outline_width)
    elif shape == "hexagon":
        import math

        pts = [
            (
                cx + radius * math.cos(math.radians(60 * i - 30)),
                cy + radius * math.sin(math.radians(60 * i - 30)),
            )
            for i in range(6)
        ]
        draw.polygon(pts, fill=fill, outline=outline, width=outline_width)
    else:
        raise ValueError(f"Unsupported shape: {shape}")


def make_task_id(category: str, subtype: str, difficulty: Difficulty, seed: int) -> str:
    """Create a deterministic, human-readable task identifier."""
    digest = hashlib.sha1(f"{category}:{subtype}:{difficulty}:{seed}".encode()).hexdigest()[:6]
    return f"{category}_{subtype}_{difficulty}_{seed}_{digest}"


class BaseGenerator(abc.ABC):
    """Abstract base class for deterministic synthetic visual task generators."""

    category: str = "base"
    subtypes: tuple[str, ...] = ()

    @abc.abstractmethod
    def generate(
        self,
        output_dir: Path,
        difficulty: Difficulty = "medium",
        seed: int = 42,
        subtype: str | None = None,
    ) -> VisualTask:
        """Render a synthetic image and produce its verified VisualTask."""

    @staticmethod
    def rng_for(seed: int, salt: str = "") -> random.Random:
        hashed = int(hashlib.sha256(f"{seed}:{salt}".encode()).hexdigest()[:16], 16)
        return random.Random(hashed)

    @staticmethod
    def ensure_dir(output_dir: Path) -> Path:
        output_dir.mkdir(parents=True, exist_ok=True)
        return output_dir

    @staticmethod
    def new_canvas(width: int = 800, height: int = 560, bg: tuple[int, int, int] = (248, 250, 252)) -> Image.Image:
        return Image.new("RGB", (width, height), bg)
