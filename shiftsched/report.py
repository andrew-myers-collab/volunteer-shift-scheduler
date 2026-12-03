"""Text, CSV and JSON output."""
import csv
import io
import json

from .gaps import sentence

HEADER = ["shift_id", "date", "start", "end", "role", "seat", "person_id", "name"]


def rows_to_csv(rows):
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(HEADER)
    for r in rows:
        w.writerow([r.shift_id, r.date, r.start, r.end, r.role, r.seat, r.person_id, r.name])
    return out.getvalue()


def fairness_lines(fair):
    return (f"Hours per person: min {fair.min_hours:.1f}, max {fair.max_hours:.1f}. "
            f"Fairness score {fair.score:.2f} (1.00 = equal).")


def text_report(label, result, fair, issues, people):
    seats, filled, gaps = result.seats, result.filled, len(result.gaps)
    lines = [f"{label}: {seats} seats, {filled} filled, {gaps} gaps.", fairness_lines(fair),
             f"Swap improvement moved {result.swaps} assignments."]
    for p in fair.zero_ids:
        lines.append(f"FAIR001 {people[p].name} ({p}) had availability but got no shift.")
    notes = [str(i) for i in issues]
    if notes:
        lines.append("Input notes:")
        lines += [f"  {n}" for n in notes]
    lines.append("Gaps:" if result.gaps else "No gaps.")
    lines += [f"  {sentence(g)} [{g.code}]" for g in result.gaps]
    return "\n".join(lines) + "\n"


def json_report(label, result, fair, issues):
    data = {
        "label": label,
        "seats": result.seats,
        "filled": result.filled,
        "gaps": [{"shift_id": g.shift.shift_id, "date": g.shift.date, "role": g.shift.role,
                  "seat": g.num, "code": g.code, "text": sentence(g)} for g in result.gaps],
        "fairness": {"score": round(fair.score, 4), "min_hours": fair.min_hours,
                     "max_hours": fair.max_hours, "zero_shift_people": fair.zero_ids},
        "swaps": result.swaps,
        "issues": [str(i) for i in issues],
        "schedule": [r.__dict__ for r in result.rows],
    }
    return json.dumps(data, indent=2) + "\n"
