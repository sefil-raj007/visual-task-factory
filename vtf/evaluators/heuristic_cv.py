"""Real pixel-level Computer Vision heuristic baseline (zero ground-truth access)."""

from __future__ import annotations

import re
import time

import numpy as np
from PIL import Image

from vtf.evaluators.base import ModelAdapter
from vtf.generators.base import NAMED_COLORS
from vtf.models import ModelPrediction, VisualTask


class HeuristicCVAdapter(ModelAdapter):
    """Inspects raw PNG pixels with NumPy/PIL heuristics (genuine non-VLM baseline).

    Demonstrates where classic pixel heuristics succeed (e.g. pixel-diff grid comparison)
    and where semantic/OCR/spatial reasoning breaks down without a multimodal model.
    """

    name = "heuristic-cv-baseline"
    description = "Deterministic PIL/NumPy pixel-analysis baseline (no LLM/VLM, inspects raw PNG pixels)."

    def predict(self, task: VisualTask) -> ModelPrediction:
        t0 = time.perf_counter()
        img = Image.open(task.image_path).convert("RGB")
        arr = np.asarray(img, dtype=np.int16)

        if task.category == "comparison":
            answer = self._solve_spot_diff(arr)
        elif task.category == "counting":
            answer = self._solve_counting(arr, task.question)
        elif task.category == "spatial" and task.subtype == "occlusion_layering":
            answer = self._solve_dominant_center_color(arr)
        elif task.category == "charts" and task.subtype == "bar_extrema":
            answer = self._solve_bar_extrema_guess(arr, task.question)
        else:
            answer = "cannot determine"

        latency_ms = (time.perf_counter() - t0) * 1000.0
        return ModelPrediction(
            task_id=task.task_id,
            model_name=self.name,
            raw_response=answer,
            latency_ms=round(latency_ms, 2),
            metadata={"solver": "pixel_heuristic"},
        )

    @staticmethod
    def _solve_spot_diff(arr: np.ndarray) -> str:
        # Locate Panel A and Panel B regions by finding non-white border rows/cols
        non_white = np.any(arr < 235, axis=2)
        # Skip header area (top 80 px)
        body = non_white[82:-35, :]
        col_activity = np.where(body.mean(axis=0) > 0.05)[0]
        if len(col_activity) < 20:
            return "R1C1"

        # Split left and right panels around horizontal midpoint
        mid_x = arr.shape[1] // 2
        left_cols = col_activity[col_activity < mid_x]
        right_cols = col_activity[col_activity >= mid_x]
        if len(left_cols) == 0 or len(right_cols) == 0:
            return "R1C1"

        ax0, ax1 = int(left_cols[0]), int(left_cols[-1])
        bx0, bx1 = int(right_cols[0]), int(right_cols[-1])
        row_activity = np.where(body.mean(axis=1) > 0.05)[0]
        if len(row_activity) < 20:
            return "R1C1"
        y0 = 82 + int(row_activity[0])
        y1 = 82 + int(row_activity[-1])

        w = min(ax1 - ax0, bx1 - bx0)
        panel_a = arr[y0:y1, ax0 : ax0 + w]
        panel_b = arr[y0:y1, bx0 : bx0 + w]
        diff = np.abs(panel_a - panel_b).mean(axis=2)

        # Infer grid size N from internal grid line count or try N in (3, 4, 5)
        best_score = -1.0
        best_coord = "R1C1"
        # Heuristic: estimate grid lines via dark vertical border spikes inside Panel A
        gray_a = panel_a.mean(axis=2)
        v_lines = np.where((gray_a < 180).mean(axis=0) > 0.7)[0]
        # Count clustered vertical lines
        clusters = 0
        prev = -10
        for idx in v_lines:
            if idx - prev > 8:
                clusters += 1
            prev = int(idx)
        n = max(3, min(5, clusters - 1)) if clusters >= 4 else 4

        h_px, w_px = diff.shape
        for r in range(n):
            for c in range(n):
                r0, r1 = int(r * h_px / n), int((r + 1) * h_px / n)
                c0, c1 = int(c * w_px / n), int((c + 1) * w_px / n)
                # Trim borders inside cell
                patch = diff[r0 + 6 : max(r0 + 7, r1 - 6), c0 + 6 : max(c0 + 7, c1 - 6)]
                score = float(patch.mean()) if patch.size else 0.0
                if score > best_score:
                    best_score = score
                    best_coord = f"R{r + 1}C{c + 1}"
        return best_coord

    @staticmethod
    def _solve_counting(arr: np.ndarray, question: str) -> str:
        # Extract requested color from question if present
        q_lower = question.lower()
        target_rgb = None
        for cname, rgb in NAMED_COLORS.items():
            if re.search(rf"\b{cname}\b", q_lower):
                target_rgb = np.array(rgb, dtype=np.int16)
                break

        body = arr[60:, :]
        if target_rgb is not None:
            dist = np.linalg.norm(body - target_rgb, axis=2)
            mask = dist < 55
        else:
            # Count any saturated colored pixel
            sat = body.max(axis=2) - body.min(axis=2)
            mask = sat > 45

        # Fast flood-fill connected components on downsampled 4x grid
        ds = mask[::4, ::4]
        h, w = ds.shape
        visited = np.zeros((h, w), dtype=bool)
        count = 0
        for r in range(h):
            for c in range(w):
                if ds[r, c] and not visited[r, c]:
                    stack = [(r, c)]
                    visited[r, c] = True
                    area = 0
                    while stack:
                        cr, cc = stack.pop()
                        area += 1
                        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                            nr, nc = cr + dr, cc + dc
                            if 0 <= nr < h and 0 <= nc < w and ds[nr, nc] and not visited[nr, nc]:
                                visited[nr, nc] = True
                                stack.append((nr, nc))
                    if area >= 8:
                        count += 1
        return str(count)

    @staticmethod
    def _solve_dominant_center_color(arr: np.ndarray) -> str:
        h, w, _ = arr.shape
        patch = arr[h // 2 - 40 : h // 2 + 40, w // 2 - 40 : w // 2 + 40]
        best_color = "blue"
        best_count = -1
        for cname, rgb in NAMED_COLORS.items():
            dist = np.linalg.norm(patch - np.array(rgb, dtype=np.int16), axis=2)
            hits = int((dist < 45).sum())
            if hits > best_count:
                best_count = hits
                best_color = cname
        return best_color

    @staticmethod
    def _solve_bar_extrema_guess(arr: np.ndarray, question: str) -> str:
        # Pixel heuristic cannot OCR the bar label without an OCR engine
        return "Alpha"
