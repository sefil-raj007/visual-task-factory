"""Synthetic chart and data visualization task generators."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib.figure import Figure

from vtf.generators.base import BaseGenerator, make_task_id
from vtf.models import Difficulty, GroundTruth, VisualTask

CATEGORY_POOLS = [
    ["Alpha", "Beta", "Gamma", "Delta", "Epsilon", "Zeta", "Eta", "Theta", "Iota"],
    ["North", "South", "East", "West", "Central", "Coastal", "Highland", "Metro", "Valley"],
    ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8", "Q9"],
    ["Solar", "Wind", "Hydro", "Nuclear", "Geo", "Tidal", "Bio", "Gas", "Storage"],
]

PALETTE = [
    "#2563EB",
    "#0D9488",
    "#D97706",
    "#7C3AED",
    "#DC2626",
    "#16A34A",
    "#DB2777",
    "#475569",
    "#0284C7",
]


class ChartGenerator(BaseGenerator):
    """Generates bar, line, and pie chart tasks with exact numeric/categorical truth."""

    category = "charts"
    subtypes = ("bar_extrema", "bar_difference", "line_peak", "pie_largest")

    def generate(
        self,
        output_dir: Path,
        difficulty: Difficulty = "medium",
        seed: int = 42,
        subtype: str | None = None,
    ) -> VisualTask:
        self.ensure_dir(output_dir)
        rng = self.rng_for(seed, f"charts:{difficulty}:{subtype or ''}")
        chosen_subtype = subtype or rng.choice(self.subtypes)
        if chosen_subtype not in self.subtypes:
            raise ValueError(f"Unknown chart subtype: {chosen_subtype}")

        task_id = make_task_id(self.category, chosen_subtype, difficulty, seed)
        image_path = output_dir / f"{task_id}.png"

        if chosen_subtype == "bar_extrema":
            return self._gen_bar_extrema(task_id, image_path, difficulty, seed, rng)
        if chosen_subtype == "bar_difference":
            return self._gen_bar_difference(task_id, image_path, difficulty, seed, rng)
        if chosen_subtype == "line_peak":
            return self._gen_line_peak(task_id, image_path, difficulty, seed, rng)
        return self._gen_pie_largest(task_id, image_path, difficulty, seed, rng)

    def _bar_values(self, rng, difficulty: Difficulty) -> tuple[list[str], list[int]]:
        pool = rng.choice(CATEGORY_POOLS)
        if difficulty == "easy":
            n, gap_range = 5, (12, 22)
        elif difficulty == "medium":
            n, gap_range = 7, (5, 12)
        else:
            n, gap_range = 9, (2, 5)

        labels = pool[:n]
        base = rng.randint(18, 35)
        values = [base]
        for _ in range(n - 1):
            values.append(values[-1] + rng.randint(*gap_range))
        rng.shuffle(values)
        return labels, values

    def _gen_bar_extrema(
        self, task_id: str, image_path: Path, difficulty: Difficulty, seed: int, rng
    ) -> VisualTask:
        labels, values = self._bar_values(rng, difficulty)
        ask_tallest = rng.choice([True, False])
        target_idx = values.index(max(values) if ask_tallest else min(values))
        target_label = labels[target_idx]
        target_val = values[target_idx]

        fig = Figure(figsize=(8.2, 5.2), dpi=150)
        ax = fig.add_subplot(111)
        colors = [PALETTE[i % len(PALETTE)] for i in range(len(labels))]
        bars = ax.bar(labels, values, color=colors, edgecolor="#0F172A", linewidth=0.9)
        ax.set_title("Quarterly Metric Comparison by Segment", fontsize=14, fontweight="bold", pad=12)
        ax.set_ylabel("Score (Units)", fontsize=11)
        ax.set_ylim(0, max(values) * 1.18)
        ax.grid(axis="y", linestyle="--", alpha=0.45 if difficulty != "hard" else 0.25)
        ax.set_axisbelow(True)

        if difficulty == "easy":
            for bar, val in zip(bars, values):
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    val + max(values) * 0.02,
                    str(val),
                    ha="center",
                    va="bottom",
                    fontsize=10,
                    fontweight="bold",
                )
        elif difficulty == "hard":
            ax.tick_params(axis="x", rotation=28)

        fig.tight_layout()
        fig.savefig(image_path, facecolor="#FFFFFF")

        superlative = "tallest" if ask_tallest else "shortest"
        question = (
            f"Looking at the bar chart, which category has the {superlative} bar? "
            "Reply with the exact category name."
        )
        return VisualTask(
            task_id=task_id,
            category=self.category,
            subtype="bar_extrema",
            difficulty=difficulty,
            seed=seed,
            question=question,
            image_path=str(image_path),
            ground_truth=GroundTruth(
                answer=target_label,
                answer_type="exact_string",
                aliases=[f"{target_label} ({target_val})"],
                metadata={"values": dict(zip(labels, values)), "mode": superlative},
            ),
            tags=["chart", "bar", "comparison", difficulty],
            spec={"labels": labels, "values": values, "target": target_label},
        )

    def _gen_bar_difference(
        self, task_id: str, image_path: Path, difficulty: Difficulty, seed: int, rng
    ) -> VisualTask:
        labels, values = self._bar_values(rng, difficulty)
        idx_a, idx_b = rng.sample(range(len(labels)), 2)
        if values[idx_a] < values[idx_b]:
            idx_a, idx_b = idx_b, idx_a
        diff = values[idx_a] - values[idx_b]

        fig = Figure(figsize=(8.2, 5.2), dpi=150)
        ax = fig.add_subplot(111)
        bars = ax.bar(labels, values, color="#2563EB", edgecolor="#0F172A", linewidth=0.9)
        ax.set_title("Department Output (Units)", fontsize=14, fontweight="bold", pad=12)
        ax.set_ylabel("Output", fontsize=11)
        ax.set_ylim(0, max(values) * 1.18)
        ax.grid(axis="y", linestyle=":", alpha=0.55)
        ax.set_axisbelow(True)

        if difficulty in ("easy", "medium"):
            for bar, val in zip(bars, values):
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    val + max(values) * 0.02,
                    str(val),
                    ha="center",
                    va="bottom",
                    fontsize=9.5,
                )
        if difficulty == "hard":
            ax.tick_params(axis="x", rotation=25)

        fig.tight_layout()
        fig.savefig(image_path, facecolor="#FFFFFF")

        tol = 0.0 if difficulty != "hard" else 3.0
        question = (
            f"What is the numeric difference between {labels[idx_a]} and {labels[idx_b]} "
            f"({labels[idx_a]} minus {labels[idx_b]})?"
        )
        return VisualTask(
            task_id=task_id,
            category=self.category,
            subtype="bar_difference",
            difficulty=difficulty,
            seed=seed,
            question=question,
            image_path=str(image_path),
            ground_truth=GroundTruth(
                answer=str(diff),
                answer_type="numeric",
                tolerance=tol,
                metadata={"a": labels[idx_a], "b": labels[idx_b], "values": dict(zip(labels, values))},
            ),
            tags=["chart", "bar", "arithmetic", difficulty],
            spec={"labels": labels, "values": values, "pair": [labels[idx_a], labels[idx_b]], "diff": diff},
        )

    def _gen_line_peak(
        self, task_id: str, image_path: Path, difficulty: Difficulty, seed: int, rng
    ) -> VisualTask:
        months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct"]
        n = {"easy": 6, "medium": 8, "hard": 10}[difficulty]
        x_labels = months[:n]

        vals = [rng.randint(25, 60) for _ in range(n)]
        peak_idx = rng.randrange(n)
        max_other = max(vals)
        delta = {"easy": 20, "medium": 10, "hard": 4}[difficulty]
        vals[peak_idx] = max_other + delta

        fig = Figure(figsize=(8.2, 5.0), dpi=150)
        ax = fig.add_subplot(111)
        ax.plot(x_labels, vals, marker="o", linewidth=2.6, markersize=7, color="#0D9488", label="Primary Series")

        if difficulty == "hard":
            distractor = [rng.randint(20, max_other + 2) for _ in range(n)]
            ax.plot(
                x_labels,
                distractor,
                marker="s",
                linestyle="--",
                linewidth=2.0,
                markersize=6,
                color="#DC2626",
                label="Baseline Series",
            )
            ax.legend(loc="upper left", frameon=True)
            title = "Primary Series vs Baseline Series Over Time"
            q_target = "the Primary Series"
        else:
            title = "Monthly Sensor Throughput"
            q_target = "the line chart"

        if difficulty == "easy":
            for x, y in zip(x_labels, vals):
                ax.annotate(str(y), (x, y), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=9)

        ax.set_title(title, fontsize=14, fontweight="bold", pad=12)
        ax.set_ylabel("Throughput", fontsize=11)
        ax.set_ylim(0, max(vals) + 22)
        ax.grid(True, linestyle="--", alpha=0.45)
        fig.tight_layout()
        fig.savefig(image_path, facecolor="#FFFFFF")

        peak_month = x_labels[peak_idx]
        question = f"In which month does {q_target} reach its highest value? Reply with the month abbreviation."
        return VisualTask(
            task_id=task_id,
            category=self.category,
            subtype="line_peak",
            difficulty=difficulty,
            seed=seed,
            question=question,
            image_path=str(image_path),
            ground_truth=GroundTruth(
                answer=peak_month,
                answer_type="exact_string",
                metadata={"series": dict(zip(x_labels, vals)), "peak_value": vals[peak_idx]},
            ),
            tags=["chart", "line", "peak", difficulty],
            spec={"x": x_labels, "y": vals, "peak_month": peak_month},
        )

    def _gen_pie_largest(
        self, task_id: str, image_path: Path, difficulty: Difficulty, seed: int, rng
    ) -> VisualTask:
        pool = rng.choice(CATEGORY_POOLS)
        n = {"easy": 4, "medium": 5, "hard": 6}[difficulty]
        labels = pool[:n]

        if difficulty == "easy":
            weights = [10, 18, 27, 45]
        elif difficulty == "medium":
            weights = [12, 16, 20, 23, 29]
        else:
            weights = [13, 15, 16, 17, 18, 21]
        rng.shuffle(weights)
        largest_idx = weights.index(max(weights))
        largest_label = labels[largest_idx]

        fig = Figure(figsize=(7.6, 5.4), dpi=150)
        ax = fig.add_subplot(111)
        autopct = "%1.0f%%" if difficulty == "easy" else None
        wedges, texts, *rest = ax.pie(
            weights,
            labels=labels if difficulty != "hard" else None,
            colors=PALETTE[:n],
            autopct=autopct,
            startangle=rng.randint(0, 359),
            wedgeprops={"edgecolor": "#FFFFFF", "linewidth": 2},
        )
        if difficulty == "hard":
            ax.legend(wedges, labels, title="Segments", loc="center left", bbox_to_anchor=(0.95, 0.5))
        ax.set_title("Resource Allocation Share", fontsize=14, fontweight="bold", pad=10)
        fig.tight_layout()
        fig.savefig(image_path, facecolor="#FFFFFF")

        question = "Which segment occupies the largest slice in the pie chart? Reply with the exact segment name."
        return VisualTask(
            task_id=task_id,
            category=self.category,
            subtype="pie_largest",
            difficulty=difficulty,
            seed=seed,
            question=question,
            image_path=str(image_path),
            ground_truth=GroundTruth(
                answer=largest_label,
                answer_type="exact_string",
                metadata={"shares": dict(zip(labels, weights))},
            ),
            tags=["chart", "pie", "proportion", difficulty],
            spec={"labels": labels, "weights": weights, "largest": largest_label},
        )
