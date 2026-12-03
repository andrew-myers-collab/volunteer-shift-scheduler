import unittest

from shiftsched.gaps import sentence

from helpers import P, S, build, run

D = "2026-07-01"


def gaps_of(shifts, people, avail):
    return run(build(shifts, people, avail)).gaps


class GapTests(unittest.TestCase):
    def test_gap001_no_one_available(self):
        (g,) = gaps_of([S("S1", D, "09:00", "13:00", "x")], [P("P1")], [])
        self.assertEqual(g.code, "GAP001")
        self.assertIn("no one is available", sentence(g))

    def test_gap002_no_one_has_the_role(self):
        (g,) = gaps_of([S("S1", D, "09:00", "13:00", "x")], [P("P1", roles="y")], [("P1", "S1")])
        self.assertEqual(g.code, "GAP002")

    def test_gap003_cap_and_names(self):
        (g,) = gaps_of([S("S1", D, "09:00", "13:00", "x")], [P("P1", cap=2, name="Pat Low")], [("P1", "S1")])
        self.assertEqual(g.code, "GAP003")
        self.assertEqual(g.capped, ["Pat Low"])
        self.assertIn("Pat Low", sentence(g))
        self.assertIn("hour cap", sentence(g))

    def test_gap004_busy_and_names(self):
        shifts = [S("S1", D, "09:00", "13:00", "x"), S("S2", D, "11:00", "15:00", "x")]
        (g,) = gaps_of(shifts, [P("P1", name="Sam Busy")], [("P1", "S1"), ("P1", "S2")])
        self.assertEqual(g.code, "GAP004")
        self.assertEqual(g.shift.shift_id, "S2")
        self.assertIn("Sam Busy", sentence(g))
        self.assertTrue(sentence(g).startswith("Wed Jul 01, 11:00-15:00, x, seat 1: no one is free"))


if __name__ == "__main__":
    unittest.main()
