# Innodata AI Hackathon — Submission Form Ready-to-Paste Answers

Below are the exact fields shown in your submission form screenshot, aligned with the **Visual Task Factory** challenge, **`pallets/click`** compulsory repository (`v8.5.0`, commit `8b19813f2bfca99f1018a587a8cf54fc959f2e5d`), and **Harbor v0.25.x** task packaging.

---

## 1. Challenges *
Select:
```text
Visual Task Factory
```

---

## 2. Prototype Brief * (964 / 1024 characters)
```text
Visual Task Factory (VTF) is an automated synthetic visual benchmark and Harbor v0.25.x task-packaging pipeline built on pallets/click (commit 8b19813f2bfca99f1018a587a8cf54fc959f2e5d). It generates deterministic visual stimuli paired with programmatic ground truth across 6 reasoning domains (14 subtypes): charts, BFS-verified spatial grids & occlusion, dense counting, analog clocks/gauges, table OCR/aggregation, and spot-the-difference—scaling across Easy/Medium/Hard tiers plus 5 visual perturbations (blur, JPEG artifacts, tilt, low contrast, combined stress). An independent zero-leakage verifier parses prose, checks tolerances, classifies failures (off_by_one, time_minute_drift, spatial confusion), and exports compliant Harbor v0.25.x packages passing nop (0.0) and oracle (1.0) validation across Gemini, OpenAI-compatible VLMs, a real pixel-CV baseline, and an interactive Streamlit studio.
```

---

## 3. Technology Stack being used * (510 / 1024 characters)
```text
Python 3.15, pallets/click v8.5.0 (CLI & Harbor pinned baseline repo), Harbor v0.25.x & Docker (containerized task packaging: instruction.md, solution/, tests/, environment/Dockerfile, task.toml), Pillow & Matplotlib (synthetic visual task rendering & 11-slide Innodata PDF deck), NumPy & Pandas (pixel-CV baseline & benchmark aggregation), Google Gemini & OpenAI-Compatible Vision REST APIs, Streamlit 1.66 & Altair (multipage Studio, Leaderboard, Failure Explorer), and pytest / unittest / Streamlit AppTest.
```

---

## 4. GitHub Public Repository Link *
The local repository at `C:\Users\sef1l\.gemini\antigravity\scratch\visual-task-factory` contains the complete runnable source code, 6 validated Harbor v0.25.x packages (`outputs/harbor_tasks/`), `pallets/click` CLI, Streamlit app, automated test suite, and submission assets.

To publish it as a public GitHub repository:
1. Create a new **Public** repository on GitHub named `visual-task-factory` (do not initialize with README).
2. Run in PowerShell inside `C:\Users\sef1l\.gemini\antigravity\scratch\visual-task-factory`:
```powershell
git config user.name "<Your Name>"
git config user.email "<your_email@example.com>"
git add -A
git commit -m "Visual Task Factory: pallets/click CLI, Harbor v0.25.x exporter, and 11-slide Innodata deck"
git remote add origin https://github.com/<YOUR_USERNAME>/visual-task-factory.git
git branch -M main
git push -u origin main
```
3. Paste `https://github.com/<YOUR_USERNAME>/visual-task-factory` into the **GitHub Public Repository Link** field.

---

## 5. Demo Video Link * (90-Second Recording Guide)
Record a quick 60–90 second screen recording (with OBS, Loom, or Windows Snipping Tool / Clipchamp), upload as Unlisted YouTube / Loom / Google Drive (anyone with link can view), and paste the URL:

1. **0:00–0:15 — Problem & Architecture**: Show `README.md` or Slide 5/7 of the Innodata Solution Deck explaining synthetic visual task generation + `pallets/click` + Harbor v0.25.x zero-leakage packaging.
2. **0:15–0:40 — Task Factory Studio & Harbor Export**: Run `streamlit run streamlit_app.py`. Generate a `charts` (`bar_extrema`) or `instruments` (`analog_clock`) task, verify a model live, and click **Export Harbor package & validate (nop / oracle)** to show `nop=0.0`, `oracle=1.0`, and `zero_leakage=True`.
3. **0:40–1:05 — Benchmark & Leaderboard**: Switch to **Benchmark & leaderboard**, click **Generate suite & run evaluation** (54 tasks), and highlight the domain accuracy chart, difficulty degradation curve, and domain × difficulty heatmap.
4. **1:05–1:30 — Failure Explorer & CLI/Tests**: Switch to **Failure explorer**, filter failures (`off_by_one`, `time_minute_drift`), click **Export failures (JSONL)**, and briefly show `python -m vtf.cli validate-harbor --dir outputs/harbor_tasks` (6/6 passed) and `python -m unittest discover -s tests -v` passing all 14 tests.

---

## 6. Upload your solution deck *
Before uploading, optionally replace `[Your Team Name]` and `[Your Team Leader Name]` in `scripts/build_solution_deck.py` and re-run `python scripts/build_solution_deck.py`.

Upload this generated 11-slide Innodata AI Hackathon PDF file (under 200 KB — well within the 5 MB limit):
`C:\Users\sef1l\.gemini\antigravity\scratch\visual-task-factory\submission\Visual_Task_Factory_Solution_Deck.pdf`
