"""Fair assignment: scarce seats first, lowest load wins, then swap improvement."""
from dataclasses import dataclass

from .fairness import load_of
from .gaps import classify
from .model import Row, fmt_time, overlap


@dataclass(frozen=True)
class Seat:
    shift: object  # Shift
    num: int

    @property
    def key(self):
        return (self.shift.shift_id, self.shift.role, self.num)

    @property
    def sort_key(self):
        return self.shift.sort_key + (self.num,)


class Plan:
    """Working state: who holds which seat."""

    def __init__(self, inputs):
        self.inputs = inputs
        self.people = inputs.people
        self.ids = sorted(inputs.people)
        self.minutes = {p: 0 for p in self.ids}
        self.slots = {p: [] for p in self.ids}  # (Shift, seat number) per person
        self.owner = {}                          # seat key -> person id

    def load(self, pid):
        return load_of(self.minutes[pid], self.people[pid].max_hours)

    def qualified(self, pid, shift):
        return shift.shift_id in self.inputs.avail[pid] and shift.role in self.people[pid].roles

    def busy(self, pid, shift):
        return any(s.shift_id == shift.shift_id or overlap(s, shift) for s, _ in self.slots[pid])

    def capped(self, pid, shift):
        return self.minutes[pid] + shift.minutes > self.people[pid].cap_minutes

    def eligible(self, pid, shift):
        """Rule 2: available, role ok, not busy, within the hour cap."""
        return self.qualified(pid, shift) and not self.busy(pid, shift) and not self.capped(pid, shift)

    def last_end(self, pid):
        ends = [s.day * 1440 + s.end for s, _ in self.slots[pid]]
        return max(ends) if ends else -1

    def pick_key(self, pid, shift):
        """Rule 4: the smallest key wins."""
        pref = 0 if shift.role == self.people[pid].preferred_role else 1
        return (self.load(pid), pref, len(self.slots[pid]), self.last_end(pid), pid)

    def give(self, seat, pid):
        self.owner[seat.key] = pid
        self.slots[pid].append((seat.shift, seat.num))
        self.minutes[pid] += seat.shift.minutes

    def take_back(self, seat, pid):
        del self.owner[seat.key]
        self.slots[pid].remove((seat.shift, seat.num))
        self.minutes[pid] -= seat.shift.minutes


def expand_seats(shifts):
    return [Seat(s, n) for s in shifts for n in range(1, s.seats + 1)]


def choose(plan, seat):
    """Best eligible person for the seat, or None."""
    best = [p for p in plan.ids if plan.eligible(p, seat.shift)]
    return min(best, key=lambda p: plan.pick_key(p, seat.shift)) if best else None


def swap_improve(plan, max_swaps):
    """Rule 6. Move seats from the highest load to the lowest load. Return the move count."""
    pool = [p for p in plan.ids if plan.inputs.avail[p] and plan.people[p].max_hours > 0]
    done = 0
    while done < max_swaps and len(pool) > 1:
        low = min(pool, key=lambda p: (plan.load(p), p))
        moved = False
        for high in sorted(pool, key=lambda p: (-plan.load(p), p)):
            if high == low or not plan.slots[high]:
                continue
            spread = plan.load(high) - plan.load(low)
            shortest = min(s.minutes for s, _ in plan.slots[high])
            if spread <= load_of(shortest, plan.people[low].max_hours):
                return done  # no gain is possible
            for shift, num in sorted(plan.slots[high], key=lambda x: (x[0].sort_key, x[1])):
                if not plan.eligible(low, shift):
                    continue
                new_low = load_of(plan.minutes[low] + shift.minutes, plan.people[low].max_hours)
                new_high = load_of(plan.minutes[high] - shift.minutes, plan.people[high].max_hours)
                if new_low <= plan.load(high) and new_high - new_low < spread:
                    seat = Seat(shift, num)
                    plan.take_back(seat, high)
                    plan.give(seat, low)
                    moved = True
                    break
            if moved:
                break  # high is not stuck; start a new round
        if not moved:
            break  # every high person is stuck
        done += 1
    return done


@dataclass
class Result:
    rows: list
    gaps: list
    swaps: int
    minutes: dict
    plan: Plan

    @property
    def seats(self):
        return len(self.rows)

    @property
    def filled(self):
        return sum(1 for r in self.rows if r.person_id)


def run(inputs, max_swaps=200):
    plan = Plan(inputs)
    seats = expand_seats(inputs.shifts)
    scarcity = {s.key: sum(1 for p in plan.ids if plan.eligible(p, s.shift)) for s in seats}
    order = sorted(seats, key=lambda s: (scarcity[s.key],) + s.sort_key)
    for seat in order:
        pid = choose(plan, seat)
        if pid:
            plan.give(seat, pid)
    swaps = swap_improve(plan, max_swaps)
    for seat in order:  # swaps can free capacity, so try the empty seats again
        if seat.key not in plan.owner:
            pid = choose(plan, seat)
            if pid:
                plan.give(seat, pid)
    rows, gaps = [], []
    for seat in sorted(seats, key=lambda s: s.sort_key):
        s, pid = seat.shift, plan.owner.get(seat.key, "")
        name = plan.people[pid].name if pid else ""
        rows.append(Row(s.shift_id, s.date, fmt_time(s.start), fmt_time(s.end),
                        s.role, seat.num, pid, name))
        if not pid:
            gaps.append(classify(plan, s, seat.num))
    result = Result(rows, gaps, swaps, dict(plan.minutes), plan)
    reconcile(result, seats)
    return result


def reconcile(result, seats):
    """Rule 13: totals must match."""
    if result.seats != len(seats) or result.seats != result.filled + len(result.gaps):
        raise RuntimeError("seat totals do not reconcile")
    filled_minutes = sum(s.shift.minutes for s in seats if s.key in result.plan.owner)
    if filled_minutes != sum(result.minutes.values()):
        raise RuntimeError("hour totals do not reconcile")
