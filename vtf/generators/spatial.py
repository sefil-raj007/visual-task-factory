"""Synthetic spatial, occlusion, and grid-navigation visual task generators."""

from __future__ import annotations

from collections import deque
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

SHAPES = ("circle", "square", "triangle", "diamond", "hexagon")


class SpatialGenerator(BaseGenerator):
    """Generates 2D spatial relation, occlusion layering, and grid path tasks."""

    category = "spatial"
    subtypes = ("relative_position", "occlusion_layering", "grid_navigation")

    def generate(
        self,
        output_dir: Path,
        difficulty: Difficulty = "medium",
        seed: int = 42,
        subtype: str | None = None,
    ) -> VisualTask:
        self.ensure_dir(output_dir)
        rng = self.rng_for(seed, f"spatial:{difficulty}:{subtype or ''}")
        chosen_subtype = subtype or rng.choice(self.subtypes)
        if chosen_subtype not in self.subtypes:
            raise ValueError(f"Unknown spatial subtype: {chosen_subtype}")

        task_id = make_task_id(self.category, chosen_subtype, difficulty, seed)
        image_path = output_dir / f"{task_id}.png"

        if chosen_subtype == "relative_position":
            return self._gen_relative_position(task_id, image_path, difficulty, seed, rng)
        if chosen_subtype == "occlusion_layering":
            return self._gen_occlusion_layering(task_id, image_path, difficulty, seed, rng)
        return self._gen_grid_navigation(task_id, image_path, difficulty, seed, rng)

    def _gen_relative_position(
        self, task_id: str, image_path: Path, difficulty: Difficulty, seed: int, rng
    ) -> VisualTask:
        n = {"easy": 3, "medium": 5, "hard": 6}[difficulty]
        colors = rng.sample(list(NAMED_COLORS.keys()), n)
        shapes = [rng.choice(SHAPES) for _ in range(n)]
        # Guarantee unique (color, shape) descriptions via unique colors
        items = list(zip(colors, shapes))

        img = self.new_canvas(840, 480, (255, 255, 255))
        draw = ImageDraw.Draw(img)
        font_title = load_font(22, bold=True)
        draw.text((28, 20), "Spatial Arrangement Scene", fill=(15, 23, 42), font=font_title)

        margin_x = 110
        step_x = (840 - 2 * margin_x) / max(n - 1, 1)
        base_y = 255
        radius = {"easy": 48, "medium": 42, "hard": 36}[difficulty]

        coords = []
        for idx, (color_name, shape_name) in enumerate(items):
            cx = margin_x + idx * step_x
            cy = base_y + (rng.randint(-35, 35) if difficulty == "hard" else 0)
            coords.append((cx, cy))
            draw_shape(draw, shape_name, cx, cy, radius, NAMED_COLORS[color_name])

        img.save(image_path)

        anchor_idx = rng.randint(0, n - 2) if rng.choice([True, False]) else rng.randint(1, n - 1)
        if anchor_idx == 0:
            direction = "right"
            target_idx = 1
        elif anchor_idx == n - 1:
            direction = "left"
            target_idx = n - 2
        else:
            if rng.choice([True, False]):
                direction = "right"
                target_idx = anchor_idx + 1
            else:
                direction = "left"
                target_idx = anchor_idx - 1

        anchor_color, anchor_shape = items[anchor_idx]
        target_color, target_shape = items[target_idx]
        ask_color = rng.choice([True, False])

        if ask_color:
            question = (
                f"What color is the shape immediately to the {direction} of the "
                f"{anchor_color} {anchor_shape}?"
            )
            answer = target_color
        else:
            question = (
                f"What geometric shape is immediately to the {direction} of the "
                f"{anchor_color} {anchor_shape}?"
            )
            answer = target_shape

        return VisualTask(
            task_id=task_id,
            category=self.category,
            subtype="relative_position",
            difficulty=difficulty,
            seed=seed,
            question=question,
            image_path=str(image_path),
            ground_truth=GroundTruth(
                answer=answer,
                answer_type="exact_string",
                aliases=[f"{target_color} {target_shape}"],
                metadata={"sequence": items, "anchor_idx": anchor_idx, "target_idx": target_idx},
            ),
            tags=["spatial", "relative-position", difficulty],
            spec={"items": items, "direction": direction, "anchor": items[anchor_idx], "target": items[target_idx]},
        )

    def _gen_occlusion_layering(
        self, task_id: str, image_path: Path, difficulty: Difficulty, seed: int, rng
    ) -> VisualTask:
        n = {"easy": 3, "medium": 5, "hard": 7}[difficulty]
        colors = rng.sample(list(NAMED_COLORS.keys()), n)
        shapes = [rng.choice(("circle", "square", "triangle", "diamond")) for _ in range(n)]
        layers = list(zip(colors, shapes))

        img = self.new_canvas(760, 520, (255, 255, 255))
        draw = ImageDraw.Draw(img)
        font_title = load_font(22, bold=True)
        draw.text((28, 20), "Overlapping Layer Stack", fill=(15, 23, 42), font=font_title)

        cx0, cy0 = 380, 275
        spread = {"easy": 52, "medium": 40, "hard": 28}[difficulty]
        radius = {"easy": 92, "medium": 82, "hard": 74}[difficulty]

        # Draw from bottom layer (0) to top layer (n - 1) so each overlaps the previous
        positions = []
        for i, (color_name, shape_name) in enumerate(layers):
            dx = rng.randint(-spread, spread)
            dy = rng.randint(-spread, spread)
            cx = cx0 + dx
            cy = cy0 + dy
            positions.append((cx, cy))
            draw_shape(draw, shape_name, cx, cy, radius, NAMED_COLORS[color_name], outline_width=4)

        img.save(image_path)

        top_color, top_shape = layers[-1]
        question = (
            "Several shapes are stacked and overlapping. Which color is the shape on the VERY TOP "
            "layer (completely unoccluded)? Reply with the color name."
        )
        return VisualTask(
            task_id=task_id,
            category=self.category,
            subtype="occlusion_layering",
            difficulty=difficulty,
            seed=seed,
            question=question,
            image_path=str(image_path),
            ground_truth=GroundTruth(
                answer=top_color,
                answer_type="exact_string",
                aliases=[f"{top_color} {top_shape}"],
                metadata={"bottom_to_top": layers},
            ),
            tags=["spatial", "occlusion", "depth", difficulty],
            spec={"layers_bottom_to_top": layers, "top": layers[-1]},
        )

    def _gen_grid_navigation(
        self, task_id: str, image_path: Path, difficulty: Difficulty, seed: int, rng
    ) -> VisualTask:
        size = {"easy": 4, "medium": 5, "hard": 6}[difficulty]
        obstacle_count = {"easy": 3, "medium": 7, "hard": 12}[difficulty]

        # Retry random grids until we get a clean solvable or guaranteed grid
        start = (0, 0)
        goal = (size - 1, size - 1)
        all_cells = [(r, c) for r in range(size) for c in range(size) if (r, c) not in (start, goal)]

        shortest = None
        walls: set[tuple[int, int]] = set()
        for _ in range(30):
            walls = set(rng.sample(all_cells, min(obstacle_count, len(all_cells))))
            shortest = self._bfs_shortest_path(size, start, goal, walls)
            if shortest is not None:
                break
        if shortest is None:
            walls = set()
            shortest = (size - 1) * 2

        img = self.new_canvas(680, 620, (255, 255, 255))
        draw = ImageDraw.Draw(img)
        font_title = load_font(22, bold=True)
        font_cell = load_font(26, bold=True)
        draw.text((28, 18), "Grid Navigation Map (4-way orthogonal moves)", fill=(15, 23, 42), font=font_title)

        cell_px = 460 // size
        ox, oy = (680 - cell_px * size) // 2, 85

        for r in range(size):
            for c in range(size):
                x0 = ox + c * cell_px
                y0 = oy + r * cell_px
                x1 = x0 + cell_px
                y1 = y0 + cell_px
                if (r, c) in walls:
                    fill = (30, 41, 59)
                elif (r, c) == start:
                    fill = (219, 234, 254)
                elif (r, c) == goal:
                    fill = (220, 252, 231)
                else:
                    fill = (248, 250, 252)
                draw.rectangle([x0, y0, x1, y1], fill=fill, outline=(100, 116, 139), width=2)
                if (r, c) == start:
                    draw.text((x0 + cell_px * 0.36, y0 + cell_px * 0.28), "S", fill=(29, 78, 216), font=font_cell)
                elif (r, c) == goal:
                    draw.text((x0 + cell_px * 0.35, y0 + cell_px * 0.28), "G", fill=(21, 128, 61), font=font_cell)

        img.save(image_path)

        question = (
            "Using only orthogonal moves (up, down, left, right) and avoiding dark obstacle cells, "
            "what is the minimum number of steps required to travel from S to G?"
        )
        return VisualTask(
            task_id=task_id,
            category=self.category,
            subtype="grid_navigation",
            difficulty=difficulty,
            seed=seed,
            question=question,
            image_path=str(image_path),
            ground_truth=GroundTruth(
                answer=str(shortest),
                answer_type="numeric",
                tolerance=0.0,
                metadata={"grid_size": size, "walls": sorted(walls), "shortest_steps": shortest},
            ),
            tags=["spatial", "planning", "grid", difficulty],
            spec={"size": size, "walls": [list(w) for w in sorted(walls)], "shortest": shortest},
        )

    @staticmethod
    def _bfs_shortest_path(
        size: int, start: tuple[int, int], goal: tuple[int, int], walls: set[tuple[int, int]]
    ) -> int | None:
        q = deque([(start, 0)])
        seen = {start}
        while q:
            (r, c), dist = q.popleft()
            if (r, c) == goal:
                return dist
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nr, nc = r + dr, c + dc
                if 0 <= nr < size and 0 <= nc < size and (nr, nc) not in walls and (nr, nc) not in seen:
                    seen.add((nr, nc))
                    q.append(((nr, nc), dist + 1))
        return None
