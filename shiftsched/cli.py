"""Command line: assign, check, fairness, sample-data, demo."""
import argparse
import sys
from pathlib import Path

from . import sample
from .assign import run
from .check import check_schedule
from .fairness import measure
from .model import InputError, Issue, load_inputs, load_people, parse_time, read_csv
from .report import fairness_lines, json_report, rows_to_csv, text_report


def read_file(path):
    try:
        return Path(path).read_text(encoding="utf-8-sig")
    except OSError as e:
        raise InputError([Issue("INPUT", "error", f"cannot read {path}: {e.strerror}")])


def inputs_from_files(a):
    return load_inputs(read_file(a.shifts), read_file(a.people), read_file(a.avail))


def build_fairness(inputs, result):
    population = [p for p in result.plan.ids if inputs.avail[p]]
    return measure(inputs.people, result.minutes, population)


def cmd_assign(a):
    inputs = inputs_from_files(a)
    result = run(inputs, a.max_swaps)
    fair = build_fairness(inputs, result)
    csv_text = rows_to_csv(result.rows)
    if a.out:
        Path(a.out).write_text(csv_text, encoding="utf-8", newline="")
    if a.format == "csv":
        sys.stdout.write(csv_text)
    elif a.format == "json":
        sys.stdout.write(json_report("Schedule", result, fair, inputs.issues))
    else:
        sys.stdout.write(text_report("Schedule", result, fair, inputs.issues, inputs.people))
    return 1 if result.gaps else 0


def cmd_check(a):
    inputs = inputs_from_files(a)
    res = check_schedule(read_file(a.schedule), inputs)
    for p in res.problems:
        print(p)
    print(f"Checked {res.filled} filled seats: {len(res.problems)} rule problems, "
          f"{res.unfilled} unfilled seats.")
    return 1 if res.problems or res.unfilled else 0


def cmd_fairness(a):
    issues = []
    people = load_people(read_file(a.people), issues)
    if issues:
        raise InputError(issues)
    minutes = {p: 0 for p in people}
    for line, r in read_csv(read_file(a.schedule), ["person_id", "start", "end"], "schedule"):
        if not r["person_id"]:
            continue
        start, end = parse_time(r["start"]), parse_time(r["end"])
        if r["person_id"] not in people or start is None or end is None or end <= start:
            raise InputError([Issue("SCH015", "error", f"schedule line {line}: bad person or time")])
        minutes[r["person_id"]] += end - start
    fair = measure(people, minutes, sorted(people))
    print(fairness_lines(fair))
    for p in sorted(people):
        print(f"  {people[p].name} ({p}): {minutes[p] / 60:.1f} of {float(people[p].max_hours):.1f} hours")
    if fair.zero_ids:
        print(f"{len(fair.zero_ids)} people have no shift. This command has no availability "
              "file, so it does not check FAIR001. The assign command does.")
    return 0


def cmd_sample(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, text in sample.generate().items():
        (out / name).write_text(text, encoding="utf-8", newline="")
    print(f"Wrote shifts.csv, people.csv and availability.csv to {out}")
    return 0


def cmd_demo(a):
    files = sample.generate()
    inputs = load_inputs(files["shifts.csv"], files["people.csv"], files["availability.csv"])
    result = run(inputs)
    fair = build_fairness(inputs, result)
    sys.stdout.write(text_report("Demo Community Pantry", result, fair,
                                 inputs.issues, inputs.people))
    check = check_schedule(rows_to_csv(result.rows), inputs)
    for p in check.problems:
        print(p)
    print(f"Self-check: {check.filled} filled seats checked against rules SCH010 to SCH015: "
          f"{len(check.problems)} broken.")
    return 1 if check.problems else 0


def make_parser():
    p = argparse.ArgumentParser(prog="shiftsched", description="Fair volunteer shift scheduler.")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("assign", help="build a schedule")
    for n in ("shifts", "people", "avail"):
        a.add_argument(n)
    a.add_argument("--out", help="write the schedule CSV to this file")
    a.add_argument("--format", choices=["text", "csv", "json"], default="text")
    a.add_argument("--max-swaps", type=int, default=200)
    a.set_defaults(func=cmd_assign)
    c = sub.add_parser("check", help="check a schedule made by hand")
    for n in ("schedule", "shifts", "people", "avail"):
        c.add_argument(n)
    c.set_defaults(func=cmd_check)
    f = sub.add_parser("fairness", help="hours per person and fairness score")
    f.add_argument("schedule")
    f.add_argument("people")
    f.set_defaults(func=cmd_fairness)
    s = sub.add_parser("sample-data", help="write the synthetic input files")
    s.add_argument("--out", required=True)
    s.set_defaults(func=cmd_sample)
    d = sub.add_parser("demo", help="run the built-in demo")
    d.set_defaults(func=cmd_demo)
    return p


def main(argv=None):
    try:
        args = make_parser().parse_args(argv)
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 2
    if args.cmd == "assign" and args.max_swaps < 0:
        print("--max-swaps must be 0 or more", file=sys.stderr)
        return 2
    try:
        return args.func(args)
    except InputError as e:
        for i in e.issues:
            print(i, file=sys.stderr)
        return 2
