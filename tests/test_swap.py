import unittest

from shiftsched.assign import swap_improve

from helpers import P, Plan, S, Seat, build

DATES = ["2026-07-01", "2026-07-02", "2026-07-03", "2026-07-04"]


class SwapTests(unittest.TestCase):
    def make(self, people, avail, owners):
        shifts = [S(n, DATES[i], "09:00", "13:00", "x") for i, n in enumerate("ABCD")]
        inp = build(shifts, people, avail)
        plan = Plan(inp)
        by_id = {s.shift_id: s for s in inp.shifts}
        for sid, pid in owners.items():
            plan.give(Seat(by_id[sid], 1), pid)
        return plan

    def test_swap_lowers_the_spread(self):
        avail = [(p, s) for p in ("P1", "P2") for s in "AB"]
        plan = self.make([P("P1"), P("P2")], avail, {"A": "P1", "B": "P1"})
        self.assertEqual(swap_improve(plan, 200), 1)
        self.assertEqual(plan.load("P1"), plan.load("P2"))

    def test_stops_when_there_is_no_gain(self):
        avail = [(p, s) for p in ("P1", "P2") for s in "AB"]
        plan = self.make([P("P1"), P("P2")], avail, {"A": "P1", "B": "P2"})
        self.assertEqual(swap_improve(plan, 200), 0)

    def test_stuck_pair_moves_on_to_the_next_person(self):
        # P1 is highest but P3 cannot take A or B. P2 is next and P3 can take C.
        avail = [("P1", "A"), ("P1", "B"), ("P2", "C"), ("P2", "D"), ("P3", "C")]
        plan = self.make([P("P1"), P("P2"), P("P3")], avail,
                         {"A": "P1", "B": "P1", "C": "P2", "D": "P2"})
        self.assertEqual(swap_improve(plan, 200), 1)
        self.assertEqual(plan.owner[("C", "x", 1)], "P3")
        self.assertEqual(plan.owner[("A", "x", 1)], "P1")
        self.assertEqual(plan.owner[("B", "x", 1)], "P1")

    def test_max_swaps_zero_changes_nothing(self):
        avail = [(p, s) for p in ("P1", "P2") for s in "AB"]
        plan = self.make([P("P1"), P("P2")], avail, {"A": "P1", "B": "P1"})
        self.assertEqual(swap_improve(plan, 0), 0)
        self.assertEqual(plan.minutes, {"P1": 480, "P2": 0})


if __name__ == "__main__":
    unittest.main()
