"""Independent deterministic answer extraction and verification engine."""

from __future__ import annotations

import re

from vtf.models import ModelPrediction, VerificationResult, VisualTask

REFUSAL_PHRASES = (
    "i cannot",
    "i can't",
    "unable to",
    "cannot determine",
    "not possible to",
    "i am sorry",
    "as an ai",
)


class Verifier:
    """Verifies multimodal model outputs against programmatic ground truth."""

    def verify(self, task: VisualTask, prediction: ModelPrediction) -> VerificationResult:
        raw = (prediction.raw_response or "").strip()
        gt = task.ground_truth

        if not raw or any(p in raw.lower() for p in REFUSAL_PHRASES):
            return VerificationResult(
                task_id=task.task_id,
                model_name=prediction.model_name,
                category=task.category,
                subtype=task.subtype,
                difficulty=task.difficulty,
                is_correct=False,
                score=0.0,
                expected_answer=gt.answer,
                extracted_answer="",
                raw_response=raw,
                error_type="empty_or_refusal",
                numeric_error=None,
                latency_ms=prediction.latency_ms,
                notes="Model returned empty output or refused the task.",
            )

        if gt.answer_type == "numeric":
            return self._verify_numeric(task, prediction, raw)
        if gt.answer_type == "time_hhmm":
            return self._verify_time(task, prediction, raw)
        if gt.answer_type == "boolean":
            return self._verify_boolean(task, prediction, raw)
        return self._verify_exact_string(task, prediction, raw)

    def _verify_numeric(
        self, task: VisualTask, prediction: ModelPrediction, raw: str
    ) -> VerificationResult:
        gt = task.ground_truth
        expected_val = float(gt.answer)
        extracted_str, parsed_val = self._extract_number(raw)

        if parsed_val is None:
            return VerificationResult(
                task_id=task.task_id,
                model_name=prediction.model_name,
                category=task.category,
                subtype=task.subtype,
                difficulty=task.difficulty,
                is_correct=False,
                score=0.0,
                expected_answer=gt.answer,
                extracted_answer="",
                raw_response=raw,
                error_type="format_mismatch",
                numeric_error=None,
                latency_ms=prediction.latency_ms,
                notes="No numeric value could be extracted from response.",
            )

        err = abs(parsed_val - expected_val)
        is_correct = err <= gt.tolerance + 1e-9
        if is_correct:
            error_type = "correct"
            score = 1.0
        elif abs(err - 1.0) < 1e-6:
            error_type = "off_by_one"
            score = 0.0
        elif err <= max(5.0, abs(expected_val) * 0.15):
            error_type = "near_miss_numeric"
            score = 0.0
        else:
            error_type = "large_numeric_error"
            score = 0.0

        return VerificationResult(
            task_id=task.task_id,
            model_name=prediction.model_name,
            category=task.category,
            subtype=task.subtype,
            difficulty=task.difficulty,
            is_correct=is_correct,
            score=score,
            expected_answer=gt.answer,
            extracted_answer=extracted_str,
            raw_response=raw,
            error_type=error_type,
            numeric_error=round(err, 3),
            latency_ms=prediction.latency_ms,
            notes=f"Tolerance={gt.tolerance}",
        )

    def _verify_time(
        self, task: VisualTask, prediction: ModelPrediction, raw: str
    ) -> VerificationResult:
        gt = task.ground_truth
        exp_h, exp_m = (int(x) for x in gt.answer.split(":"))
        exp_total = (exp_h % 12) * 60 + exp_m

        match = re.search(r"\b(\d{1,2})\s*:\s*(\d{2})\b", raw)
        if not match:
            return VerificationResult(
                task_id=task.task_id,
                model_name=prediction.model_name,
                category=task.category,
                subtype=task.subtype,
                difficulty=task.difficulty,
                is_correct=False,
                score=0.0,
                expected_answer=gt.answer,
                extracted_answer="",
                raw_response=raw,
                error_type="format_mismatch",
                numeric_error=None,
                latency_ms=prediction.latency_ms,
                notes="Expected HH:MM time format.",
            )

        pred_h = int(match.group(1))
        pred_m = int(match.group(2))
        if not (0 <= pred_h <= 23 and 0 <= pred_m <= 59):
            return VerificationResult(
                task_id=task.task_id,
                model_name=prediction.model_name,
                category=task.category,
                subtype=task.subtype,
                difficulty=task.difficulty,
                is_correct=False,
                score=0.0,
                expected_answer=gt.answer,
                extracted_answer=f"{pred_h:02d}:{pred_m:02d}",
                raw_response=raw,
                error_type="format_mismatch",
                numeric_error=None,
                latency_ms=prediction.latency_ms,
                notes="Parsed time out of valid bounds.",
            )

        pred_h12 = pred_h % 12
        pred_total = pred_h12 * 60 + pred_m
        raw_diff = abs(pred_total - exp_total)
        minute_dist = min(raw_diff, 720 - raw_diff)

        is_correct = minute_dist <= gt.tolerance
        if is_correct:
            error_type = "correct"
            score = 1.0
        elif pred_h12 != (exp_h % 12) and abs(pred_m - exp_m) <= 3:
            error_type = "time_hour_error"
            score = 0.0
        else:
            error_type = "time_minute_drift"
            score = 0.0

        extracted_fmt = f"{(12 if pred_h12 == 0 else pred_h12):02d}:{pred_m:02d}"
        return VerificationResult(
            task_id=task.task_id,
            category=task.category,
            subtype=task.subtype,
            difficulty=task.difficulty,
            model_name=prediction.model_name,
            is_correct=is_correct,
            score=score,
            expected_answer=gt.answer,
            extracted_answer=extracted_fmt,
            raw_response=raw,
            error_type=error_type,
            numeric_error=float(minute_dist),
            latency_ms=prediction.latency_ms,
            notes=f"Minute distance={minute_dist}, tolerance={gt.tolerance}",
        )

    def _verify_boolean(
        self, task: VisualTask, prediction: ModelPrediction, raw: str
    ) -> VerificationResult:
        gt = task.ground_truth
        norm = raw.lower()
        extracted = ""
        if re.search(r"\b(yes|true)\b", norm):
            extracted = "yes"
        elif re.search(r"\b(no|false)\b", norm):
            extracted = "no"

        expected_norm = "yes" if gt.answer.lower() in ("yes", "true") else "no"
        is_correct = extracted == expected_norm
        error_type = "correct" if is_correct else ("format_mismatch" if not extracted else "wrong_boolean")
        return VerificationResult(
            task_id=task.task_id,
            model_name=prediction.model_name,
            category=task.category,
            subtype=task.subtype,
            difficulty=task.difficulty,
            is_correct=is_correct,
            score=1.0 if is_correct else 0.0,
            expected_answer=gt.answer,
            extracted_answer=extracted,
            raw_response=raw,
            error_type=error_type,
            numeric_error=None,
            latency_ms=prediction.latency_ms,
        )

    def _verify_exact_string(
        self, task: VisualTask, prediction: ModelPrediction, raw: str
    ) -> VerificationResult:
        gt = task.ground_truth
        candidates = [gt.answer, *gt.aliases]
        norm_raw = self._normalize_text(raw)
        norm_expected = self._normalize_text(gt.answer)

        extracted = self._extract_token(raw, task)
        norm_extracted = self._normalize_text(extracted)

        is_correct = any(
            norm_extracted == self._normalize_text(c)
            or re.search(rf"\b{re.escape(self._normalize_text(c))}\b", norm_raw)
            for c in candidates
        )

        # Avoid accidental match if model lists multiple competing categories
        if is_correct and task.category == "charts" and task.subtype in ("bar_extrema", "pie_largest"):
            # Check if response equals or cleanly highlights expected without ambiguity
            if norm_extracted != norm_expected and len(norm_raw.split()) > 12:
                is_correct = norm_expected in norm_raw.splitlines()[-1].lower()

        error_type = "correct" if is_correct else (
            "coordinate_mismatch" if task.category == "comparison" else "spatial_or_label_confusion"
        )
        return VerificationResult(
            task_id=task.task_id,
            model_name=prediction.model_name,
            category=task.category,
            subtype=task.subtype,
            difficulty=task.difficulty,
            is_correct=is_correct,
            score=1.0 if is_correct else 0.0,
            expected_answer=gt.answer,
            extracted_answer=extracted,
            raw_response=raw,
            error_type=error_type,
            numeric_error=None,
            latency_ms=prediction.latency_ms,
        )

    @staticmethod
    def _normalize_text(text: str) -> str:
        cleaned = re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()
        return re.sub(r"\s+", " ", cleaned)

    @staticmethod
    def _extract_number(raw: str) -> tuple[str, float | None]:
        # Prefer numbers near "answer:" or at the end of concise answers
        tagged = re.search(r"(?:answer|result|value|total|count)\s*[:=is]+\s*\$?(-?\d+(?:\.\d+)?)", raw, re.I)
        if tagged:
            val_str = tagged.group(1)
            return val_str, float(val_str)

        matches = re.findall(r"-?\d+(?:\.\d+)?", raw.replace(",", ""))
        if not matches:
            return "", None
        # Last number often holds final conclusion in CoT responses, first in direct replies
        chosen = matches[-1] if len(matches) > 1 and len(raw.split()) > 6 else matches[0]
        return chosen, float(chosen)

    @staticmethod
    def _extract_token(raw: str, task: VisualTask) -> str:
        if task.category == "comparison":
            coord = re.search(r"\bR\s*(\d+)\s*,?\s*C\s*(\d+)\b", raw, re.I)
            if coord:
                return f"R{coord.group(1)}C{coord.group(2)}"
        tagged = re.search(r"(?:answer|category|segment|color|shape|month)\s*[:=]\s*([A-Za-z0-9_-]+)", raw, re.I)
        if tagged:
            return tagged.group(1)
        cleaned = re.sub(r"[.\n\"'`]+", " ", raw).strip()
        words = cleaned.split()
        if len(words) == 1:
            return words[0]
        return cleaned[:48]
