import unittest
from external import leaf_rows, key


class External(unittest.TestCase):
    def test_preserve(self):
        self.assertEqual(leaf_rows("Inclusion criteria:\n  1. Age ≥ 18\nExclusion Criteria:\n - No consent"),
                         [("inclusion","Age ≥ 18"),("exclusion","No consent")])
        self.assertNotEqual(key("≥ 18"),key("> 18"))

    def test_incomplete(self):
        self.assertEqual(leaf_rows("Inclusion Criteria:\n- A"), [])
        self.assertEqual(leaf_rows("Inclusion Criteria:\n- A\ncontinued\nExclusion Criteria:\n- B"), [])
