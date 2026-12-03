import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/validate_public_receipts.py"
spec = importlib.util.spec_from_file_location("validate_public_receipts", SCRIPT)
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)


class PublicReceiptTest(unittest.TestCase):
    def test_walk_rejects_adversarial_answer(self):
        receipt = {"questions": [{"adversarial_answer": "Distractor text"}]}
        with self.assertRaisesRegex(AssertionError, r"forbidden public receipt key \$\.questions\[0\]\.adversarial_answer"):
            list(validator.walk(receipt))
