"""Plotting helpers. They take data in and return a matplotlib Figure; no data ships with them."""

from __future__ import annotations

from collections.abc import Sequence

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.figure import Figure


def design_pairs(cases: pd.DataFrame, columns: Sequence[str] | None = None) -> Figure:
    """Pairwise scatter of a sampling design, to see how evenly it covers the space."""
    cols = list(cases.columns if columns is None else columns)
    k = len(cols)
    fig, axes = plt.subplots(k, k, figsize=(2.2 * k, 2.2 * k), squeeze=False)
    for i, yi in enumerate(cols):
        for j, xj in enumerate(cols):
            ax = axes[i][j]
            if i == j:
                ax.hist(cases[xj].dropna(), bins=20)
            else:
                ax.scatter(cases[xj], cases[yi], s=6)
            if i == k - 1:
                ax.set_xlabel(xj)
            if j == 0:
                ax.set_ylabel(yi)
    fig.tight_layout()
    return fig


def run_status(runs: pd.DataFrame, status_col: str = "status") -> Figure:
    """Bar chart of how many runs solved and how many failed."""
    counts = runs[status_col].value_counts()
    fig, ax = plt.subplots(figsize=(4, 3))
    ax.bar(counts.index.astype(str), counts.to_numpy())
    ax.set_ylabel("runs")
    fig.tight_layout()
    return fig


def response(runs: pd.DataFrame, x: str, y: str, color: str | None = None, ax=None) -> Figure:
    """Scatter of one column against another, optionally coloured by a third."""
    if ax is None:
        fig, ax = plt.subplots(figsize=(5, 4))
    else:
        fig = ax.figure
    if color is None:
        ax.scatter(runs[x], runs[y], s=10)
    else:
        sc = ax.scatter(runs[x], runs[y], c=runs[color], s=10)
        fig.colorbar(sc, ax=ax, label=color)
    ax.set_xlabel(x)
    ax.set_ylabel(y)
    fig.tight_layout()
    return fig


def parity(y_true, y_pred, label: str = "") -> Figure:
    """Predicted against simulated values, with the y = x line."""
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    fig, ax = plt.subplots(figsize=(4, 4))
    ax.scatter(y_true, y_pred, s=10)
    both = np.concatenate([y_true, y_pred])
    both = both[np.isfinite(both)]
    if both.size:
        lo, hi = both.min(), both.max()
        ax.plot([lo, hi], [lo, hi], linestyle="--", linewidth=1)
    ax.set_xlabel(f"simulated {label}".strip())
    ax.set_ylabel(f"predicted {label}".strip())
    fig.tight_layout()
    return fig
