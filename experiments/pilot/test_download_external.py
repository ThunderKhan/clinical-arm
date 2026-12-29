import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import download_external as dl


class DownloadTests(unittest.TestCase):
    def test_resume_and_repair(self):
        with dl.pymupdf.open() as doc:
            doc.new_page()
            pdf = doc.tobytes()
        row = dict(study="NCT02728726", filename="Prot_SAP_000.pdf", size=len(pdf))
        with TemporaryDirectory() as d, patch.object(dl, "urlopen", side_effect=[io.BytesIO(pdf), io.BytesIO(pdf)]) as get:
            root = Path(d)
            self.assertEqual(dl.download(root, row)["status"], "downloaded")
            self.assertEqual(dl.download(root, row)["status"], "cached")
            (root / row["study"] / row["filename"]).write_bytes(b"bad")
            self.assertEqual(dl.download(root, row)["pages"], 1)
            self.assertEqual(get.call_count, 2)

    def test_invalid(self):
        with TemporaryDirectory() as d, patch.object(dl.time, "sleep"), patch.object(
            dl, "urlopen", side_effect=lambda *a, **kw: io.BytesIO(b"html")
        ):
            for name in ("../bad.pdf", "bad.pdf"):
                with self.assertRaises(ValueError):
                    dl.download(Path(d), dict(study="NCT02728726", filename=name, size=4))
            self.assertFalse(list(Path(d).rglob("*.pdf")))
