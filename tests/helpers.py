"""Small builders for test inputs."""
from shiftsched.assign import Plan, Seat, run
from shiftsched.model import load_inputs


def S(sid, date, start, end, role, seats=1):
    return (sid, date, start, end, role, seats)


def P(pid, roles="x", cap=8, pref="", name=None):
    return (pid, name or f"Name {pid}", roles, cap, pref)


def build(shifts, people, avail):
    """Make Inputs from tuples. avail is a list of (person_id, shift_id)."""
    st = "shift_id,date,start,end,role,seats\n" + "".join(",".join(map(str, s)) + "\n" for s in shifts)
    pt = "person_id,name,roles,max_hours,preferred_role\n" + "".join(",".join(map(str, p)) + "\n" for p in people)
    at = "person_id,shift_id\n" + "".join(f"{a},{b}\n" for a, b in avail)
    return load_inputs(st, pt, at)


def owners(result):
    """Map (shift_id, role, seat) to person_id from a Result."""
    return {(r.shift_id, r.role, r.seat): r.person_id for r in result.rows}


__all__ = ["S", "P", "build", "owners", "Plan", "Seat", "run"]
