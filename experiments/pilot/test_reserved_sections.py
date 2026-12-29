from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import pymupdf
from reserved_sections import benchmark, candidates


class ReservedTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "protocol.pdf"
        with pymupdf.open() as doc:
            doc.new_page().insert_text((30, 40), "Inclusion Criteria")
            doc.new_page().insert_text((30, 40), "Age 18")
            doc.save(self.path)
        h = dict(source="native", study="B", filename=self.path.name, issues=[],
                 sha256=sha256(self.path.read_bytes()).hexdigest(), page=2, offset=0)
        row = dict(requested="B", row=1, status="native", hits=[h], text="Age 18",
                   field="inclusion", corpus="leaf")
        self.raw = json.dumps(row).encode()
        self.review = dict(study="A", requested="A", sha256="other",
                           digest=sha256(self.raw).hexdigest())
        self.pilot = dict(reserved=["B"], evidence=[self.review])

    def test_cross_page(self):
        result = benchmark(self.pilot, self.raw, lambda r: self.path)
        self.assertEqual(result["summary"]["by_field"]["inclusion"],
                         dict(total=1, covered=1, same_page=0))
        self.assertEqual(result["summary"]["mean_study_coverage"], 1)
        self.assertEqual(result["results"][0]["choice"], "unreviewed")

    def test_overlap(self):
        for change in [dict(study="B"), dict(requested="B"),
                       dict(sha256=sha256(self.path.read_bytes()).hexdigest())]:
            with self.assertRaises(ValueError):
                candidates(dict(self.pilot, evidence=[dict(self.review, **change)]), self.raw)

    def test_inventory(self):
        with self.assertRaises(ValueError):
            candidates(self.pilot, self.raw+b" ")
        with self.assertRaises(ValueError):
            candidates(dict(self.pilot, reserved=["B", "C"]), self.raw)
        self.path.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            benchmark(self.pilot, self.raw, lambda r: self.path)
