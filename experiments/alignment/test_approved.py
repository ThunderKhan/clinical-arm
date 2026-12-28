import json
import tempfile
import unittest
from pathlib import Path
from hashlib import sha256
from unittest.mock import patch

import fitz
import approved


class Approval(unittest.TestCase):
    def test_gate(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "ocr").mkdir()
            (root / "alignment").mkdir()
            pdf = root / "trial.pdf"
            with fitz.open() as doc:
                doc.new_page().insert_text((50, 50), "test passage")
                doc.save(pdf)
            (root / "ocr/train-lock.json").write_text(json.dumps(
                {"trial": sha256(pdf.read_bytes()).hexdigest()}))
            hits = [dict(source=s, page=1, snippet="test passage") for s in ("native", "ocr")]
            item = dict(study="trial", field="inclusion", ordinal=1, train_overlap=False,
                        text="criterion", hits=hits)
            q, a, b, out = [root / n for n in ("queue", "a", "b", "out")]
            q.write_text(json.dumps(dict(study="trial", field="inclusion", items=[item])))
            row = dict(queue=sha256(q.read_bytes()).hexdigest(), review_only=True,
                       id=["trial", "inclusion", 1, 1], label="positive")
            a.write_text(json.dumps(row))
            with patch.object(approved, "ROOT", root / "alignment"):
                def run():
                    return approved.export(q, a, b, root, out)
                b.write_text("")
                self.assertEqual(run()["awaiting_review"], 1)
                b.write_text(json.dumps(dict(row, label="negative")))
                self.assertEqual(run()["disagreement"], 1)
                self.assertFalse(out.exists())
                b.write_text(json.dumps(dict(row, queue="stale")))
                with self.assertRaises(ValueError):
                    run()
                b.write_text(json.dumps(row))
                self.assertEqual(run(), {"approved": 1, "blocked_ocr": 1})
                self.assertEqual(json.loads(out.read_text())["passage"], "test passage")
