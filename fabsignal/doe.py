"""Planning only. All temperature levels are hypothetical, with no SECOM mapping."""
from collections import defaultdict
from dataclasses import dataclass
from math import isfinite
from random import Random

import pandas as pd

LEVELS = (350.0, 362.5, 375.0, 387.5, 400.0)
REPEATS = 3
EXAMPLE = ((375,350,400,362.5,387.5), (400,387.5,350,375,362.5),
           (362.5,400,375,387.5,350))
SEQUENTIAL = "Sequential"
BLOCKED = "Randomized blocks"


@dataclass(frozen=True)
class Plan:
    design: str
    runs: pd.DataFrame

    @property
    def changes(self):
        return int(self.runs["Change"].sum())

    @property
    def stabilization(self):
        return float(self.runs["Stabilization min"].sum())

    @property
    def minutes(self):
        return self.runs["Finish min"].iloc[-1]

    @property
    def cost(self):
        return self.runs["Cost USD"].sum(min_count=len(self.runs))

    @property
    def coverage(self):
        return self.runs.groupby("Period")["Temperature °C"].nunique().tolist()


def schedules(settle=30., cycle=None, rate=None, seed=None):
    """Same assignments, different execution order. The first setpoint is ready."""
    for value in (settle, cycle, rate):
        if value is not None and (not isfinite(value) or value < 0):
            raise ValueError("Times and costs must be finite and nonnegative")
    if settle is None:
        raise ValueError("Enter a stabilization time")
    rng = Random(seed)
    blocks = EXAMPLE if seed is None else [rng.sample(LEVELS,len(LEVELS)) for _ in range(REPEATS)]
    sequences = {
        SEQUENTIAL: [t for t in LEVELS for _ in range(REPEATS)],
        BLOCKED: [t for block in blocks for t in block]
    }
    plans = []
    for name, sequence in sequences.items():
        elapsed, last = 0., None
        counts = defaultdict(int)
        rows = []
        for run, t in enumerate(sequence,1):
            counts[t] += 1
            wafer = LEVELS.index(t)*REPEATS + counts[t]
            change = last is not None and t != last
            wait = settle if change else 0.
            duration = wait + cycle if cycle is not None else None
            finish = elapsed + duration if duration is not None else None
            cost = duration * rate / 60 if duration is not None and rate is not None else None
            rows.append({"Design":name, "Run":run, "Period":(run-1)//len(LEVELS)+1,
                         "Wafer":f"W{wafer:02d}", "Temperature °C":float(t),
                         "Replicate":counts[t], "Change":change, "Stabilization min":wait,
                         "Cycle min":cycle, "Finish min":finish, "Rate USD per hour":rate,
                         "Cost USD":cost, "Seed":seed if name==BLOCKED else None,
                         "Order":("Ascending" if name==SEQUENTIAL else
                                  "Workshop example" if seed is None else "Seeded")})
            last, elapsed = t, finish
        plans.append(Plan(name,pd.DataFrame(rows)))
    return tuple(plans)


@dataclass(frozen=True)
class Booking:
    """All monetary amounts are for the entire plan, rounded once to cents."""
    base_hours: float | None
    reserve_hours: float | None
    booked_hours: float | None
    base_cost: float | None
    booked_cost: float | None
    balance: float | None

    def summary(self):
        return {
            "Base hours": self.base_hours,
            "Time buffer (h)": self.reserve_hours,
            "Reserved hours": self.booked_hours,
            "Base cost (USD)": self.base_cost,
            "Reserved cost (USD)": self.booked_cost,
            "Budget remaining (USD)": self.balance,
        }


def booking(plan, budget=None, reserve_pct=10., whole_hours=False):
    """Apply contingency to total time, then round once if the chamber requires it."""
    from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP

    if budget is not None and (not isfinite(budget) or budget < 0):
        raise ValueError("Budget must be nonnegative and finite")
    if not isfinite(reserve_pct) or reserve_pct < 0:
        raise ValueError("Reserve must be nonnegative and finite")
    if pd.isna(plan.minutes):
        return Booking(None, None, None, None, None, None)

    # Rebuild from inputs rather than accumulating floating-point per-run durations.
    cycle = Decimal(str(plan.runs["Cycle min"].iloc[0]))
    minutes = cycle * len(plan.runs) + sum(Decimal(str(v)) for v in plan.runs["Stabilization min"])
    reserve = minutes * Decimal(str(reserve_pct)) / 100
    hours = (minutes + reserve) / 60
    if whole_hours:
        hours = hours.to_integral_value(rounding=ROUND_CEILING)
    durations = (float(minutes / 60), float(reserve / 60), float(hours))
    rate = plan.runs["Rate USD per hour"].iloc[0]
    if pd.isna(rate):
        return Booking(*durations, None, None, None)

    def cents(number):
        return number.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    hourly = Decimal(str(rate))
    base = cents(minutes * hourly / 60)
    total = cents(hours * hourly)
    balance = None if budget is None else float(cents(Decimal(str(budget))) - total)
    return Booking(*durations, float(base), float(total), balance)
