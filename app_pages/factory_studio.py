"""Task Factory Studio page: generate synthetic visual tasks and test answers live."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from vtf.evaluators import BUILTIN_ADAPTERS, build_adapter
from vtf.generators import ALL_CATEGORIES, ALL_DIFFICULTIES, GENERATORS, generate_task
from vtf.harbor_export import export_task_to_harbor, validate_harbor_package
from vtf.models import ModelPrediction, VisualTask
from vtf.perturbations import ALL_PERTURBATIONS
from vtf.verifier import Verifier

STUDIO_OUT = Path("outputs/studio")
HARBOR_STUDIO_OUT = Path("outputs/harbor_studio")

st.title("Visual Task Factory studio")
st.caption(
    "Generate synthetic visual reasoning tasks with exact programmatic ground truth "
    "and verify model or human answers immediately."
)

with st.container(border=True):
    col1, col2, col3, col4, col5 = st.columns([1.6, 1.8, 1.8, 1.5, 0.9], vertical_alignment="bottom")
    with col1:
        category = st.selectbox(
            "Task category",
            options=list(ALL_CATEGORIES),
            key="studio_category",
        )
    with col2:
        subtypes = list(GENERATORS[category].subtypes)
        subtype = st.selectbox(
            "Task subtype",
            options=subtypes,
            key="studio_subtype",
        )
    with col3:
        difficulty = st.segmented_control(
            "Difficulty tier",
            options=list(ALL_DIFFICULTIES),
            default="medium",
            key="studio_difficulty",
        )
    with col4:
        perturbation = st.selectbox(
            "Visual perturbation",
            options=list(ALL_PERTURBATIONS),
            key="studio_perturbation",
        )
    with col5:
        seed = st.number_input(
            "Seed",
            min_value=1,
            max_value=999999,
            value=42,
            step=1,
            key="studio_seed",
        )

    btn_col1, btn_col2 = st.columns([1, 3], vertical_alignment="center")
    with btn_col1:
        generate_clicked = st.button(
            "Generate visual task",
            type="primary",
            icon=":material/auto_awesome:",
            width="stretch",
        )

if generate_clicked or st.session_state.get("generated_task") is None:
    chosen_diff = difficulty or "medium"
    task = generate_task(
        category=category,
        output_dir=STUDIO_OUT,
        difficulty=chosen_diff,
        seed=int(seed),
        subtype=subtype,
        perturbation=perturbation,
    )
    st.session_state["generated_task"] = task.to_dict()

task = VisualTask.from_dict(st.session_state["generated_task"])

left, right = st.columns([1.25, 1.0], gap="large")

with left:
    with st.container(border=True):
        st.subheader("Generated visual stimulus")
        st.image(
            task.image_path,
            alt=f"Synthetic {task.category} ({task.subtype}) visual task image",
            width="stretch",
        )
        st.caption(f"Task ID: `{task.task_id}` • Tags: {', '.join(task.tags)}")

with right:
    with st.container(border=True):
        st.subheader("Visual question")
        st.info(task.question, icon=":material/help:")

        verifier = Verifier()
        st.markdown("**Test a response or run an evaluator**")
        mode = st.segmented_control(
            "Verification mode",
            options=["Manual answer", "Built-in model", "Live API"],
            default="Built-in model",
            key="studio_verify_mode",
        )

        if mode == "Manual answer":
            with st.form("manual_verify_form"):
                user_ans = st.text_input("Model or manual response", placeholder="Type an answer...")
                submitted = st.form_submit_button("Verify answer", type="primary")
            if submitted:
                pred = ModelPrediction(
                    task_id=task.task_id,
                    model_name="manual-input",
                    raw_response=user_ans,
                    latency_ms=0.0,
                )
                ver = verifier.verify(task, pred)
                if ver.is_correct:
                    st.success(
                        f"Verified correct! Extracted `{ver.extracted_answer}` == `{ver.expected_answer}`.",
                        title="Pass",
                    )
                else:
                    st.error(
                        f"Incorrect ({ver.error_type}). Extracted `{ver.extracted_answer or 'none'}`, "
                        f"expected `{ver.expected_answer}`.",
                        title="Fail",
                    )

        elif mode == "Built-in model":
            adapter_name = st.selectbox(
                "Select evaluator",
                options=list(BUILTIN_ADAPTERS),
                key="studio_builtin_adapter",
            )
            if st.button("Run evaluator on this task", type="primary", width="stretch"):
                adapter = build_adapter(adapter_name)
                pred = adapter.predict(task)
                ver = verifier.verify(task, pred)
                if ver.is_correct:
                    st.success(
                        f"**{adapter_name}** answered `{ver.raw_response}` (extracted `{ver.extracted_answer}`) "
                        f"in {ver.latency_ms:.1f} ms.",
                        title="Verified correct",
                    )
                else:
                    st.error(
                        f"**{adapter_name}** answered `{ver.raw_response}` -> `{ver.error_type}` "
                        f"(expected `{ver.expected_answer}`).",
                        title="Verification failed",
                    )

        else:
            provider = st.selectbox("Provider", ["gemini:gemini-3.5-flash-lite", "openai:gpt-4o-mini"])
            api_key = st.text_input("API key", type="password", placeholder="Enter key (not stored)")
            base_url = st.text_input(
                "Optional OpenAI-compatible Base URL",
                placeholder="https://api.openai.com/v1",
            )
            if st.button("Query live model & verify", type="primary", width="stretch"):
                if not api_key and provider.startswith("gemini:"):
                    st.warning("Provide an API key to query the live endpoint.", title="Missing key")
                else:
                    try:
                        adapter = build_adapter(provider, api_key=api_key or None, base_url=base_url or None)
                        pred = adapter.predict(task)
                        ver = verifier.verify(task, pred)
                        if ver.is_correct:
                            st.success(
                                f"Raw: `{ver.raw_response}` | Extracted: `{ver.extracted_answer}` "
                                f"({ver.latency_ms:.0f} ms)",
                                title="Verified correct",
                            )
                        else:
                            st.error(
                                f"Raw: `{ver.raw_response}` | Error: `{ver.error_type}` | "
                                f"Expected: `{ver.expected_answer}`",
                                title="Verification failed",
                            )
                    except Exception as exc:
                        st.error(f"API call failed: {exc}", title="Connection error")

    exp = st.expander("Inspect programmatic ground truth & metadata", on_change="rerun")
    if exp.open:
        st.json(
            {
                "answer": task.ground_truth.answer,
                "answer_type": task.ground_truth.answer_type,
                "tolerance": task.ground_truth.tolerance,
                "aliases": task.ground_truth.aliases,
                "spec": task.spec,
            }
        )

    harbor_box = st.container(border=True)
    with harbor_box:
        st.markdown("**Harbor v0.25.x package export (`pallets/click`)**")
        st.caption(
            "Package this visual task in Harbor v0.25.x format pinned to pallets/click "
            "with instruction.md, solution/, tests/, environment/Dockerfile, and task.toml."
        )
        if st.button(
            "Export Harbor package & validate (nop / oracle)",
            icon=":material/inventory_2:",
            width="stretch",
            key="studio_harbor_export",
        ):
            pkg_dir = export_task_to_harbor(task, HARBOR_STUDIO_OUT)
            val = validate_harbor_package(pkg_dir)
            if val["matrix_passed"]:
                st.success(
                    f"Exported `{pkg_dir}` • nop=`{val['nop_reward']}` • oracle=`{val['oracle_reward']}` "
                    f"• zero_leakage=`{val['zero_leakage']}`",
                    title="Harbor validation passed",
                )
            else:
                st.error(f"Validation failed: {val}", title="Harbor validation failed")
            st.code(
                f"{val.get('harbor_nop_cmd', '')}\n{val.get('harbor_oracle_cmd', '')}",
                language="bash",
            )
