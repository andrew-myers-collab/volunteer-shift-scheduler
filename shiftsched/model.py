"""Data model and CSV readers. The readers take text, not paths."""
import csv
import io
import re
from dataclasses import dataclass
from datetime import date as _date
from fractions import Fraction

WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


@dataclass(frozen=True)
class Issue:
    code: str
    severity: str  # "error" or "warning"
    message: str

    def __str__(self):
        return f"{self.code} {self.severity}: {self.message}"


class InputError(Exception):
    """Raised when an input file cannot be used."""

    def __init__(self, issues):
        super().__init__("; ".join(str(i) for i in issues))
        self.issues = list(issues)


@dataclass(frozen=True)
class Shift:
    """One row of shifts.csv: one role in one shift."""
    shift_id: str
    date: str
    start: int  # minutes after midnight
    end: int
    role: str
    seats: int
    day: int  # date ordinal, for date arithmetic

    @property
    def minutes(self):
        return self.end - self.start

    @property
    def sort_key(self):
        return (self.date, self.start, self.shift_id, self.role)

    @property
    def label(self):
        d = _date.fromordinal(self.day)
        return (f"{WEEKDAYS[d.weekday()]} {MONTHS[d.month - 1]} {d.day:02d}, "
                f"{fmt_time(self.start)}-{fmt_time(self.end)}")


@dataclass(frozen=True)
class Person:
    person_id: str
    name: str
    roles: frozenset
    max_hours: Fraction
    preferred_role: str

    @property
    def cap_minutes(self):
        return self.max_hours * 60


@dataclass(frozen=True)
class Row:
    """One schedule row. A gap row has an empty person_id and name."""
    shift_id: str
    date: str
    start: str
    end: str
    role: str
    seat: int
    person_id: str
    name: str


@dataclass
class Inputs:
    shifts: list
    people: dict  # person_id -> Person
    avail: dict   # person_id -> set of shift_id
    issues: list


def fmt_time(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def parse_time(text):
    m = re.fullmatch(r"(\d{2}):(\d{2})", text)
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        return None
    return int(m.group(1)) * 60 + int(m.group(2))


def parse_date(text):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return None
    try:
        return _date.fromisoformat(text)
    except ValueError:
        return None


def overlap(a, b):
    """True when two shifts share time on the same date. Touching ends do not count."""
    return a.day == b.day and a.start < b.end and b.start < a.end


def read_csv(text, required, name):
    """Return [(line_number, {column: stripped value})]. Blank rows are skipped."""
    reader = csv.DictReader(io.StringIO(text, newline=""))
    names = [h.strip() for h in (reader.fieldnames or [])]
    missing = [c for c in required if c not in names]
    if missing:
        raise InputError([Issue("INPUT", "error",
                                f"{name}: missing column {', '.join(missing)}")])
    reader.fieldnames = names
    out = []
    for row in reader:
        clean = {k: (v or "").strip() for k, v in row.items() if k is not None}
        if any(clean.values()):
            out.append((reader.line_num, clean))
    return out


def load_shifts(text, issues):
    cols = ["shift_id", "date", "start", "end", "role", "seats"]
    shifts, seen = [], set()
    for line, r in read_csv(text, cols, "shifts.csv"):
        where = f"shifts.csv line {line}"
        ok = True
        if not r["shift_id"] or not r["role"]:
            issues.append(Issue("INPUT", "error", f"{where}: shift_id and role are required"))
            continue
        d = parse_date(r["date"])
        if d is None:
            issues.append(Issue("SCH001", "error", f"{where}: bad date '{r['date']}'"))
            ok = False
        start, end = parse_time(r["start"]), parse_time(r["end"])
        if start is None or end is None:
            issues.append(Issue("SCH001", "error",
                                f"{where}: bad time '{r['start']}'-'{r['end']}' (use HH:MM)"))
            ok = False
        elif end <= start:
            issues.append(Issue("SCH001", "error",
                                f"{where}: shift crosses midnight or ends before it starts"))
            ok = False
        if not re.fullmatch(r"\d+", r["seats"]) or int(r["seats"]) < 1:
            issues.append(Issue("SCH004", "error",
                                f"{where}: seats '{r['seats']}' is not a positive integer"))
            ok = False
        key = (r["shift_id"], r["role"])
        if key in seen:
            issues.append(Issue("SCH003", "error",
                                f"{where}: duplicate row for shift {key[0]}, role {key[1]}"))
            ok = False
        seen.add(key)
        if ok:
            shifts.append(Shift(r["shift_id"], r["date"], start, end, r["role"],
                                int(r["seats"]), d.toordinal()))
    return shifts


def load_people(text, issues):
    cols = ["person_id", "name", "roles", "max_hours", "preferred_role"]
    people = {}
    for line, r in read_csv(text, cols, "people.csv"):
        where = f"people.csv line {line}"
        pid = r["person_id"]
        if not pid:
            issues.append(Issue("INPUT", "error", f"{where}: person_id is required"))
        elif pid in people:
            issues.append(Issue("INPUT", "error", f"{where}: duplicate person_id {pid}"))
        elif not re.fullmatch(r"\d+(\.\d+)?", r["max_hours"]):
            issues.append(Issue("INPUT", "error",
                                f"{where}: max_hours '{r['max_hours']}' is not a number"))
        else:
            roles = frozenset(x.strip() for x in r["roles"].split("|") if x.strip())
            people[pid] = Person(pid, r["name"] or pid, roles,
                                 Fraction(r["max_hours"]), r["preferred_role"])
    return people


def load_availability(text, people, shifts, issues):
    shift_ids = {s.shift_id for s in shifts}
    avail = {pid: set() for pid in people}
    for line, r in read_csv(text, ["person_id", "shift_id"], "availability.csv"):
        pid, sid = r["person_id"], r["shift_id"]
        if pid not in people or sid not in shift_ids:
            issues.append(Issue("SCH005", "warning",
                                f"availability.csv line {line}: unknown person '{pid}' "
                                f"or shift '{sid}'; the row is skipped"))
        else:
            avail[pid].add(sid)
    return avail


def load_inputs(shifts_text, people_text, avail_text):
    """Read the three files. Raise InputError when any error remains."""
    issues = []
    shifts = load_shifts(shifts_text, issues)
    people = load_people(people_text, issues)
    avail = load_availability(avail_text, people, shifts, issues)
    held = set().union(*(p.roles for p in people.values())) if people else set()
    for role in sorted({s.role for s in shifts} - held):
        issues.append(Issue("SCH002", "warning", f"no person has the role '{role}'"))
    errors = [i for i in issues if i.severity == "error"]
    if errors:
        raise InputError(errors)
    shifts.sort(key=lambda s: s.sort_key)
    return Inputs(shifts, people, avail, issues)
