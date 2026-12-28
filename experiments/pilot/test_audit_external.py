import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import audit_external as a


class AuditTests(TestCase):
    def test_scan(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "protocols/NCT12345678/Prot_000.pdf"
            path.parent.mkdir(parents=True)
            with a.pdf.open() as doc:
                doc.new_page()
                doc.new_page().insert_text((50, 50), "Age 18")
                doc.save(path)
            row = dict(study=path.parent.name, requested=path.parent.name, filename=path.name,
                       sha256=hashlib.sha256(path.read_bytes()).hexdigest(), pages=2, status="cached")
            for name in ("protocols", "download-report"):
                a.save(root / (name+".json"), [row])
            counts = a.audit(root)
            self.assertEqual((counts["likely_blank"], counts["ocr_candidates"]), (1,1))
            with patch.object(a.subprocess, "run") as run:
                run.return_value.stdout = b"Age 19"
                a.audit(root, True)
                a.audit(root, True)
                run.assert_called_once()
            page = json.loads((root / "page-audit" / (row["sha256"]+".json")).read_text())["pages"][1]
            self.assertIn("18", page["native"])
            self.assertEqual(page["ocr"], "Age 19")
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                a.audit(root)

    def test_flags(self):
        self.assertIn("fragmented", a.flags("a " * 80))
        self.assertIn("encoding", a.flags("\ufffd"*3))
