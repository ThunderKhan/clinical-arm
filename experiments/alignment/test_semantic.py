from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from semantic import screen
from semantic_report import report


class Screening(unittest.TestCase):
    def test_guards(self):
        hit = dict(source="native", snippet="Age ≥ 18")
        high = [0, .99, .01]
        low = [.01, .01, .98]
        for text in ("Age > 18", "Age ≥ 19", "Not age ≥ 18"):
            self.assertEqual(screen(text, hit, [high, high]), "context_difference")
        self.assertEqual(screen("Age ≥ 18", hit, [high, low]), "uncertain")
        self.assertEqual(screen("Age ≥ 18", hit, None), "too_long")
        self.assertEqual(screen("Age ≥ 18", hit | dict(source="ocr"), [high, high]), "ocr_blocked")

    def test_coverage(self):
        with TemporaryDirectory() as d:
            q, s = Path(d)/"queue", Path(d)/"scores"
            item = dict(study="x", field="exclusion", ordinal=1, pages=[], text="a",
                        hits=[dict(source="native", snippet="a")])
            q.write_text(json.dumps(dict(items=[item])))
            row = dict(id=["x","exclusion",1,1], queue=sha256(q.read_bytes()).hexdigest(),
                       hint="possible_equivalent", review_only=True, scores=[[0,1,0]]*2)
            s.write_text(json.dumps(row))
            self.assertEqual(report(q,s)["criteria"]["has_possible_equivalent"], 1)
            for data in ("", (json.dumps(row)+"\n")*2, json.dumps(row | dict(queue="stale"))):
                s.write_text(data)
                with self.assertRaises(ValueError):
                    report(q,s)
