from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from ax0s_bench.abstention import RUBRIC_ID, is_abstention, regrade, regrade_file
from ax0s_bench.runner import canonical_hash, verify_hashed_json

ROOT = Path(__file__).resolve().parent.parent
# Category 5 abstentions under locomo-cat5-abstention-v1, recorded when the rubric was introduced.
EXPECTED = {"ax0s-a2700dd": 428, "ax0s-bcd8710": 432, "hindsight-0.9.1": 435, "mem0-2.0.18": 436}


class AbstentionRubricTest(unittest.TestCase):
    def test_rubric_cases(self):
        for text in ("Unknown", "unknown.", "  UNKNOWN!  ", "Not mentioned in the conversation.", "No information available"):
            self.assertTrue(is_abstention(text), text)
        for text in ("No", "Unknown location", "Spanish", "", "It is unknown whether she went", "not  mentioned"):
            self.assertFalse(is_abstention(text), text)

    def test_new_protocol_regrade_omits_historical_scores(self):
        source = json.loads((ROOT / "receipts/redacted/ax0s-a2700dd.json").read_text())
        source["category_5_rubric"] = RUBRIC_ID
        result = regrade(source, source_name="test", source_file_sha256="unused")
        self.assertNotIn("v1_judge_correct", result["category_5"])
        self.assertTrue(all("v1_judge_score" not in row for row in result["decisions"]))

    def test_cli_rejects_output_equal_to_input(self):
        original = (ROOT / "receipts/redacted/ax0s-a2700dd.json").read_bytes()
        with TemporaryDirectory() as tmp:
            source, alias = Path(tmp) / "receipt.json", Path(tmp) / "alias.json"
            source.write_bytes(original)
            alias.symlink_to(source)
            result = subprocess.run(
                [sys.executable, "-m", "ax0s_bench.cli", "regrade-cat5", "--receipt", str(source), "--out", str(alias)],
                capture_output=True, text=True,
            )
            self.assertNotEqual(0, result.returncode)
            self.assertIn("--out must not refer to the same file as --receipt", result.stderr)
            self.assertTrue(alias.is_symlink())
            self.assertEqual(original, source.read_bytes())

    def test_committed_regrades_match_their_sources(self):
        for name, abstained in EXPECTED.items():
            source = ROOT / "receipts/redacted" / f"{name}.json"
            committed = ROOT / "receipts/regrade" / f"cat5-abstention-v1-{name}.json"
            verify_hashed_json(committed)
            payload = json.loads(committed.read_text())
            recorded = payload.pop("content_hash")["value"]
            self.assertEqual(RUBRIC_ID, payload["rubric"]["id"])
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), payload["source_receipt"]["file_sha256"])
            recomputed = regrade_file(source)
            self.assertEqual(recorded, canonical_hash(recomputed), name)
            self.assertEqual(abstained, recomputed["category_5"]["abstained"], name)
            self.assertEqual(0, recomputed["model_calls"])


if __name__ == "__main__":
    unittest.main()
