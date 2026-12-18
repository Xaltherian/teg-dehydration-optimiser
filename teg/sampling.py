"""Latin hypercube designs over the input ranges in the study config."""

from __future__ import annotations

from collections.abc import Sequence

import pandas as pd
from scipy.stats import qmc

from teg.config import Input


def latin_hypercube(
    inputs: Sequence[Input], n: int, seed: int | None = None, optimization: str | None = None
) -> pd.DataFrame:
    """Return n cases, one row each, with one column per input, scaled to [low, high].

    `optimization` is passed to scipy's LatinHypercube ("random-cd", "lloyd" or None).
    Pass a seed so a design can be rebuilt exactly.
    """
    if n < 1:
        raise ValueError("n must be at least 1")
    if not inputs:
        raise ValueError("no inputs given")
    sampler = qmc.LatinHypercube(d=len(inputs), rng=seed, optimization=optimization)
    unit = sampler.random(n)
    lows = [v.low for v in inputs]
    highs = [v.high for v in inputs]
    scaled = qmc.scale(unit, lows, highs)
    df = pd.DataFrame(scaled, columns=[v.name for v in inputs])
    df.index.name = "case"
    return df
