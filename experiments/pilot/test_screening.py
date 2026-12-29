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

    def test_boundaries(self):
        from review_external import boundary_risk
        for before, value, after, reason in [
            ("Diagnosis: a. ", "Positive test", " b. Fever", "nested condition"),
            ("", "Prior use", " or concurrent use", "continued clause"),
            ("Control cohort - ", "Adults only", "", "subgroup"),
            ("", "Tests as follows", " · glucose", "list heading"),
            ("Any of the following: • ", "Recent injury", "", "parent list"),
            ("1. ", "Adults only", " 2. Consent", None),
        ]:
            hit = dict(offset=len(before), context=before + value + after)
            self.assertEqual(boundary_risk(dict(text=value, hit=hit)), reason)

    def test_fresh_studies(self):
        from review_external import fresh
        pool = [dict(text="Adults only", hit=dict(study=i, offset=0, context="Adults only"))
                for i in [*range(60), 0, 22, 59, 60, 60, 61]]
        self.assertEqual([t["hit"]["study"] for t in fresh(pool)], [60, 61])
