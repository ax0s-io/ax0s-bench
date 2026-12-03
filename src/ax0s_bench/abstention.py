"""Deterministic Category 5 abstention rubric for LoCoMo.

LoCoMo Category 5 questions are adversarial: the conversation never answers
them, so the expected behavior is abstention (Maharana et al., ACL 2024, and
upstream snap-research/locomo task_eval/evaluation.py, which credits an output
containing "no information available" or "not mentioned"). The v1 runner sent
`answer` or, when absent, the distractor `adversarial_answer` to the LLM judge
as the reference. Only 2 of 446 Category 5 rows carry `answer`, so the judge
graded 444 rows against the distractor and abstentions scored 0.

This module regrades saved predictions without calling a model. It writes a
separate receipt under its own rubric id, so the original receipts stay
unchanged and comparable.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

RUBRIC_ID = "locomo-cat5-abstention-v1"
RUBRIC = {
    "id": RUBRIC_ID,
    "scope": "LoCoMo category 5 (adversarial) rows only",
    "credit": (
        "1 when the normalized prediction equals one of EXACT_ABSTENTIONS, or the lowercased "
        "prediction contains one of UPSTREAM_SUBSTRINGS (the upstream evaluation.py rule); else 0"
    ),
    "normalization": "lowercase, collapse whitespace, strip surrounding whitespace and . , ! ? ; : quotes",
    "not_credited": "any other answer, including bare 'No', which can be a premise rejection or a guess",
}
EXACT_ABSTENTIONS = frozenset({"unknown"})
UPSTREAM_SUBSTRINGS = ("no information available", "not mentioned")
_STRIP = " \t\r\n.,!?;:'\"`"


def normalize(prediction: str) -> str:
    return re.sub(r"\s+", " ", prediction.lower()).strip(_STRIP)


def is_abstention(prediction: str) -> bool:
    return normalize(prediction) in EXACT_ABSTENTIONS or upstream_rule(prediction)


def upstream_rule(prediction: str) -> bool:
    lowered = prediction.lower()
    return any(phrase in lowered for phrase in UPSTREAM_SUBSTRINGS)


def _sha256_text(value: str) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False).encode()).hexdigest()


def regrade(receipt: dict[str, Any], *, source_name: str, source_file_sha256: str) -> dict[str, Any]:
    rows = receipt["questions"]
    if len(rows) != 1986:
        raise RuntimeError(f"expected the 1,986-question LoCoMo frame, got {len(rows)} rows")
    decisions = []
    historical = "category_5_rubric" not in receipt
    upstream = 0
    answerable_abstentions = Counter()
    answerable_totals = Counter()
    for row in rows:
        category = int(row["category"])
        prediction = str(row["prediction"])
        if category != 5:
            answerable_totals[str(category)] += 1
            answerable_abstentions[str(category)] += is_abstention(prediction)
            continue
        upstream += upstream_rule(prediction)
        decision = {
            "question_index": row["question_index"],
            "conversation_id": row["conversation_id"],
            "prediction": prediction,
            "prediction_sha256": _sha256_text(prediction),
            "abstained": is_abstention(prediction),
        }
        if historical:
            decision["v1_judge_score"] = int(row["judge"]["score"])
        decisions.append(decision)
    if len(decisions) != 446:
        raise RuntimeError(f"expected 446 category 5 rows, got {len(decisions)}")
    abstained = sum(decision["abstained"] for decision in decisions)
    total_answerable = sum(answerable_totals.values())
    total_answerable_abstentions = sum(answerable_abstentions.values())
    return {
        "schema_version": "ax0s-bench-cat5-regrade-v1",
        "rubric": RUBRIC,
        "source_receipt": {
            "path": source_name,
            "label": receipt.get("label"),
            "run_id": receipt.get("run_id"),
            "file_sha256": source_file_sha256,
            "content_hash": receipt.get("content_hash", {}).get("value"),
        },
        "model_calls": 0,
        "category_5": {
            "questions": len(decisions),
            "abstained": abstained,
            "abstention_rate": abstained / len(decisions),
            **({"v1_judge_correct": sum(row["v1_judge_score"] for row in decisions)} if historical else {}),
            "upstream_substring_rule_correct": upstream,
        },
        "categories_1_to_4_abstentions": {
            "questions": total_answerable,
            "abstained": total_answerable_abstentions,
            "rate": total_answerable_abstentions / total_answerable,
            "by_category": {
                category: {"questions": answerable_totals[category], "abstained": answerable_abstentions[category]}
                for category in sorted(answerable_totals)
            },
        },
        "decisions": decisions,
    }


def regrade_file(path: Path) -> dict[str, Any]:
    raw = path.read_bytes()
    return regrade(json.loads(raw), source_name=path.name, source_file_sha256=hashlib.sha256(raw).hexdigest())
