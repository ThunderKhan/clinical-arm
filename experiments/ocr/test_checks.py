import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import unittest
from audit import flags
from report import risk
class Checks(unittest.TestCase):
    def test_flags(self):
        self.assertIn('sparse',flags(' '))
        self.assertIn('encoding',flags('abc\x03'*22))
        self.assertIn('fragmented',flags('a b c '*30))
        self.assertFalse(flags('Regular text with words '*30))
    def test_risk(self):
        for t in ('Age > 18','Age ≥ 19','Age not ≥ 18'):
            self.assertNotEqual(risk('Age ≥ 18'),risk(t))
