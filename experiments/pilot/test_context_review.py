import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import pymupdf
from context_review import enrich, evaluate, features, join


class ContextPilot(TestCase):
    def test_inventory(self):
        h = dict(study="A", sha256="hash", page=1, offset=0)
        t = dict(requested="A", row=1, field="inclusion", text="Example", corpus="leaf",
                 status="native", hits=[dict(**h, filename="a.pdf", source="native", issues=[])])
        other = dict(t, requested="B", hits=[dict(t["hits"][0], study="B")])
        raw = (json.dumps(t)+"\n"+json.dumps(other)).encode()
        d = dict(**h, requested="A", row=1, choice="accept")
        e = dict(decisions=[d], digest=sha256(raw).hexdigest(), review_only=True)
        rows, reserved = join(raw, [e])
        self.assertEqual(reserved, ["B"])
        self.assertTrue(rows[0]["review_only"])
        for invalid in ([e,e], [dict(e,digest="bad")], [dict(e,decisions=[dict(d,page=2)])]):
            with self.assertRaises(ValueError):
                join(raw, invalid)

    def test_page(self):
        with TemporaryDirectory() as folder:
            p = Path(folder)/"doc.pdf"
            with pymupdf.open() as doc:
                doc.new_page().insert_text((40,40),"Adults who exercise regularly")
                doc.save(p)
            r = dict(study="A", row=1, sha256=sha256(p.read_bytes()).hexdigest(),
                     page=1, offset=11, text="exercise")
            item = enrich(r,p)
            self.assertEqual(item["before"], "Adults who ")
            self.assertTrue(features(item,True)["continuation"])
            with self.assertRaises(ValueError):
                enrich(dict(r,offset=0),p)

    def test_scoring(self):
        rows = [dict(study=str(i), choice=c, text="Example", before="", after="")
                for i in range(10) for c in ("accept","reject","unsure")]
        report = evaluate(rows)
        for name in ("text","context"):
            self.assertEqual(report[name]["missed"]+report[name]["rejections_found"],10)
