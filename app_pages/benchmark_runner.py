"""Benchmark & Leaderboard page: generate suites and evaluate multimodal models."""

from __future__ import annotations

import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from vtf.evaluators import BUILTIN_ADAPTERS, build_adapter
from vtf.generators import ALL_CATEGORIES, ALL_DIFFICULTIES
from vtf.perturbations import ALL_PERTURBATIONS
from vtf.runner import BenchmarkRunner

SUITE_OUT = Path("outputs/suite_run")

st.title("Benchmark suite & model leaderboard")
st.caption(
    "Generate balanced synthetic test suites across 6 visual reasoning domains, "
    "optionally apply real-world visual perturbations, and quantify where models succeed or degrade."
)

with st.container(border=True):
    st.subheader("Configure benchmark run")
    c1, c2 = st.columns([1.35, 1.0])
    with c1:
        selected_cats = st.pills(
            "Task categories",
            options=list(ALL_CATEGORIES),
            default=list(ALL_CATEGORIES),
            selection_mode="multi",
            key="bench_cats",
        )
        selected_diffs = st.pills(
            "Difficulty tiers",
            options=list(ALL_DIFFICULTIES),
            default=list(ALL_DIFFICULTIES),
            selection_mode="multi",
            key="bench_diffs",
        )
        perturbation = st.selectbox(
            "Visual robustness perturbation",
            options=list(ALL_PERTURBATIONS),
            index=0,
            key="bench_perturbation",
        )
    with c2:
        selected_models = st.pills(
            "Built-in evaluators",
            options=list(BUILTIN_ADAPTERS),
            default=list(BUILTIN_ADAPTERS),
            selection_mode="multi",
            key="bench_models",
        )
        col_a, col_b = st.columns(2)
        with col_a:
            per_bucket = st.number_input("Tasks per bucket", min_value=1, max_value=10, value=3)
        with col_b:
            base_seed = st.number_input("Base seed", min_value=1, max_value=999999, value=2026)

    live_exp = st.expander("Optional: add a live Vision API model to this benchmark", on_change="rerun")
    include_live = False
    live_provider = "gemini:gemini-3.5-flash-lite"
    live_key = ""
    live_base_url = ""
    if live_exp.open:
        include_live = st.checkbox("Include live Vision API model in run", value=False)
        lc1, lc2, lc3 = st.columns([1.2, 1.2, 1.4])
        with lc1:
            live_provider = st.selectbox(
                "Live model spec",
                options=["gemini:gemini-3.5-flash-lite", "openai:gpt-4o-mini"],
            )
        with lc2:
            live_key = st.text_input("API key", type="password", placeholder="Key (not stored)")
        with lc3:
            live_base_url = st.text_input(
                "Optional OpenAI-compatible Base URL",
                placeholder="https://api.openai.com/v1",
            )

    run_btn = st.button(
        "Generate suite & run evaluation",
        type="primary",
        icon=":material/play_arrow:",
        width="content",
    )

if run_btn:
    if not selected_cats or not selected_diffs or (not selected_models and not include_live):
        st.warning("Select at least one category, difficulty, and evaluator.", title="Incomplete selection")
    else:
        adapters = [build_adapter(m) for m in selected_models]
        if include_live:
            adapters.append(
                build_adapter(
                    live_provider,
                    api_key=live_key or None,
                    base_url=live_base_url or None,
                )
            )
        runner = BenchmarkRunner()
        with st.spinner("Synthesizing visual tasks and running independent verification..."):
            tasks = runner.create_suite(
                output_dir=SUITE_OUT,
                categories=list(selected_cats),
                difficulties=list(selected_diffs),
                tasks_per_bucket=int(per_bucket),
                base_seed=int(base_seed),
                perturbation=perturbation,
            )
            try:
                report = runner.evaluate(
                    tasks,
                    adapters,
                    output_path=SUITE_OUT / "benchmark_results.json",
                )
                report["perturbation"] = perturbation
                st.session_state["benchmark_report"] = report
                st.session_state["benchmark_tasks"] = {t.task_id: t.to_dict() for t in tasks}
            except Exception as exc:
                st.error(f"Evaluation failed: {exc}", title="Evaluator error")

report = st.session_state.get("benchmark_report")
if report is None:
    st.info(
        "Click **Generate suite & run evaluation** above to synthesize a fresh test suite "
        "and benchmark models.",
        title="Ready to benchmark",
    )
    st.stop()

