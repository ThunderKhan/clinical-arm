from unittest import TestCase
from section_pilot import passages, score, run


class SectionTests(TestCase):
    def test_cross_page_and_stop(self):
        pages = ["3.1 Inclusion Criteria\nAll of the following:\na. One",
                 "b. Two\n3.2 Exclusion Criteria:\n• Three\n4. Study Procedures\nFour"]
        inc, exc = passages(pages)
        self.assertEqual([p["page"] for p in inc["parts"]], [1, 2])
        self.assertEqual(inc["parts"][1]["lines"], ["b. Two"])
        self.assertEqual(exc["parts"][0]["lines"][-1], "• Three")
        for s in (inc, exc):
            for p in s["parts"]:
                full = " ".join(pages[p["page"]-1].split())
                self.assertEqual(full[p["start"]:p["end"]], " ".join(p["lines"]))

    def test_repeated_match_and_wrong_field(self):
        pages = ["Age 18\nInclusion criteria: Age   18"]
        r = dict(page=1, offset=0, text="Age 18", field="inclusion", choice="accept",
                 requested="A", row=1)
        second = dict(r, offset=len("Age 18 Inclusion criteria: "))
        result = score(pages, [r, second, dict(second, field="exclusion")])
        self.assertEqual([x["sections"] for x in result["results"]], [[], [0], []])
        with self.assertRaises(ValueError):
            score(pages, [dict(r, offset=1)])

    def test_limits(self):
        span, = passages(["Inclusion Criteria", "A", "B", "C"])
        self.assertTrue(span["truncated"])
        self.assertEqual(len(span["parts"]), 3)
        self.assertEqual(list(passages(["See inclusion criteria on page 4"])), [])

    def test_reserved_alias(self):
        with self.assertRaises(ValueError):
            run([dict(requested="A", study="B")], {"A"}, None)

    def test_heading_variants(self):
        for title in ["D.1.a. Inclusion criteria:", "▪ Inclusion:",
                      "Participant Inclusion Criteria", "The inclusion criteria are:",
                      "Summary of Inclusion criteria:", "Criteria for Inclusion of Subjects:"]:
            section, = passages([title + "\nAge over 18"])
            self.assertEqual(section["field"], "inclusion")
        section, = passages(["Exclusionary criteria:\nPrior surgery"])
        self.assertEqual(section["field"], "exclusion")

    def test_wrapped_word_and_numbered_peer(self):
        section, = passages(["5.2 Exclusion Criteria\nBefore\nrandomisation\n"
                             "5.2.1 Details\nPrior surgery\n5.3 Treatment Plan\nOther"])
        self.assertEqual(section["parts"][0]["lines"][-1], "Prior surgery")
