"""Balanced fixed-effects analysis of one response from a frozen run sheet."""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import f, t

from .doe import BLOCKED, SEQUENTIAL, LEVELS, REPEATS

TEMP = "Temperature °C"


@dataclass
class Analysis:
    summary: pd.DataFrame
    anova: pd.DataFrame | None = None
    message: str = ""


def analyze(data, response):
    """One row per independent wafer. Never pool studies or count edits as runs."""
    design = data["Design"].iloc[0]
    blocked = design == BLOCKED
    if (design not in (SEQUENTIAL, BLOCKED) or data["Design"].nunique() != 1
            or data["Wafer"].duplicated().any() or len(data) != len(LEVELS) * REPEATS
            or not data.groupby(TEMP).size().reindex(LEVELS).eq(REPEATS).all()):
        raise ValueError("Expected a single balanced run sheet with one row per wafer.")
    if blocked:
        cells = pd.crosstab(data[TEMP], data["Period"])
        if cells.shape != (len(LEVELS), REPEATS) or not cells.eq(1).all().all():
            raise ValueError("Each block must contain one wafer per setpoint.")
    y = data[response].astype(float)
    if np.isinf(y).any():
        raise ValueError("Check nonfinite measurements.")
    stats = y.groupby(data[TEMP]).agg(["count", "mean", "std", "min", "max"])
    stats.columns = ["n", "Mean", "SD", "Min", "Max"]
    stats["Range"] = (stats.Max - stats.Min).where(stats.n >= 2)
    if y.isna().any():
        return Analysis(stats, message=f"Missing {y.isna().sum()} of {len(y)} readings. "
                        "Complete this response to calculate confidence intervals and ANOVA.")

    # Orthogonal effects for a complete, balanced design. Center before subtraction.
    centered = y - y.mean()
    residual = centered.copy()
    sources = {}
    for label, factor in [("Setpoint", TEMP)] + ([("Period", "Period")] if blocked else []):
        effect = centered.groupby(data[factor]).transform("mean")
        residual -= effect
        sources[label] = (data[factor].nunique() - 1, effect @ effect)
    df = len(y) - 1 - sum(d for d, _ in sources.values())
    sse = residual @ residual
    mse = sse / df
    if not np.isfinite(mse) or not np.isfinite(centered @ centered):
        raise ValueError("Measurement magnitudes exceed the supported numerical range.")
    if np.sqrt(mse) <= 16 * np.finfo(float).eps * y.abs().max():
        return Analysis(stats, message="Residual variation is zero or below numerical precision. "
                        "Check measurement resolution. F-tests and intervals are unavailable.")

    half_width = t.ppf(0.975, df) * np.sqrt(mse / stats.n)
    stats["95% lower"] = stats.Mean - half_width
    stats["95% upper"] = stats.Mean + half_width
    table = []
    for label, (d, ss) in sources.items():
        ratio = (ss / d) / mse
        table.append((label, d, ss, ss / d, ratio, f.sf(ratio, d, df)))
    table.extend([("Residual", df, sse, mse, None, None),
                  ("Total", len(y) - 1, centered @ centered, None, None, None)])
    return Analysis(stats, pd.DataFrame(table, columns=["Source", "df", "SS", "MS", "F", "p"]))