summary = report["summary"]
lb_df = pd.DataFrame(summary["leaderboard"])
cat_df = pd.DataFrame(summary["category_matrix"])
diff_df = pd.DataFrame(summary["difficulty_matrix"])
heat_df = pd.DataFrame(summary.get("heatmap_matrix", []))

top_row = st.columns(4)
best = lb_df.iloc[0]
with top_row[0]:
    st.metric("Total tasks evaluated", report["task_count"])
with top_row[1]:
    st.metric("Top model", best["model"])
with top_row[2]:
    st.metric("Top accuracy", f"{best['accuracy_pct']:.1f}%")
with top_row[3]:
    st.metric("Perturbation", report.get("perturbation", "none"))

lb_head_col, lb_dl_col = st.columns([3, 1], vertical_alignment="bottom")
with lb_head_col:
    st.subheader("Model leaderboard")
with lb_dl_col:
    st.download_button(
        "Export full report (JSON)",
        data=json.dumps(report, indent=2),
        file_name="vtf_benchmark_results.json",
        mime="application/json",
        icon=":material/download:",
        width="stretch",
    )

st.dataframe(
    lb_df,
    width="stretch",
    hide_index=True,
    column_config={
        "model": st.column_config.TextColumn("Model"),
        "accuracy_pct": st.column_config.ProgressColumn(
            "Accuracy (%)", min_value=0, max_value=100, format="%.1f%%"
        ),
        "passed": st.column_config.NumberColumn("Passed"),
        "total": st.column_config.NumberColumn("Total"),
        "avg_latency_ms": st.column_config.NumberColumn("Avg latency (ms)", format="%.1f"),
        "weakest_category": st.column_config.TextColumn("Weakest domain"),
    },
    alt="Model benchmark leaderboard",
)

ch1, ch2 = st.columns(2, gap="large")
with ch1:
    with st.container(border=True):
        st.markdown("**Accuracy by visual task domain**")
        cat_chart = (
            alt.Chart(cat_df)
            .mark_bar(cornerRadiusTopRight=4, cornerRadiusTopLeft=4)
            .encode(
                x=alt.X("category:N", title="Task category"),
                xOffset="model:N",
                y=alt.Y("accuracy_pct:Q", title="Accuracy (%)", scale=alt.Scale(domain=[0, 100])),
                color=alt.Color("model:N", title="Model"),
                tooltip=["model", "category", "accuracy_pct", "passed", "total"],
            )
            .properties(height=310)
        )
        st.altair_chart(cat_chart, width="stretch", alt="Accuracy by category bar chart")

with ch2:
    with st.container(border=True):
        st.markdown("**Difficulty degradation curve**")
        diff_chart = (
            alt.Chart(diff_df)
            .mark_line(point=True, strokeWidth=3)
            .encode(
                x=alt.X("difficulty:N", sort=["easy", "medium", "hard"], title="Difficulty tier"),
                y=alt.Y("accuracy_pct:Q", title="Accuracy (%)", scale=alt.Scale(domain=[0, 100])),
                color=alt.Color("model:N", title="Model"),
                tooltip=["model", "difficulty", "accuracy_pct", "passed", "total"],
            )
            .properties(height=310)
        )
        st.altair_chart(diff_chart, width="stretch", alt="Accuracy degradation across difficulty tiers")

if not heat_df.empty:
    with st.container(border=True):
        st.markdown("**Domain × difficulty accuracy heatmap**")
        heat_model = st.selectbox(
            "Select model for heatmap",
            options=lb_df["model"].tolist(),
            key="heatmap_model_select",
        )
        sub_heat = heat_df[heat_df["model"] == heat_model]
        base = alt.Chart(sub_heat).encode(
            x=alt.X("category:N", title="Task domain"),
            y=alt.Y("difficulty:N", sort=["easy", "medium", "hard"], title="Difficulty tier"),
        )
        rects = base.mark_rect(cornerRadius=4).encode(
            color=alt.Color("accuracy_pct:Q", scale=alt.Scale(domain=[0, 100], scheme="blues"), title="Accuracy %"),
            tooltip=["category", "difficulty", "accuracy_pct", "passed", "total"],
        )
        labels = base.mark_text(fontWeight="bold").encode(
            text=alt.Text("accuracy_pct:Q", format=".0f"),
            color=alt.condition(alt.datum.accuracy_pct > 55, alt.value("white"), alt.value("#0F172A")),
        )
        st.altair_chart((rects + labels).properties(height=210), width="stretch", alt="Domain by difficulty accuracy heatmap")
