"""Failure Mode Explorer page: inspect error taxonomy and individual failed tasks."""

from __future__ import annotations

import json

import altair as alt
import pandas as pd
import streamlit as st

st.title("Failure diagnostics & error inspector")
st.caption(
    "Pinpoint exact failure patterns across task domains, difficulty tiers, and error classes."
)

report = st.session_state.get("benchmark_report")
tasks_map = st.session_state.get("benchmark_tasks", {})

if report is None:
    st.info(
        "Run an evaluation on the **Benchmark & leaderboard** page first to populate failure diagnostics.",
        title="No benchmark run yet",
    )
    st.stop()

results_df = pd.DataFrame(report["results"])
err_df = pd.DataFrame(report["summary"]["error_breakdown"])

c_left, c_right = st.columns([1.1, 1.0], gap="large")
with c_left:
    with st.container(border=True):
        st.subheader("Error taxonomy distribution")
        if err_df.empty:
            st.success("Zero failures recorded across all evaluated tasks.", title="Perfect run")
        else:
            err_chart = (
                alt.Chart(err_df)
                .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
                .encode(
                    y=alt.Y("error_type:N", sort="-x", title="Error classification"),
                    x=alt.X("count:Q", title="Failure count"),
                    color=alt.Color("model:N", title="Model"),
                    tooltip=["model", "error_type", "count"],
                )
                .properties(height=300)
            )
            st.altair_chart(err_chart, width="stretch", alt="Error breakdown bar chart")

with c_right:
    with st.container(border=True):
        st.subheader("Filter predictions")
        model_filter = st.selectbox(
            "Model",
            options=["All", *sorted(results_df["model_name"].unique().tolist())],
        )
        status_filter = st.segmented_control(
            "Outcome",
            options=["Failures only", "All results", "Passes only"],
            default="Failures only",
        )
        cat_filter = st.multiselect(
            "Categories",
            options=sorted(results_df["category"].unique().tolist()),
            default=sorted(results_df["category"].unique().tolist()),
        )

filtered = results_df[results_df["category"].isin(cat_filter)]
if model_filter != "All":
    filtered = filtered[filtered["model_name"] == model_filter]
if status_filter == "Failures only":
    filtered = filtered[~filtered["is_correct"]]
elif status_filter == "Passes only":
    filtered = filtered[filtered["is_correct"]]

head_c1, head_c2 = st.columns([3, 1], vertical_alignment="bottom")
with head_c1:
    st.subheader(f"Filtered records ({len(filtered)})")
with head_c2:
    failures_only = results_df[~results_df["is_correct"]]
    jsonl_lines = []
    for _, frow in failures_only.iterrows():
        tmeta = tasks_map.get(frow["task_id"], {})
        jsonl_lines.append(
            json.dumps(
                {
                    "task_id": frow["task_id"],
                    "model_name": frow["model_name"],
                    "category": frow["category"],
                    "subtype": frow["subtype"],
                    "difficulty": frow["difficulty"],
                    "image_path": tmeta.get("image_path", ""),
                    "question": tmeta.get("question", ""),
                    "expected_answer": frow["expected_answer"],
                    "model_raw_response": frow["raw_response"],
                    "error_type": frow["error_type"],
                }
            )
        )
    st.download_button(
        "Export failures (JSONL)",
        data="\n".join(jsonl_lines),
        file_name="vtf_failed_tasks.jsonl",
        mime="application/jsonl",
        disabled=failures_only.empty,
        icon=":material/download:",
        width="stretch",
    )
st.dataframe(
    filtered[
        [
            "task_id",
            "model_name",
            "category",
            "subtype",
            "difficulty",
            "is_correct",
            "expected_answer",
            "extracted_answer",
            "error_type",
            "numeric_error",
        ]
    ],
    width="stretch",
    hide_index=True,
    alt="Filtered task verification results",
)

if not filtered.empty:
    st.subheader("Visual task inspector")
    selected_idx = st.selectbox(
        "Inspect record",
        options=filtered.index.tolist(),
        format_func=lambda idx: (
            f"{filtered.loc[idx, 'model_name']} | {filtered.loc[idx, 'task_id']} "
            f"({filtered.loc[idx, 'error_type']})"
        ),
    )
    row = filtered.loc[selected_idx]
    task_meta = tasks_map.get(row["task_id"], {})

    vis_col, det_col = st.columns([1.2, 1.0], gap="large")
    with vis_col:
        if task_meta.get("image_path"):
            st.image(
                task_meta["image_path"],
                alt=f"Inspected task {row['task_id']}",
                width="stretch",
            )
    with det_col:
        with st.container(border=True):
            st.markdown(f"**Question:** {task_meta.get('question', 'N/A')}")
            st.markdown(f"**Expected ground truth:** `{row['expected_answer']}`")
            st.markdown(f"**Model raw output:** `{row['raw_response']}`")
            st.markdown(f"**Extracted token:** `{row['extracted_answer']}`")
            st.markdown(f"**Classification:** `{row['error_type']}`")
            if row["notes"]:
                st.caption(f"Verifier notes: {row['notes']}")
