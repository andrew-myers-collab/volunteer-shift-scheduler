"""Check a schedule made by hand against the same rules."""
from dataclasses import dataclass

from .model import Issue, overlap, read_csv


@dataclass
class CheckResult:
    problems: list
    filled: int
    unfilled: int


def check_schedule(text, inputs):
    by_key = {(s.shift_id, s.role): s for s in inputs.shifts}
    problems, entries, used = [], [], set()

    def bad(code, line, msg):
        problems.append(Issue(code, "error", f"schedule line {line}: {msg}"))

    for line, r in read_csv(text, ["shift_id", "role", "seat", "person_id"], "schedule"):
        pid = r["person_id"]
        if not pid:
            continue  # a gap row
        shift = by_key.get((r["shift_id"], r["role"]))
        if shift is None:
            bad("SCH015", line, f"unknown shift or role {r['shift_id']}/{r['role']}")
        elif not r["seat"].isdigit() or not 1 <= int(r["seat"]) <= shift.seats:
            bad("SCH015", line, f"seat '{r['seat']}' does not exist in {shift.shift_id}/{shift.role}")
        elif (shift.shift_id, shift.role, int(r["seat"])) in used:
            bad("SCH015", line, f"seat {r['seat']} of {shift.shift_id}/{shift.role} is used twice")
        elif pid not in inputs.people:
            bad("SCH015", line, f"unknown person {pid}")
        else:
            used.add((shift.shift_id, shift.role, int(r["seat"])))
            entries.append((shift, int(r["seat"]), pid, line))

    held = {p: [] for p in inputs.people}
    minutes = {p: 0 for p in inputs.people}
    for shift, seat, pid, line in sorted(entries, key=lambda e: (e[0].sort_key, e[1])):
        person = inputs.people[pid]
        who = f"{person.name} ({pid})"
        where = f"{shift.shift_id} {shift.label}, {shift.role}"
        if shift.shift_id not in inputs.avail[pid]:
            bad("SCH010", line, f"{who} is not available for {where}")
        if shift.role not in person.roles:
            bad("SCH011", line, f"{who} cannot do the role {shift.role}")
        if any(s.shift_id == shift.shift_id for s in held[pid]):
            bad("SCH014", line, f"{who} is in shift {shift.shift_id} more than once")
        elif any(overlap(s, shift) for s in held[pid]):
            bad("SCH012", line, f"{who} has another shift that overlaps {where}")
        held[pid].append(shift)
        minutes[pid] += shift.minutes
        if minutes[pid] > person.cap_minutes:
            bad("SCH013", line, f"{who} is over the cap of {float(person.max_hours):.1f} hours")
    total = sum(s.seats for s in inputs.shifts)
    return CheckResult(problems, len(used), total - len(used))
