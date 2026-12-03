"""Gap reasons and the plain sentence for each empty seat."""
from dataclasses import dataclass

GAP_TEXT = {
    "GAP001": "no one is available for this shift",
    "GAP002": "people are available but no one can do this role",
    "GAP003": "qualified people are available but all would pass their hour cap",
    "GAP004": "qualified people are available but all are busy with an overlapping shift",
    "GAP005": "other reason",
}


@dataclass
class Gap:
    shift: object  # Shift
    num: int
    code: str
    capped: list  # names of qualified people who would pass the cap
    busy: list    # names of qualified people who are busy


def _people(n):
    return "1 person" if n == 1 else f"{n} people"


def classify(plan, shift, num):
    """Return the Gap for an empty seat. Reasons are checked in order."""
    avail = [p for p in plan.ids if shift.shift_id in plan.inputs.avail[p]]
    if not avail:
        return Gap(shift, num, "GAP001", [], [])
    qualified = [p for p in avail if shift.role in plan.people[p].roles]
    if not qualified:
        return Gap(shift, num, "GAP002", [], [])
    capped = [p for p in qualified if plan.capped(p, shift)]
    busy = [p for p in qualified if p not in capped and plan.busy(p, shift)]
    name = lambda p: plan.people[p].name
    if capped:
        code = "GAP003"
    elif busy and len(busy) == len(qualified):
        code = "GAP004"
    else:
        code = "GAP005"
    return Gap(shift, num, code, [name(p) for p in capped], [name(p) for p in busy])


def sentence(gap):
    """One plain sentence for the coordinator."""
    s = gap.shift
    head = f"{s.label}, {s.role}, seat {gap.num}: "
    if gap.code == "GAP001":
        return head + "no one is available for this shift."
    if gap.code == "GAP002":
        return head + f"people are available, but no one can do the role {s.role}."
    text = head + "no one is free who can do this role."
    if gap.capped:
        text += (f" {_people(len(gap.capped))} can work as {s.role} but would pass "
                 f"the hour cap: {', '.join(gap.capped)}.")
    if gap.busy:
        text += (f" {_people(len(gap.busy))} can work as {s.role} but "
                 f"{'is' if len(gap.busy) == 1 else 'are'} busy: {', '.join(gap.busy)}.")
    return text
