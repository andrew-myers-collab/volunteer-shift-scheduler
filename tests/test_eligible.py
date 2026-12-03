import unittest

from helpers import P, Plan, S, Seat, build

D = "2026-07-01"


def setup(avail, people=None, shifts=None):
    shifts = shifts or [S("S1", D, "09:00", "13:00", "x")]
    inp = build(shifts, people or [P("P1")], avail)
    return Plan(inp), inp.shifts


class EligibleTests(unittest.TestCase):
    def test_needs_availability(self):
        plan, (sh,) = setup([])
        self.assertFalse(plan.eligible("P1", sh))
        plan, (sh,) = setup([("P1", "S1")])
        self.assertTrue(plan.eligible("P1", sh))

    def test_needs_role(self):
        plan, (sh,) = setup([("P1", "S1")], people=[P("P1", roles="y")])
        self.assertFalse(plan.eligible("P1", sh))

    def test_not_twice_in_same_shift(self):
        shifts = [S("S1", D, "09:00", "13:00", "x"), S("S1", D, "09:00", "13:00", "y")]
        plan, (a, b) = setup([("P1", "S1")], people=[P("P1", roles="x|y")], shifts=shifts)
        plan.give(Seat(a, 1), "P1")
        self.assertFalse(plan.eligible("P1", b))

    def test_overlap_blocks(self):
        shifts = [S("S1", D, "09:00", "13:00", "x"), S("S2", D, "12:00", "16:00", "x")]
        plan, (a, b) = setup([("P1", "S1"), ("P1", "S2")], shifts=shifts)
        plan.give(Seat(a, 1), "P1")
        self.assertFalse(plan.eligible("P1", b))

    def test_end_equals_start_is_not_overlap(self):
        shifts = [S("S1", D, "09:00", "13:00", "x"), S("S2", D, "13:00", "16:00", "x")]
        plan, (a, b) = setup([("P1", "S1"), ("P1", "S2")], shifts=shifts)
        plan.give(Seat(a, 1), "P1")
        self.assertTrue(plan.eligible("P1", b))

    def test_hour_cap(self):
        shifts = [S("S1", D, "09:00", "13:00", "x"), S("S2", "2026-07-02", "09:00", "13:00", "x")]
        plan, (a, b) = setup([("P1", "S1"), ("P1", "S2")], people=[P("P1", cap=8)], shifts=shifts)
        plan.give(Seat(a, 1), "P1")
        self.assertTrue(plan.eligible("P1", b))  # 4 + 4 = 8 is allowed
        plan, (a, b) = setup([("P1", "S1"), ("P1", "S2")], people=[P("P1", cap=7.5)], shifts=shifts)
        plan.give(Seat(a, 1), "P1")
        self.assertFalse(plan.eligible("P1", b))


if __name__ == "__main__":
    unittest.main()
