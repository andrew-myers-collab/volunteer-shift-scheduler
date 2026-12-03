import unittest

from shiftsched.model import InputError, load_inputs, load_people, load_shifts

from helpers import P, S, build

HEAD = "shift_id,date,start,end,role,seats\n"
PEOPLE = "person_id,name,roles,max_hours,preferred_role\nP1,A,x,8,\n"
AVAIL = "person_id,shift_id\n"


def codes(shifts_text, people=PEOPLE, avail=AVAIL):
    try:
        return {i.code for i in load_inputs(shifts_text, people, avail).issues}
    except InputError as e:
        return {i.code for i in e.issues}


class InputTests(unittest.TestCase):
    def test_sch001_bad_time_and_midnight(self):
        self.assertIn("SCH001", codes(HEAD + "S1,2026-07-01,9:00,13:00,x,1\n"))
        self.assertIn("SCH001", codes(HEAD + "S1,2026-07-01,22:00,02:00,x,1\n"))
        self.assertIn("SCH001", codes(HEAD + "S1,2026-07-01,09:00,24:00,x,1\n"))

    def test_sch002_unknown_role_is_a_warning(self):
        inp = build([S("S1", "2026-07-01", "09:00", "13:00", "zzz")], [P("P1")], [])
        found = [i for i in inp.issues if i.code == "SCH002"]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, "warning")

    def test_sch003_duplicate_row(self):
        row = "S1,2026-07-01,09:00,13:00,x,1\n"
        self.assertIn("SCH003", codes(HEAD + row + row))

    def test_sch004_seats(self):
        for bad in ("0", "-1", "abc", "2.5", ""):
            self.assertIn("SCH004", codes(HEAD + f"S1,2026-07-01,09:00,13:00,x,{bad}\n"), bad)

    def test_sch005_availability_row_is_skipped(self):
        inp = build([S("S1", "2026-07-01", "09:00", "13:00", "x")], [P("P1")],
                    [("P1", "S1"), ("P1", "NOPE"), ("PX", "S1")])
        self.assertEqual(inp.avail["P1"], {"S1"})
        self.assertEqual([i.code for i in inp.issues].count("SCH005"), 2)

    def test_csv_quoting_and_roles_split(self):
        people = ('person_id,name,roles,max_hours,preferred_role\n'
                  'P1,"Doe, Jane",sorter| driver ,7.5,driver\n')
        issues = []
        p = load_people(people, issues)["P1"]
        self.assertEqual(p.name, "Doe, Jane")
        self.assertEqual(p.roles, frozenset({"sorter", "driver"}))
        self.assertEqual(float(p.max_hours), 7.5)
        shifts = load_shifts(HEAD + 'S1,2026-07-01,09:00,13:00,"x",2\n', issues)
        self.assertEqual((shifts[0].role, shifts[0].seats, shifts[0].minutes), ("x", 2, 240))
        self.assertEqual(issues, [])


if __name__ == "__main__":
    unittest.main()
