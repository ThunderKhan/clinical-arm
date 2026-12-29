from hashlib import sha256
import unittest
from unittest.mock import patch
import triage


class Checks(unittest.TestCase):
    def test_exact_binding(self):
        item = dict(study="test", field="inclusion", ordinal=1)
        hit = dict(page=2, source="ocr", snippet="> 3")
        edits = {("test", 2, 1): (sha256(b"> 3").hexdigest(), [("> 3", "≥ 3")])}
        with patch.object(triage, "EDITS", edits):
            self.assertEqual(triage.proposal(item, hit, 1), "≥ 3")
            self.assertEqual(hit["snippet"], "> 3")
            for change in (dict(page=1), dict(source="native"), dict(snippet="> 30")):
                self.assertIsNone(triage.proposal(item, hit | change, 1))
            self.assertIsNone(triage.proposal(item, hit, 2))
            self.assertIsNone(triage.proposal(item | dict(field="exclusion"), hit, 1))
