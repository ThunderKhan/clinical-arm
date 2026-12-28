import unittest
from review_queue import classify
from align import norm, spans


class Checks(unittest.TestCase):
    def test_flags(self):
        for a, b in [
            ("≥5 mg", ">5 mg"),
            ("5 mg", "5 g"),
            ("no fever", "fever"),
            ("12 weeks", "13 weeks"),
            ("5.6 mg", "56 mg"),
        ]:
            self.assertEqual(classify(a, dict(snippet=b)), "quarantine")

    def test_normalization(self):
        self.assertEqual(norm("≥ 5 MG"), norm(">= 5 mg"))
        self.assertEqual(
            classify("Age 18 years", dict(snippet="1. AGE 18 years")),
            "normalized_substring",
        )

    def test_provenance(self):
        hits = list(spans([dict(page=2, native="", ocr="Original Text")]))
        self.assertEqual(hits, [dict(page=2, source="ocr", snippet="Original Text")])


if __name__ == "__main__":
    unittest.main()
