"""Fairness measure: Jain's index over loads (hours / max hours)."""
from dataclasses import dataclass
from fractions import Fraction


def load_of(minutes, max_hours):
    """Share of the personal hour cap that is used."""
    return Fraction(minutes) / (max_hours * 60) if max_hours > 0 else Fraction(0)


def jain(loads):
    """J = (sum x)^2 / (n * sum x^2). J is 1 when all loads are equal."""
    n = len(loads)
    squares = sum(x * x for x in loads)
    if n == 0 or squares == 0:
        return 1.0
    total = sum(loads)
    return float(total * total / (n * squares))


@dataclass
class Fairness:
    score: float
    min_hours: float
    max_hours: float
    zero_ids: list  # people with availability but no shift (FAIR001)
    count: int


def measure(people, minutes, population):
    """Measure fairness for the person ids in population."""
    loads = [load_of(minutes.get(p, 0), people[p].max_hours) for p in population]
    hours = [minutes.get(p, 0) / 60 for p in population]
    return Fairness(
        score=jain(loads),
        min_hours=min(hours) if hours else 0.0,
        max_hours=max(hours) if hours else 0.0,
        zero_ids=[p for p in population if minutes.get(p, 0) == 0],
        count=len(population),
    )
