import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import review_external as r


class ReviewBatch(TestCase):
    def test_filter(self):
        self.assertEqual(r.select([dict(status="ocr_only", hits=[dict(source="ocr")])]), [])

    def test_render(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            path = root/"protocols/NCT00000001/Prot.pdf"
            path.parent.mkdir(parents=True)
            with r.pymupdf.open() as doc:
                doc.new_page().insert_text((50,50),"Age 18")
                doc.new_page()
                doc.save(path)
            hit = dict(study=path.parent.name, filename=path.name, page=1, offset=0,
                       sha256=r.sha256(path.read_bytes()).hexdigest(), source="native",
                       issues=[], context="Age 18")
            row = dict(requested=hit["study"], row=1, text="Age 18", field="inclusion",
                       corpus="chia", status="native", hits=[hit])
            (root/"page-audit").mkdir()
            (root/"page-audit/matches.jsonl").write_text(json.dumps(row))
            r.build(root)
            self.assertEqual(len(list((root/"evidence-review").glob("*.jpg"))),2)
            with self.assertRaises(ValueError):
                r.build(root,2)
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                r.build(root)
