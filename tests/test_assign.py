import unittest

from shiftsched import sample
from shiftsched.fairness import measure
from shiftsched.model import load_inputs, overlap
from shiftsched.report import rows_to_csv, text_report

from helpers import P, S, build, owners, run


def demo_inputs():
    f = sample.generate()
    return load_inputs(f["shifts.csv"], f["people.csv"], f["availability.csv"])


class AssignTests(unittest.TestCase):
    def test_scarce_seat_is_filled_first(self):
        shifts = [S("A", "2026-07-01", "09:00", "13:00", "x"), S("B", "2026-07-02", "09:00", "13:00", "x")]
        inp = build(shifts, [P("P1"), P("P2")], [("P1", "A"), ("P2", "A"), ("P1", "B")])
        res = run(inp, 0)
        # Seat B has one candidate (P1), so it goes first. Seat A then gets P2.
        self.assertEqual(owners(res), {("A", "x", 1): "P2", ("B", "x", 1): "P1"})
        self.assertEqual(res.gaps, [])

    def test_load_key_uses_cap(self):
        shifts = [S(f"S{i}", f"2026-07-0{i}", "09:00", "13:00", "x") for i in (1, 2, 3)]
        avail = [(p, s[0]) for p in ("P1", "P2") for s in shifts]
        res = run(build(shifts, [P("P1", cap=8), P("P2", cap=16)], avail), 0)
        self.assertEqual([r.person_id for r in res.rows], ["P1", "P2", "P2"])

    def test_preferred_role_breaks_a_tie(self):
        inp = build([S("S1", "2026-07-01", "09:00", "13:00", "sorter")],
                    [P("P1", roles="sorter|driver", pref="driver"),
                     P("P2", roles="sorter|driver", pref="sorter")],
                    [("P1", "S1"), ("P2", "S1")])
        self.assertEqual(run(inp, 0).rows[0].person_id, "P2")

    def test_idle_longest_breaks_a_tie(self):
        shifts = [S("D1", "2026-07-01", "09:00", "13:00", "x"), S("D2", "2026-07-02", "09:00", "13:00", "x"),
                  S("D3", "2026-07-03", "09:00", "13:00", "x")]
        avail = [("P2", "D1"), ("P1", "D2"), ("P1", "D3"), ("P2", "D3")]
        res = run(build(shifts, [P("P1", cap=16), P("P2", cap=16)], avail), 0)
        # P2 worked on day 1 and P1 on day 2, so P2 has been idle longest on day 3.
        self.assertEqual(owners(res)[("D3", "x", 1)], "P2")

    def test_person_id_breaks_the_last_tie(self):
        inp = build([S("S1", "2026-07-01", "09:00", "13:00", "x")],
                    [P("P1", name="Zed"), P("P2", name="Amy")], [("P1", "S1"), ("P2", "S1")])
        self.assertEqual(run(inp, 0).rows[0].person_id, "P1")

    def test_two_runs_give_equal_bytes(self):
        def render():
            inp = demo_inputs()
            res = run(inp)
            fair = measure(inp.people, res.minutes, [p for p in res.plan.ids if inp.avail[p]])
            return (rows_to_csv(res.rows) + text_report("T", res, fair, inp.issues, inp.people)).encode()
        self.assertEqual(render(), render())

    def test_never_exceeds_cap(self):
        inp = demo_inputs()
        res = run(inp)
        for pid, minutes in res.minutes.items():
            self.assertLessEqual(minutes, inp.people[pid].cap_minutes, pid)

    def test_never_double_books(self):
        res = run(demo_inputs())
        for pid in res.plan.ids:
            held = [s for s, _ in res.plan.slots[pid]]
            ids = [s.shift_id for s in held]
            self.assertEqual(len(ids), len(set(ids)), pid)
            for i, a in enumerate(held):
                for b in held[i + 1:]:
                    self.assertFalse(overlap(a, b), (pid, a, b))

    def test_seats_equal_filled_plus_gaps(self):
        inp = demo_inputs()
        res = run(inp)
        self.assertEqual(res.seats, sum(s.seats for s in inp.shifts))
        self.assertEqual(res.seats, res.filled + len(res.gaps))
        filled_minutes = sum(s.minutes for s in inp.shifts for r in res.rows
                             if r.shift_id == s.shift_id and r.role == s.role and r.person_id)
        self.assertEqual(sum(res.minutes.values()), filled_minutes)
        self.assertNotIn("GAP005", {g.code for g in res.gaps})


if __name__ == "__main__":
    unittest.main()
