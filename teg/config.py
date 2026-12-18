"""Read the study config: which flowsheet values to vary, their ranges, and what to record.

The config is a TOML file. See config/study.template.toml for the layout.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Variable:
    """One value in the flowsheet, found by the object's tag and a DWSIM property ID."""

    name: str
    tag: str
    prop: str
    unit: str = ""


@dataclass(frozen=True)
class Input(Variable):
    low: float = 0.0
    high: float = 0.0


@dataclass(frozen=True)
class Study:
    flowsheet: Path | None
    inputs: tuple[Input, ...]
    outputs: tuple[Variable, ...]


class ConfigError(ValueError):
    pass


# Columns the run log writes itself; inputs and outputs can't use these names.
RESERVED = ("run", "started_utc", "seconds", "status", "message")


def _require(table: dict, key: str, where: str):
    if key not in table:
        raise ConfigError(f"{where}: missing '{key}'")
    return table[key]


def load_study(path: str | Path) -> Study:
    path = Path(path)
    with path.open("rb") as f:
        data = tomllib.load(f)

    flowsheet = data.get("flowsheet")
    if flowsheet is not None:
        flowsheet = (path.parent / flowsheet).resolve()

    inputs = []
    for name, t in data.get("inputs", {}).items():
        where = f"[inputs.{name}]"
        low = float(_require(t, "low", where))
        high = float(_require(t, "high", where))
        if not low < high:
            raise ConfigError(f"{where}: low must be below high (got {low}, {high})")
        inputs.append(
            Input(
                name=name,
                tag=str(_require(t, "tag", where)),
                prop=str(_require(t, "property", where)),
                unit=str(t.get("unit", "")),
                low=low,
                high=high,
            )
        )

    outputs = []
    for name, t in data.get("outputs", {}).items():
        where = f"[outputs.{name}]"
        outputs.append(
            Variable(
                name=name,
                tag=str(_require(t, "tag", where)),
                prop=str(_require(t, "property", where)),
                unit=str(t.get("unit", "")),
            )
        )

    if not inputs:
        raise ConfigError(f"{path}: no [inputs.*] tables")
    if not outputs:
        raise ConfigError(f"{path}: no [outputs.*] tables")
    names = [v.name for v in inputs] + [v.name for v in outputs]
    taken = sorted(set(names) & set(RESERVED))
    if taken:
        raise ConfigError(f"{path}: these names are used by the run log: {taken}")
    dupes = {n for n in names if names.count(n) > 1}
    if dupes:
        raise ConfigError(f"{path}: names used twice: {sorted(dupes)}")

    return Study(flowsheet=flowsheet, inputs=tuple(inputs), outputs=tuple(outputs))
