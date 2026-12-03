"""Synthetic "Demo Community Pantry" month. No random numbers."""

# (shift_id, date, start, end, first role, second role)
SHIFTS = [
    ("S01", "2026-07-04", "09:00", "13:00", "sorter", "driver"),
    ("S02", "2026-07-04", "13:00", "17:00", "greeter", "cashier"),
    ("S03", "2026-07-11", "09:00", "13:00", "sorter", "driver"),
    ("S04", "2026-07-11", "13:00", "17:00", "greeter", "cashier"),
    ("S05", "2026-07-18", "09:00", "13:00", "sorter", "driver"),
    ("S06", "2026-07-18", "13:00", "17:00", "greeter", "cashier"),
    ("S07", "2026-07-25", "09:00", "13:00", "sorter", "driver"),
    ("S08", "2026-07-25", "13:00", "17:00", "greeter", "cashier"),
    ("S09", "2026-07-05", "10:00", "14:00", "sorter", "greeter"),
    ("S10", "2026-07-12", "10:00", "14:00", "sorter", "greeter"),
    ("S11", "2026-07-19", "10:00", "14:00", "sorter", "greeter"),
    ("S12", "2026-07-26", "10:00", "14:00", "sorter", "greeter"),
    ("S13", "2026-07-01", "17:00", "20:00", "cashier", "driver"),
    ("S14", "2026-07-08", "17:00", "20:00", "cashier", "driver"),
    ("S15", "2026-07-15", "17:00", "20:00", "cashier", "driver"),
    ("S16", "2026-07-22", "17:00", "20:00", "cashier", "driver"),
    ("S17", "2026-07-29", "17:00", "20:00", "cashier", "driver"),
    ("S18", "2026-07-04", "11:00", "15:00", "sorter", "driver"),  # overlaps S01 and S02 (GAP004)
    ("S19", "2026-07-30", "09:00", "12:00", "greeter", "cashier"),  # nobody can attend (GAP001)
    ("S20", "2026-07-31", "14:00", "18:00", "sorter", "translator"),  # nobody is a translator (GAP002)
]

# (person_id, roles, max_hours, preferred_role)
PEOPLE = [
    ("V01", "driver|sorter", 16, "driver"),
    ("V02", "driver|cashier", 12, "driver"),
    ("V03", "driver", 4, "driver"),  # cap of 4 hours, the only driver on S05 and S07 (GAP003)
    ("V04", "driver|greeter", 12, "greeter"),
    ("V05", "driver|sorter", 10, "sorter"),
    ("V06", "sorter", 8, "sorter"),
    ("V07", "sorter|greeter", 8, "greeter"),
    ("V08", "sorter", 12, "sorter"),
    ("V09", "sorter|cashier", 8, "cashier"),
    ("V10", "sorter", 8, "sorter"),
    ("V11", "sorter|greeter", 12, "sorter"),
    ("V12", "sorter", 6, "sorter"),
    ("V13", "greeter", 8, "greeter"),
    ("V14", "greeter|cashier", 8, "cashier"),
    ("V15", "greeter", 12, "greeter"),
    ("V16", "greeter|sorter", 6, "greeter"),
    ("V17", "greeter", 8, "greeter"),
    ("V18", "cashier", 8, "cashier"),
    ("V19", "cashier|greeter", 12, "cashier"),
    ("V20", "cashier", 8, "cashier"),
    ("V21", "cashier|sorter", 10, "cashier"),
    ("V22", "cashier", 8, "cashier"),
    ("V23", "cashier|greeter", 8, "greeter"),
    ("V24", "sorter|driver|greeter|cashier", 40, "sorter"),  # fairness stress: cap 40
]

# On these shifts only the listed people may drive.
ONLY_DRIVER = {"S01": {"V02"}, "S18": {"V02"}, "S05": {"V03"}, "S07": {"V03"}}


def _available(i, pid, roles, j, sid):
    if sid == "S19":
        return False
    if pid == "V03":
        return sid in ("S05", "S07")
    if pid == "V24":
        return sid not in ONLY_DRIVER
    if sid in ONLY_DRIVER and "driver" in roles.split("|"):
        return pid in ONLY_DRIVER[sid]
    return (i + 2 * j) % 3 != 0


def generate():
    """Return {file name: text} for the three input files."""
    shifts = ["shift_id,date,start,end,role,seats"]
    for sid, d, a, b, r1, r2 in SHIFTS:
        shifts += [f"{sid},{d},{a},{b},{r1},1", f"{sid},{d},{a},{b},{r2},1"]
    people = ["person_id,name,roles,max_hours,preferred_role"]
    avail = ["person_id,shift_id"]
    for i, (pid, roles, cap, pref) in enumerate(PEOPLE, 1):
        people.append(f"{pid},Volunteer {i:02d},{roles},{cap},{pref}")
        for j, s in enumerate(SHIFTS, 1):
            if _available(i, pid, roles, j, s[0]):
                avail.append(f"{pid},{s[0]}")
    return {"shifts.csv": "\n".join(shifts) + "\n",
            "people.csv": "\n".join(people) + "\n",
            "availability.csv": "\n".join(avail) + "\n"}
