"""Synthetic visual instrument tasks: analog clocks and radial gauges."""

from __future__ import annotations

import math
from pathlib import Path

from PIL import ImageDraw

from vtf.generators.base import BaseGenerator, load_font, make_task_id
from vtf.models import Difficulty, GroundTruth, VisualTask


class InstrumentGenerator(BaseGenerator):
    """Generates analog clock reading and radial gauge reading tasks."""

    category = "instruments"
    subtypes = ("analog_clock", "radial_gauge")

    def generate(
        self,
        output_dir: Path,
        difficulty: Difficulty = "medium",
        seed: int = 42,
        subtype: str | None = None,
    ) -> VisualTask:
        self.ensure_dir(output_dir)
        rng = self.rng_for(seed, f"instruments:{difficulty}:{subtype or ''}")
        chosen_subtype = subtype or rng.choice(self.subtypes)
        if chosen_subtype not in self.subtypes:
            raise ValueError(f"Unknown instrument subtype: {chosen_subtype}")

        task_id = make_task_id(self.category, chosen_subtype, difficulty, seed)
        image_path = output_dir / f"{task_id}.png"

        if chosen_subtype == "analog_clock":
            return self._gen_clock(task_id, image_path, difficulty, seed, rng)
        return self._gen_gauge(task_id, image_path, difficulty, seed, rng)

    def _gen_clock(
        self, task_id: str, image_path: Path, difficulty: Difficulty, seed: int, rng
    ) -> VisualTask:
        hour = rng.randint(1, 12)
        if difficulty == "easy":
            minute = rng.choice([0, 15, 30, 45])
        elif difficulty == "medium":
            minute = rng.randrange(0, 60, 5)
        else:
            minute = rng.randint(0, 59)

        img = self.new_canvas(640, 560, (255, 255, 255))
        draw = ImageDraw.Draw(img)
        font_title = load_font(22, bold=True)
        font_num = load_font(22, bold=True)
        draw.text((28, 18), "Analog Clock Reading", fill=(15, 23, 42), font=font_title)

        cx, cy = 320, 300
        radius = 195
        draw.ellipse(
            [cx - radius, cy - radius, cx + radius, cy + radius],
            fill=(248, 250, 252),
            outline=(15, 23, 42),
            width=5,
        )

        # Minute & hour ticks
        for m in range(60):
            ang = math.radians(m * 6 - 90)
            is_hour = m % 5 == 0
            r_outer = radius - 10
            r_inner = radius - (24 if is_hour else 16)
            width_px = 4 if is_hour else 1
            draw.line(
                [
                    (cx + r_inner * math.cos(ang), cy + r_inner * math.sin(ang)),
                    (cx + r_outer * math.cos(ang), cy + r_outer * math.sin(ang)),
                ],
                fill=(30, 41, 59),
                width=width_px,
            )

        # Numerals based on difficulty
        for h in range(1, 13):
            if difficulty == "hard" and h not in (12, 3, 6, 9):
                continue
            ang = math.radians(h * 30 - 90)
            r_num = radius - 45
            nx = cx + r_num * math.cos(ang)
            ny = cy + r_num * math.sin(ang)
            label = str(h)
            bbox = draw.textbbox((0, 0), label, font=font_num)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            draw.text((nx - tw / 2, ny - th / 2 - 2), label, fill=(15, 23, 42), font=font_num)

        # Hour hand (continuous advancement with minutes)
        hour_angle = math.radians(((hour % 12) + minute / 60.0) * 30 - 90)
        draw.line(
            [(cx, cy), (cx + 102 * math.cos(hour_angle), cy + 102 * math.sin(hour_angle))],
            fill=(15, 23, 42),
            width=9,
        )

        # Minute hand
        min_angle = math.radians(minute * 6 - 90)
        draw.line(
            [(cx, cy), (cx + 148 * math.cos(min_angle), cy + 148 * math.sin(min_angle))],
            fill=(37, 99, 235),
            width=5,
        )

        draw.ellipse([cx - 9, cy - 9, cx + 9, cy + 9], fill=(220, 38, 38))
        img.save(image_path)

        formatted = f"{hour:02d}:{minute:02d}"
        tol = 0.0 if difficulty == "easy" else (2.0 if difficulty == "medium" else 3.0)
        question = "What time is shown on the analog clock? Reply in HH:MM 12-hour format (e.g., 03:45)."
        return VisualTask(
            task_id=task_id,
            category=self.category,
            subtype="analog_clock",
            difficulty=difficulty,
            seed=seed,
            question=question,
            image_path=str(image_path),
            ground_truth=GroundTruth(
                answer=formatted,
                answer_type="time_hhmm",
                tolerance=tol,
                aliases=[f"{hour}:{minute:02d}"],
                metadata={"hour": hour, "minute": minute},
            ),
            tags=["instrument", "clock", "fine-grained", difficulty],
            spec={"hour": hour, "minute": minute, "formatted": formatted},
        )

    def _gen_gauge(
        self, task_id: str, image_path: Path, difficulty: Difficulty, seed: int, rng
    ) -> VisualTask:
        max_val = rng.choice([100, 120, 160, 200])
        if difficulty == "easy":
            step = max_val // 10
            value = rng.randrange(step, max_val, step)
        elif difficulty == "medium":
            value = rng.randrange(5, max_val - 4, 5)
        else:
            value = rng.randint(8, max_val - 8)

        img = self.new_canvas(680, 500, (255, 255, 255))
        draw = ImageDraw.Draw(img)
        font_title = load_font(22, bold=True)
        font_tick = load_font(16, bold=True)
        draw.text((28, 18), "Analog Pressure Gauge (PSI)", fill=(15, 23, 42), font=font_title)

        cx, cy = 340, 325
        radius = 195
        # Arc spans 210 deg -> -30 deg in standard math, i.e., 150 deg to 390 deg in Pillow clockwise
        # Let's map 0 -> 150 deg (bottom-left) clockwise to max_val -> 390 deg (bottom-right)
        draw.arc(
            [cx - radius, cy - radius, cx + radius, cy + radius],
            start=150,
            end=390,
            fill=(30, 41, 59),
            width=8,
        )

        major_steps = 10
        for i in range(major_steps * 2 + 1):
            frac = i / (major_steps * 2)
            deg = 150 + frac * 240
            ang = math.radians(deg)
            is_major = i % 2 == 0
            r_outer = radius - 6
            r_inner = radius - (26 if is_major else 15)
            draw.line(
                [
                    (cx + r_inner * math.cos(ang), cy + r_inner * math.sin(ang)),
                    (cx + r_outer * math.cos(ang), cy + r_outer * math.sin(ang)),
                ],
                fill=(15, 23, 42),
                width=3 if is_major else 1,
            )
            if is_major and (difficulty != "hard" or i % 4 == 0):
                val_lbl = str(int(round(frac * max_val)))
                r_lbl = radius - 48
                lx = cx + r_lbl * math.cos(ang)
                ly = cy + r_lbl * math.sin(ang)
                bbox = draw.textbbox((0, 0), val_lbl, font=font_tick)
                tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
                draw.text((lx - tw / 2, ly - th / 2), val_lbl, fill=(51, 65, 85), font=font_tick)

        needle_deg = 150 + (value / max_val) * 240
        needle_ang = math.radians(needle_deg)
        draw.line(
            [(cx, cy), (cx + (radius - 32) * math.cos(needle_ang), cy + (radius - 32) * math.sin(needle_ang))],
            fill=(220, 38, 38),
            width=6,
        )
        draw.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], fill=(15, 23, 42))
        img.save(image_path)

        tol = 2.0 if difficulty == "easy" else (4.0 if difficulty == "medium" else 5.0)
        question = (
            f"What numeric PSI reading (from 0 to {max_val}) is the red needle pointing to on the gauge?"
        )
        return VisualTask(
            task_id=task_id,
            category=self.category,
            subtype="radial_gauge",
            difficulty=difficulty,
            seed=seed,
            question=question,
            image_path=str(image_path),
            ground_truth=GroundTruth(
                answer=str(value),
                answer_type="numeric",
                tolerance=tol,
                metadata={"max_val": max_val, "exact_value": value},
            ),
            tags=["instrument", "gauge", "fine-grained", difficulty],
            spec={"max_val": max_val, "value": value},
        )
