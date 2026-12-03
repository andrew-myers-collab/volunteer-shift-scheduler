import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from shiftsched.cli import main

ROOT = Path(__file__).resolve().parent.parent


def call(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def write(self, name, text):
        p = self.dir / name
        p.write_text(text, encoding="utf-8")
        return str(p)

    def files(self, shifts, people, avail):
        return (self.write("shifts.csv", shifts), self.write("people.csv", people),
                self.write("avail.csv", avail))

    def test_exit_codes(self):
        shifts = "shift_id,date,start,end,role,seats\nS1,2026-07-01,09:00,13:00,x,1\n"
        people = "person_id,name,roles,max_hours,preferred_role\nP1,Ann,x,8,\n"
        ok = self.files(shifts, people, "person_id,shift_id\nP1,S1\n")
        self.assertEqual(call("assign", *ok)[0], 0)
        gap = self.files(shifts, people, "person_id,shift_id\n")
        self.assertEqual(call("assign", *gap)[0], 1)
        bad = self.files(shifts.replace("09:00", "9am"), people, "person_id,shift_id\n")
        code, _, err = call("assign", *bad)
        self.assertEqual(code, 2)
        self.assertIn("SCH001", err)
        self.assertEqual(call("assign", "nope.csv", "nope.csv", "nope.csv")[0], 2)
        self.assertEqual(call("bogus")[0], 2)
        self.assertEqual(call("assign", *ok, "--max-swaps", "-1")[0], 2)

    def test_demo_and_sample_data(self):
        code, out, _ = call("demo")
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("Demo Community Pantry: 40 seats, "))
        for g in ("GAP001", "GAP002", "GAP003", "GAP004"):
            self.assertIn(g, out)
        self.assertNotIn("GAP005", out)
        self.assertIn("0 broken", out)
        # The one-command start must work as a real process too.
        proc = subprocess.run([sys.executable, "-m", "shiftsched", "demo"], cwd=ROOT,
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout.replace("\r\n", "\n"), out)
        # sample-data, then assign, check and fairness on the files.
        d = self.dir / "sample"
        self.assertEqual(call("sample-data", "--out", str(d))[0], 0)
        args = [str(d / n) for n in ("shifts.csv", "people.csv", "availability.csv")]
        sched = str(self.dir / "out.csv")
        self.assertEqual(call("assign", *args, "--out", sched, "--format", "json")[0], 1)
        code, out, _ = call("check", sched, *args)
        self.assertEqual(code, 1)  # gaps remain, but no rule is broken
        self.assertIn("0 rule problems", out)
        self.assertEqual(call("fairness", sched, args[1])[0], 0)

    def test_check_finds_sch010_to_sch015(self):
        shifts = ("shift_id,date,start,end,role,seats\n"
                  "S1,2026-07-01,09:00,13:00,x,3\n"
                  "S2,2026-07-01,11:00,15:00,x,1\n"
                  "S3,2026-07-02,09:00,13:00,y,1\n"
                  "S4,2026-07-03,09:00,13:00,x,2\n"
                  "S5,2026-07-03,13:00,17:00,x,1\n")
        people = ("person_id,name,roles,max_hours,preferred_role\n"
                  "P1,Ann,x,4,\nP2,Bob,x|y,20,\nP3,Cy,x,20,\nP4,Di,x,20,\n")
        avail = ("person_id,shift_id\nP1,S4\nP1,S5\nP2,S1\nP2,S2\nP3,S4\nP4,S3\n"
                 "P2,S3\nP3,S1\n")
        schedule = ("shift_id,date,start,end,role,seat,person_id,name\n"
                    "S1,2026-07-01,09:00,13:00,x,1,P2,Bob\n"
                    "S1,2026-07-01,09:00,13:00,x,2,P4,Di\n"       # SCH010
                    "S1,2026-07-01,09:00,13:00,x,3,P2,Bob\n"      # SCH014
                    "S2,2026-07-01,11:00,15:00,x,1,P2,Bob\n"      # SCH012
                    "S3,2026-07-02,09:00,13:00,y,1,P4,Di\n"       # SCH011
                    "S4,2026-07-03,09:00,13:00,x,1,P1,Ann\n"
                    "S5,2026-07-03,13:00,17:00,x,1,P1,Ann\n"      # SCH013
                    "S4,2026-07-03,09:00,13:00,x,2,P99,Ghost\n")  # SCH015
        paths = self.files(shifts, people, avail)
        sched = self.write("sched.csv", schedule)
        code, out, _ = call("check", sched, *paths)
        self.assertEqual(code, 1)
        for c in ("SCH010", "SCH011", "SCH012", "SCH013", "SCH014", "SCH015"):
            self.assertEqual(out.count(c), 1, c + "\n" + out)


if __name__ == "__main__":
    unittest.main()
