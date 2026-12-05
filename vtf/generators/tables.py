"""Synthetic structured document / rendered table OCR & reasoning task generator."""

from __future__ import annotations

from pathlib import Path

from PIL import ImageDraw

from vtf.generators.base import BaseGenerator, load_font, make_task_id
from vtf.models import Difficulty, GroundTruth, VisualTask

DEPARTMENTS = ("Compute", "Storage", "Networking", "Security", "Analytics")
ITEMS = (
    "GPU Node",
    "NVMe Array",
    "Edge Router",
    "Firewall Unit",
    "Telemetry Hub",
    "Load Balancer",
    "Cache Cluster",
    "Optical Switch",
    "Backup Vault",
)


class TableGenerator(BaseGenerator):
    """Generates rendered tabular document images for OCR lookup and aggregation."""

    category = "tables"
    subtypes = ("table_cell_lookup", "table_aggregation")

    def generate(
        self,
        output_dir: Path,
        difficulty: Difficulty = "medium",
        seed: int = 42,
        subtype: str | None = None,
    ) -> VisualTask:
        self.ensure_dir(output_dir)
        rng = self.rng_for(seed, f"tables:{difficulty}:{subtype or ''}")
        chosen_subtype = subtype or rng.choice(self.subtypes)
        if chosen_subtype not in self.subtypes:
            raise ValueError(f"Unknown table subtype: {chosen_subtype}")

        task_id = make_task_id(self.category, chosen_subtype, difficulty, seed)
        image_path = output_dir / f"{task_id}.png"

        n_rows = {"easy": 4, "medium": 6, "hard": 8}[difficulty]
        rows = []
        used_skus = set()
        for i in range(n_rows):
            while True:
                sku = f"SKU-{rng.randint(100, 999)}"
                if sku not in used_skus:
                    used_skus.add(sku)
                    break
            item = ITEMS[i % len(ITEMS)]
            dept = rng.choice(DEPARTMENTS[:3] if difficulty == "easy" else DEPARTMENTS)
            qty = rng.randint(2, 18)
            unit_price = rng.randint(15, 140)
            rows.append(
                {
                    "sku": sku,
                    "item": item,
                    "dept": dept,
                    "qty": qty,
                    "unit_price": unit_price,
                    "total": qty * unit_price,
                }
            )

        # Ensure at least two rows share a department for meaningful aggregation
        target_dept = rows[0]["dept"]
        if sum(1 for r in rows if r["dept"] == target_dept) < 2:
            rows[1]["dept"] = target_dept

        width = 860
        row_h = 46
        header_h = 50
        top_pad = 78
        height = top_pad + header_h + n_rows * row_h + 40

        img = self.new_canvas(width, height, (255, 255, 255))
        draw = ImageDraw.Draw(img)
        font_title = load_font(22, bold=True)
        font_head = load_font(16, bold=True)
        font_cell = load_font(16, bold=False)

        draw.text((32, 22), "Procurement Ledger #2026-Q4", fill=(15, 23, 42), font=font_title)

        cols = [
            ("SKU", 120),
            ("Item Name", 210),
            ("Department", 150),
            ("Qty", 90),
            ("Unit ($)", 110),
            ("Total ($)", 116),
        ]
        x0 = 32
        y = top_pad

        # Header background
        total_w = sum(w for _, w in cols)
        draw.rectangle([x0, y, x0 + total_w, y + header_h], fill=(30, 41, 59))
        cx = x0
        for title, cw in cols:
            draw.text((cx + 12, y + 14), title, fill=(248, 250, 252), font=font_head)
            cx += cw
        y += header_h

        for r_idx, row in enumerate(rows):
            bg = (248, 250, 252) if r_idx % 2 == 0 else (255, 255, 255)
            draw.rectangle([x0, y, x0 + total_w, y + row_h], fill=bg, outline=(203, 213, 225), width=1)
            vals = [
                row["sku"],
                row["item"],
                row["dept"],
                str(row["qty"]),
                str(row["unit_price"]),
                str(row["total"]),
            ]
            cx = x0
            for val, (_, cw) in zip(vals, cols):
                draw.text((cx + 12, y + 12), val, fill=(15, 23, 42), font=font_cell)
                cx += cw
            y += row_h

        # Vertical grid lines
        cx = x0
        for _, cw in cols:
            draw.line([(cx, top_pad), (cx, top_pad + header_h + n_rows * row_h)], fill=(203, 213, 225), width=1)
            cx += cw
        draw.line([(cx, top_pad), (cx, top_pad + header_h + n_rows * row_h)], fill=(203, 213, 225), width=1)

        img.save(image_path)

        if chosen_subtype == "table_cell_lookup":
            target_row = rng.choice(rows)
            question = (
                f"From the procurement table image, what is the Unit ($) price for "
                f"{target_row['sku']} ({target_row['item']})?"
            )
            answer = target_row["unit_price"]
        else:
            dept_qty = sum(r["qty"] for r in rows if r["dept"] == target_dept)
            question = (
                f"From the procurement table image, what is the total combined Qty across all rows "
                f"belonging to the {target_dept} department?"
            )
            answer = dept_qty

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
                metadata={"rows": rows, "target_dept": target_dept},
            ),
            tags=["table", "ocr", "document", difficulty],
            spec={"rows": rows},
        )
