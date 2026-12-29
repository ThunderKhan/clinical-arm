import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory

import match_external as m


class Matching(unittest.TestCase):
    def test_bounds(self):
        for text in ("Age ≥ 180", "Age ≥ 18.5", "Age > 18"):
            self.assertFalse(m.locate("Age ≥ 18", [({},text)]))
        self.assertFalse(m.locate("5 mg", [({},"1.5 mg")]))
        self.assertTrue(m.locate("Age  ≥\n18", [({},"Age ≥ 18.")]))

    def test_priority(self):
        hits = [dict(source="ocr", issues=[])]
        self.assertEqual(m.classify(hits),"ocr_only")
        hits.append(dict(source="native", issues=["sparse"]))
        self.assertEqual(m.classify(hits),"flagged_native")
        hits.append(dict(source="native", issues=[]))
        self.assertEqual(m.classify(hits),"native")

    def test_alias_and_cache(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            folder = root/"page-audit"
            folder.mkdir()
            (root/"leaf"/"leaf_clinical_trials").mkdir(parents=True)
            digest = "a"*64
            row = dict(study="NCT02728726",requested="NCT02822001",sha256=digest,
                       filename="Prot_SAP_000.pdf",pages=1)
            m.save(root/"download-report.json",[row])
            m.save(folder/"summary.json",dict(ocr_pending=0))
            m.save(folder/(digest+".json"),dict(sha256=digest,pages=[
                dict(page=1,native="",ocr="Age ≥ 18")]))
            with patch.object(m,"extract",side_effect=[(range(1000),[]),
                    (range(1006),[("NCT02822001","inclusion","Age ≥ 18")])]):
                self.assertEqual(m.run(root)["counts"],{"ocr_only":1})
            result = m.read(folder/"matches.jsonl")
            self.assertEqual(result["hits"][0]["study"],row["study"])
            self.assertTrue(result["review_only"])
