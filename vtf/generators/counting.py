"""Synthetic object counting and distractor resilience task generator."""

from __future__ import annotations

import math
from pathlib import Path

from PIL import ImageDraw

from vtf.generators.base import (
    NAMED_COLORS,
    BaseGenerator,
    draw_shape,
    load_font,
    make_task_id,
)
from vtf.models import Difficulty, GroundTruth, VisualTask

COUNT_SHAPES = ("circle", "square", "triangle")


class CountingGenerator(BaseGenerator):
    """Generates counting tasks with controlled target counts and visual distractors."""

    category = "counting"
    subtypes = ("shape_color_count", "total_objects")

    def generate(
        self,
        output_dir: Path,
        difficulty: Difficulty = "medium",
        seed: int = 42,
        subtype: str | None = None,
    ) -> VisualTask:
        self.ensure_dir(output_dir)
        rng = self.rng_for(seed, f"counting:{difficulty}:{subtype or ''}")
        chosen_subtype = subtype or rng.choice(self.subtypes)
        if chosen_subtype not in self.subtypes:
            raise ValueError(f"Unknown counting subtype: {chosen_subtype}")

        task_id = make_task_id(self.category, chosen_subtype, difficulty, seed)
        image_path = output_dir / f"{task_id}.png"

        width, height = 800, 540
        img = self.new_canvas(width, height, (255, 255, 255))
        draw = ImageDraw.Draw(img)
        font_title = load_font(22, bold=True)
        draw.text((28, 18), "Visual Object Counting Field", fill=(15, 23, 42), font=font_title)

        target_color = rng.choice(["red", "blue", "green", "amber", "purple"])
        target_shape = rng.choice(COUNT_SHAPES)

        if difficulty == "easy":
            target_count = rng.randint(3, 7)
            distractor_count = rng.randint(2, 4) if chosen_subtype == "shape_color_count" else 0
            radius = 28
            min_dist = 72
        elif difficulty == "medium":
            target_count = rng.randint(5, 11)
            distractor_count = rng.randint(6, 10)
            radius = 24
            min_dist = 56
        else:
            target_count = rng.randint(8, 15)
            distractor_count = rng.randint(12, 18)
            radius = 20
            min_dist = 42

        objects: list[tuple[str, str]] = [(target_color, target_shape)] * target_count
        other_colors = [c for c in ("red", "blue", "green", "amber", "purple") if c != target_color]
        other_shapes = [s for s in COUNT_SHAPES if s != target_shape]

        for _ in range(distractor_count):
            if rng.random() < 0.5:
                # Same shape, different color
                objects.append((rng.choice(other_colors), target_shape))
            else:
                # Same color, different shape (or both different)
                c = target_color if rng.random() < 0.6 else rng.choice(other_colors)
                objects.append((c, rng.choice(other_shapes)))

        rng.shuffle(objects)

        placed: list[tuple[float, float]] = []
        for color_name, shape_name in objects:
            cx, cy = self._sample_position(rng, placed, width, height, radius, min_dist)
            placed.append((cx, cy))
            draw_shape(draw, shape_name, cx, cy, radius, NAMED_COLORS[color_name], outline_width=2)

        img.save(image_path)

        if chosen_subtype == "shape_color_count":
            answer = target_count
            question = f"How many {target_color} {target_shape}s appear in the image? Reply with an integer."
        else:
            answer = len(objects)
            question = "How many total geometric shapes appear in the image? Reply with an integer."

        return VisualTask(
            task_id=task_id,
            category=self.category,
            subtype=chosen_subtype,
            difficulty=difficulty,
            seed=seed,
            question=question,
            image_path=str(image_path),
            ground_truth=GroundTruth(
                answer=str(answer),
                answer_type="numeric",
                tolerance=0.0,
                metadata={
                    "target_color": target_color,
                    "target_shape": target_shape,
                    "target_count": target_count,
                    "total_objects": len(objects),
                },
            ),
            tags=["counting", chosen_subtype, difficulty],
            spec={
                "target": f"{target_color} {target_shape}",
                "target_count": target_count,
                "total_objects": len(objects),
            },
        )

    @staticmethod
    def _sample_position(
        rng,
        placed: list[tuple[float, float]],
        width: int,
        height: int,
        radius: int,
        min_dist: float,
    ) -> tuple[float, float]:
        margin_x = radius + 36
        top_margin = radius + 68
        bottom_margin = radius + 30
        best_pos = (width / 2, height / 2)
        best_clearance = -1.0

        for _ in range(80):
            cx = rng.uniform(margin_x, width - margin_x)
            cy = rng.uniform(top_margin, height - bottom_margin)
            if not placed:
                return cx, cy
            clearance = min(math.hypot(cx - px, cy - py) for px, py in placed)
            if clearance >= min_dist:
                return cx, cy
            if clearance > best_clearance:
                best_clearance = clearance
                best_pos = (cx, cy)
        return best_pos
