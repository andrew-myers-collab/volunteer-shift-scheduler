# volunteer-shift-scheduler

[![ci](https://github.com/andrew-myers-collab/volunteer-shift-scheduler/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/volunteer-shift-scheduler/actions/workflows/ci.yml)

## Problem
A volunteer coordinator fills shifts by hand, so the same few people get most shifts and some shifts stay empty with no explanation. This tool reads shifts, roles, and availability, assigns people by a fair rule, and prints a gaps report that says why each empty seat is empty. Python 3.12+, standard library only.

## Quick start
```
python -m shiftsched demo
python -m shiftsched sample-data --out sample
python -m shiftsched assign sample/shifts.csv sample/people.csv sample/availability.csv --out schedule.csv
python -m shiftsched check schedule.csv sample/shifts.csv sample/people.csv sample/availability.csv
python -m shiftsched fairness schedule.csv sample/people.csv
python -m unittest discover -s tests -v
```
`assign` options: `--out FILE.csv` (write the schedule CSV), `--format text|csv|json` (what to print, default `text`), `--max-swaps N` (default 200).
Exit codes: 0 = every seat filled and no rule broken; 1 = at least one gap or a broken rule; 2 = usage error or bad input.
The `demo` command exits 0 when its own check finds no broken rule, even though it shows planted gaps.

## Sample output
Output of `python -m shiftsched demo` (synthetic "Demo Community Pantry" month):
```
Demo Community Pantry: 40 seats, 35 filled, 5 gaps.
Hours per person: min 3.0, max 18.0. Fairness score 0.93 (1.00 = equal).
Swap improvement moved 2 assignments.
Input notes:
  SCH002 warning: no person has the role 'translator'
Gaps:
  Sat Jul 04, 11:00-15:00, driver, seat 1: no one is free who can do this role. 1 person can work as driver but is busy: Volunteer 02. [GAP004]
  Sat Jul 25, 09:00-13:00, driver, seat 1: no one is free who can do this role. 1 person can work as driver but would pass the hour cap: Volunteer 03. [GAP003]
  Thu Jul 30, 09:00-12:00, cashier, seat 1: no one is available for this shift. [GAP001]
  Thu Jul 30, 09:00-12:00, greeter, seat 1: no one is available for this shift. [GAP001]
  Fri Jul 31, 14:00-18:00, translator, seat 1: people are available, but no one can do the role translator. [GAP002]
Self-check: 35 filled seats checked against rules SCH010 to SCH015: 0 broken.
```
Schedule CSV rows (`--format csv`):
```
shift_id,date,start,end,role,seat,person_id,name
S13,2026-07-01,17:00,20:00,cashier,1,V23,Volunteer 23
S13,2026-07-01,17:00,20:00,driver,1,V02,Volunteer 02
```
A gap row has an empty `person_id` and `name`.

## Input files
`shifts.csv`: `shift_id,date,start,end,role,seats`. `date` is YYYY-MM-DD, times are `HH:MM` 24-hour, `seats` is an integer of 1 or more. One row per role per shift. A shift that crosses midnight is refused.
`people.csv`: `person_id,name,roles,max_hours,preferred_role`. `roles` are separated by `|`. `max_hours` is the cap for the whole period.
`availability.csv`: `person_id,shift_id`. One row per shift the person can work. A person with no rows has no availability.
```
S01,2026-07-04,09:00,13:00,sorter,3
```
Input codes: `SCH001` bad date or time, or a shift that crosses midnight; `SCH002` no person has the role (warning); `SCH003` duplicate shift row; `SCH004` seats is not a positive integer; `SCH005` unknown person or shift in availability (warning, the row is skipped). `SCH001`, `SCH003`, `SCH004` and other bad input stop the run with exit code 2. Problems that have no code (missing column, bad `max_hours`, duplicate `person_id`) are reported as `INPUT`.
The `check` command reads a schedule made by hand and reports `SCH010` person not available, `SCH011` role not allowed, `SCH012` overlap, `SCH013` over the hour cap, `SCH014` person twice in one shift, `SCH015` unknown id (also a seat that does not exist or is used twice).

## The fair method in plain words
1. Each shift row becomes `seats` seats.
2. A person can take a seat when: they are available for the shift, they can do the role, they are not already in another seat of the same shift, no shift they already hold overlaps in time (a shift that ends when another starts is fine), and the new hours stay at or under their cap.
3. Seats with the fewest possible people go first. This keeps a seat with one candidate from losing that candidate to an easier seat.
4. For each seat, the person with the smallest key wins: (a) load, which is hours so far divided by cap, so a person with a big cap takes proportionally more; (b) preferred role first; (c) fewer shifts so far; (d) idle longest; (e) person ID. The key has no random part.
5. If no one can take a seat, it is a gap.
6. Swap improvement: the tool takes the person with the highest load and the person with the lowest load. It moves one seat from high to low when that narrows the gap and does not push the low person above the old high load. It stops when no move helps or after `--max-swaps` moves. Seats that become fillable after the swaps are then filled.
7. Fairness score: Jain's index over the loads of people who have any availability. It is 1.00 when all loads are equal and 1/n when one person does everything. Each person with availability but no shift is listed as `FAIR001`.

Worked example. Three 4-hour sorter shifts (A, B, C). Volunteer 01 has a cap of 8 hours and Volunteer 02 a cap of 16. Both are available for all three.
- A: both have load 0 and the same preference, shift count and idle time, so the lower ID wins: Volunteer 01 (load now 4/8 = 0.50).
- B: Volunteer 02 has load 0, which is below 0.50, so Volunteer 02 takes it (load 4/16 = 0.25).
- C: Volunteer 02 has load 0.25, below 0.50, so Volunteer 02 takes it (load 0.50).
Result: 4 hours and 8 hours, both at load 0.50. The score is 1.00. The swap step finds nothing to move.

## Gaps report codes
Checked in this order. The first that fits is used.
- `GAP001`: no one is available for the shift.
- `GAP002`: people are available, but no one can do the role.
- `GAP003`: qualified people are available, but they would pass their hour cap. The report names them. If some qualified people are busy too, they are named as well.
- `GAP004`: qualified people are available, but all are busy with an overlapping shift or are already in this shift. The report names them so the coordinator can ask.
- `GAP005`: other. It should not occur. A test fails if the demo produces it.

## Design notes
- Greedy plus swap. The greedy pass is fast and easy to explain. The swap pass repairs the imbalance that the order of seats can leave.
- Scarce seats go first. Filling the easy seats first can use up the only candidate of a hard seat.
- Deterministic. No random numbers, every tie has a final tie-break (person ID), and loads use exact fractions, so two runs on the same input give byte-equal output (a test checks this).
- Gap reasons are worked out on the final schedule, after the swap and refill steps.
- `fairness SCHEDULE PEOPLE` has no availability file. It counts every person in `people.csv` and does not check `FAIR001`. Use `assign` for `FAIR001`.
- The swap rule compares the highest load with the lowest load only. Its stop test uses the shortest shift of the high person.

## Limits
- The method is a heuristic. It does not claim an optimal or perfectly fair schedule.
- It does not send messages, make calendars, or let volunteers swap shifts.
- A person with `max_hours` of 0 can never be assigned and counts in the fairness score if they have availability.
- Times are on one calendar date. A shift cannot cross midnight.

## All data is synthetic
All names, IDs, and dates in the samples, tests, and demo are made up ("Volunteer 01", "Demo Community Pantry"). No real person or organization is used.

## Reference
Jain, Chiu, Hawe (1984), "A Quantitative Measure of Fairness and Discrimination for Resource Allocation in Shared Computer Systems", DEC technical report 301. The tool takes the formula only.

## License
MIT. See `LICENSE`.
