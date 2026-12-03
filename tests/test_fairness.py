import unittest

from shiftsched.fairness import jain, measure
from shiftsched.report import text_report

from helpers import P, S, build, run


class FairnessTests(unittest.TestCase):
    def test_equal_loads_give_one(self):
        self.assertAlmostEqual(jain([0.5, 0.5, 0.5]), 1.0)

    def test_one_person_doing_everything_gives_one_over_n(self):
        self.assertAlmostEqual(jain([1, 0, 0, 0]), 0.25)

    def test_all_zero_gives_one(self):
        self.assertEqual(jain([0, 0, 0]), 1.0)
        self.assertEqual(jain([]), 1.0)

    def test_fair001_for_available_person_with_no_shift(self):
        # P1 has a cap of 0 hours, so the assignment cannot use P1.
        inp = build([S("S1", "2026-07-01", "09:00", "13:00", "x")],
                    [P("P1", cap=0), P("P2")], [("P1", "S1"), ("P2", "S1")])
        res = run(inp)
        pop = [p for p in res.plan.ids if inp.avail[p]]
        fair = measure(inp.people, res.minutes, pop)
        self.assertEqual(fair.zero_ids, ["P1"])
        self.assertIn("FAIR001 Name P1 (P1)", text_report("T", res, fair, inp.issues, inp.people))


if __name__ == "__main__":
    unittest.main()
