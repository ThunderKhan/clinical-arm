from unittest import TestCase
from review_external import risk


class Screening(TestCase):
    def test_context(self):
        for text, tail, reason in [
            ("Drug", "", "single word"),
            ("Note: read instructions", "", "note"),
            ("Stable health", ". If eligible", "following condition"),
            ("Recent use.", " Use is defined as daily", "following definition"),
            ("Age over 18", ". 2. Consent", None),
        ]:
            hit = dict(offset=3, context="1. " + text + tail)
            self.assertEqual(risk(dict(text=text, hit=hit)), reason)
