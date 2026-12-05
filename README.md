[README.md](https://github.com/user-attachments/files/35901320/README.md)
# Visual Task Factory

**Automated synthetic visual benchmark generation, deterministic ground-truth verification, and multimodal AI failure diagnostics.**

Visual Task Factory (VTF) evaluates how accurately Vision-Language Models (VLMs) and computer vision systems truly *understand* images — replacing brittle, human-labeled static datasets with infinitely reproducible, programmatically verified visual tasks.

---

## Key Capabilities

1. **Deterministic Synthetic Task Factory (`vtf/generators/`)**
   Generates crisp visual stimuli alongside exact programmatic ground truth across **6 visual reasoning domains** and **3 difficulty tiers (`easy`, `medium`, `hard`)**:
   - **Charts & Data Visualization**: Bar extrema (tallest/shortest), bar arithmetic differences, line chart peak detection (with multi-series distractors), and pie/donut share comparison.
   - **Spatial & Geometric Reasoning**: Relative left/right positioning, multi-layer occlusion depth ordering, and 2D obstacle grid navigation (verified via exact BFS shortest path).
   - **Object Counting & Distractors**: Shape + color counting under rising object density and controlled visual distractors.
   - **Analog Instrument Reading**: Analog clocks (with missing numerals on `hard`) and radial pressure gauges.
   - **Structured Table OCR & Aggregation**: Synthetic procurement tables testing cell lookup and multi-row category summation.
   - **Visual Anomaly Detection**: Side-by-side grid spot-the-difference across color and shape mutations.
   - **Visual Perturbation Stress-Testing (`vtf/perturbations.py`)**: Apply realistic degradations (`mild_blur`, `jpeg_artifacts`, `slight_tilt`, `low_contrast`, `combined_stress`) to test perceptual robustness under noisy conditions.

2. **Independent Deterministic Verifier (`vtf/verifier.py`)**
   Decoupled answer extraction and scoring engine supporting exact-string normalization, numeric tolerance checks, 12-hour clock wraparound distance, and structured failure classification (`off_by_one`, `near_miss_numeric`, `time_minute_drift`, `time_hour_error`, `spatial_or_label_confusion`, `coordinate_mismatch`, `format_mismatch`, `empty_or_refusal`).

3. **Pluggable Model Evaluators (`vtf/evaluators/`)**
   - `gemini:<model_id>` — Live Google Gemini Vision API adapter (`GEMINI_API_KEY`).
   - `openai:<model_id>` — Live OpenAI-compatible Vision API adapter (`OPENAI_API_KEY`, `OPENAI_BASE_URL` for OpenAI, OpenRouter, Ollama, or vLLM).
   - `heuristic-cv-baseline` — Genuine PIL/NumPy pixel-processing baseline (zero ground-truth access; shows where pixel diffing excels vs. where semantic/OCR reasoning fails).
   - `sim-vlm-frontier` & `sim-vlm-compact` — Deterministic seeded diagnostic profiles for offline benchmarking and CI.

4. **Interactive Streamlit Dashboard & CLI**
   - **Task Factory Studio**: Generate individual tasks on demand, inspect programmatic ground-truth specs, and test responses live.
   - **Benchmark & Leaderboard**: Run balanced suites (with optional Live Vision API + visual perturbations), inspect accuracy heatmaps and degradation curves, and export full JSON reports.
   - **Failure Explorer**: Filter failed predictions by error taxonomy, inspect stimulus PNGs side-by-side, and export failure slices as JSONL for SFT/RLVR fine-tuning.

---

## Architecture

```
Seed + Spec ──▶ Synthetic Generator ──▶ PNG Image + Question (to Model)
                       │
                       ▼
               Programmatic Ground Truth
                       │
                       ▼
Model Output ──▶ Independent Verifier ──▶ Error Taxonomy + Diagnostic Dashboard
```

---

## Quickstart

### 1. Install dependencies
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Launch the Interactive Dashboard
```bash
streamlit run streamlit_app.py
```

### 3. Run via `pallets/click` CLI & Harbor v0.25.x Exporter
```bash
# Run a full reproducible benchmark demo (54 tasks across 6 domains x 3 difficulties)
python -m vtf.cli demo --per-bucket 3 --seed 2026

# Stress-test models under combined visual degradations
python -m vtf.cli demo --per-bucket 3 --seed 2026 --perturbation combined_stress

# Generate a custom suite
python -m vtf.cli generate --out outputs/custom_suite --per-bucket 5 --seed 42

# Export Harbor v0.25.x task packages pinned to pallets/click (commit 8b19813f2bfca99f1018a587a8cf54fc959f2e5d)
python -m vtf.cli export-harbor --out outputs/harbor_tasks --seed 2026

# Validate Harbor packages (structural check, zero-leakage audit, nop=0.0 & oracle=1.0 matrix)
python -m vtf.cli validate-harbor --dir outputs/harbor_tasks

# With Docker + harbor==0.25.* installed, run native Harbor validation passes:
# harbor run -p outputs/harbor_tasks/<task_id> -a nop -k 1 -o outputs/harbor_eval --no-delete -y
# harbor run -p outputs/harbor_tasks/<task_id> -a oracle -k 1 -o outputs/harbor_eval --no-delete -y

# Evaluate models (including live Gemini or OpenAI-compatible endpoints)
export GEMINI_API_KEY="your-key"
python -m vtf.cli eval --manifest outputs/custom_suite/suite_manifest.json --models sim-vlm-frontier heuristic-cv-baseline gemini:gemini-2.5-flash
```

### 4. Run Automated Tests
```bash
python -m unittest discover -s tests -v
```

---

## Project Structure

```
visual-task-factory/
├── streamlit_app.py              # Multipage Streamlit dashboard entrypoint
├── app_pages/
│   ├── factory_studio.py         # Single-task studio & live verifier
│   ├── benchmark_runner.py       # Suite generator & leaderboard charts
│   └── failure_diagnostics.py    # Error taxonomy & visual failure inspector
├── vtf/
│   ├── models.py                 # VisualTask, GroundTruth, VerificationResult schemas
│   ├── perturbations.py          # Real-world visual noise & degradation pipeline
│   ├── verifier.py               # Independent answer extractor & error classifier
│   ├── runner.py                 # Suite orchestration & summary analytics
│   ├── harbor_export.py          # Harbor v0.25.x package exporter & validation matrix
│   ├── cli.py                    # pallets/click CLI entrypoint
│   ├── generators/               # 6 deterministic visual task generators
│   └── evaluators/               # Live VLM APIs, pixel-CV baseline, diagnostic profiles
├── tests/                        # Unit, Harbor, integration, and Streamlit AppTest suite
├── scripts/
│   └── build_solution_deck.py    # Programmatic Innodata AI Hackathon PDF deck generator
└── submission/                   # Challenge submission assets & PDF deck
```
