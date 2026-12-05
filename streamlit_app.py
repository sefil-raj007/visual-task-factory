"""Visual Task Factory — Main Streamlit multipage application entrypoint."""

from __future__ import annotations

import streamlit as st

st.set_page_config(
    page_title="Visual Task Factory",
    page_icon=":material/visibility:",
    layout="wide",
    initial_sidebar_state="expanded",
)

if "generated_task" not in st.session_state:
    st.session_state["generated_task"] = None
if "benchmark_report" not in st.session_state:
    st.session_state["benchmark_report"] = None
if "benchmark_tasks" not in st.session_state:
    st.session_state["benchmark_tasks"] = {}

pages = [
    st.Page(
        "app_pages/factory_studio.py",
        title="Task factory studio",
        icon=":material/precision_manufacturing:",
        default=True,
    ),
    st.Page(
        "app_pages/benchmark_runner.py",
        title="Benchmark & leaderboard",
        icon=":material/leaderboard:",
    ),
    st.Page(
        "app_pages/failure_diagnostics.py",
        title="Failure explorer",
        icon=":material/troubleshoot:",
    ),
]

nav = st.navigation(pages)

with st.sidebar:
    st.markdown("### Visual Task Factory")
    st.caption(
        "Deterministic synthetic visual tasks with programmatic ground truth, "
        "pallets/click CLI, and Harbor v0.25.x task packaging."
    )
    st.divider()
    st.caption("Pipeline stages")
    st.markdown(
        "1. **Synthesize** image + spec\n"
        "2. **Package** for Harbor v0.25.x\n"
        "3. **Predict** via VLM / CV baseline\n"
        "4. **Verify** & diagnose failures"
    )

nav.run()
