"""Synthetic visual anomaly / spot-the-difference task generator."""

from __future__ import annotations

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

COMP_SHAPES = ("circle", "square", "triangle", "diamond")


class ComparisonGenerator(BaseGenerator):
    """Generates side-by-side grid panels with exactly one controlled anomaly."""

    category = "comparison"
    subtypes = ("spot_the_difference",)

    def generate(
        self,
        output_dir: Path,
        difficulty: Difficulty = "medium",
        seed: int = 42,
        subtype: str | None = None,
    ) -> VisualTask:
        self.ensure_dir(output_dir)
        rng = self.rng_for(seed, f"comparison:{difficulty}:{subtype or ''}")
        chosen_subtype = subtype or "spot_the_difference"
        if chosen_subtype not in self.subtypes:
            raise ValueError(f"Unknown comparison subtype: {chosen_subtype}")

        task_id = make_task_id(self.category, chosen_subtype, difficulty, seed)
        image_path = output_dir / f"{task_id}.png"

        n = {"easy": 3, "medium": 4, "hard": 5}[difficulty]
        palette_keys = ["red", "blue", "green", "amber", "purple", "teal"]

        grid_a = [
            [(rng.choice(palette_keys), rng.choice(COMP_SHAPES)) for _ in range(n)]
            for _ in range(n)
        ]
        grid_b = [list(row) for row in grid_a]

        diff_r = rng.randrange(n)
        diff_c = rng.randrange(n)
        orig_color, orig_shape = grid_a[diff_r][diff_c]
        if difficulty == "easy":
            # Change both color and shape for an obvious difference
            new_color = rng.choice([c for c in palette_keys if c != orig_color])
            new_shape = rng.choice([s for s in COMP_SHAPES if s != orig_shape])
        elif difficulty == "medium":
            # Change color only
            new_color = rng.choice([c for c in palette_keys if c != orig_color])
            new_shape = orig_shape
        else:
            # Subtle: change shape only while preserving color
            new_color = orig_color
            new_shape = rng.choice([s for s in COMP_SHAPES if s != orig_shape])
        grid_b[diff_r][diff_c] = (new_color, new_shape)

        panel_px = 340
        gap = 70
        margin_x = 45
        top_y = 90
        width = margin_x * 2 + panel_px * 2 + gap
        height = top_y + panel_px + 45

        img = self.new_canvas(width, height, (255, 255, 255))
        draw = ImageDraw.Draw(img)
        font_title = load_font(22, bold=True)
        font_label = load_font(16, bold=True)

        draw.text((margin_x, 18), "Visual Spot-the-Difference (Row R1..Rn, Col C1..Cn)", fill=(15, 23, 42), font=font_title)

        for panel_idx, (title, grid) in enumerate([("Panel A", grid_a), ("Panel B", grid_b)]):
            px0 = margin_x + panel_idx * (panel_px + gap)
            draw.text((px0, 56), title, fill=(37, 99, 235), font=font_label)
            cell_px = panel_px / n
            for r in range(n):
                for c in range(n):
                    x0 = px0 + c * cell_px
                    y0 = top_y + r * cell_px
                    draw.rectangle(
                        [x0, y0, x0 + cell_px, y0 + cell_px],
                        fill=(248, 250, 252),
                        outline=(148, 163, 184),
                        width=2,
                    )
                    col_name, shp_name = grid[r][c]
                    draw_shape(
                        draw,
                        shp_name,
                        x0 + cell_px / 2,
                        y0 + cell_px / 2,
                        cell_px * 0.30,
                        NAMED_COLORS[col_name],
                        outline_width=2,
                    )

            # Row/Col headers on Panel A & B
            for idx in range(n):
                draw.text((px0 + idx * cell_px + cell_px * 0.4, top_y + panel_px + 8), f"C{idx+1}", fill=(71, 85, 105), font=font_label)
                draw.text((px0 - 28, top_y + idx * cell_px + cell_px * 0.35), f"R{idx+1}", fill=(71, 85, 105), font=font_label)

        img.save(image_path)

        coord = f"R{diff_r + 1}C{diff_c + 1}"
        question = (
            f"Compare Panel A and Panel B. Exactly one cell differs. "
            f"Identify its coordinate using R<row>C<col> notation (e.g., R1C1)."
        )
        return VisualTask(
            task_id=task_id,
            category=self.category,
            subtype=chosen_subtype,
            difficulty=difficulty,
            seed=seed,
            question=question,
            image_path=str(image_path),
            ground_truth=GroundTruth(
                answer=coord,
                answer_type="exact_string",
                aliases=[f"R{diff_r + 1},C{diff_c + 1}", f"({diff_r + 1}, {diff_c + 1})"],
                metadata={
                    "row": diff_r + 1,
                    "col": diff_c + 1,
                    "panel_a_cell": grid_a[diff_r][diff_c],
                    "panel_b_cell": grid_b[diff_r][diff_c],
                },
            ),
            tags=["comparison", "anomaly", difficulty],
            spec={"grid_size": n, "diff_coord": coord},
        )
