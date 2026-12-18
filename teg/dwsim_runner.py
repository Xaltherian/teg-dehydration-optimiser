"""Run a DWSIM flowsheet many times from Python and log every run to CSV.

DWSIM's automation API is .NET; this talks to it through pythonnet. It is written and tested
against DWSIM 9.0.5 on Windows, which runs on .NET Framework, so pythonnet loads "netfx".

Values are read and written with DWSIM property IDs (for example PROP_MS_0 is a material
stream's temperature) in SI units. To see the IDs an object has, run:

    uv run python -m teg.dwsim_runner props <flowsheet> <object tag>

Each run sets the inputs, solves, and reads the outputs. A run that raises, returns solver
errors, or gives an output that isn't a number is logged with status "failed" and the message,
and the batch carries on.

Set only values the flowsheet doesn't calculate itself (a feed stream, a unit's spec). A
stream with something flowing into it is recalculated on solve and the value set is lost; the
runner reads every input back after the solve and marks such a run failed.
DWSIM 9.0.5 prints an error about ThermoC when it starts; it doesn't affect other packages.
"""

from __future__ import annotations

import argparse
import csv
import math
import os
import sys
import time
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from teg.config import RESERVED, Variable

DWSIM_ENV = "DWSIM_PATH"


def find_dwsim() -> Path | None:
    """Return the DWSIM install folder, or None if it can't be found.

    Looks at $DWSIM_PATH first, then the default per-user install (%LOCALAPPDATA%\\DWSIM).
    """
    candidates = []
    if os.environ.get(DWSIM_ENV):
        candidates.append(Path(os.environ[DWSIM_ENV]))
    if os.environ.get("LOCALAPPDATA"):
        candidates.append(Path(os.environ["LOCALAPPDATA"]) / "DWSIM")
    for c in candidates:
        if (c / "DWSIM.Automation.dll").is_file():
            return c
    return None


class DWSIMNotFound(RuntimeError):
    pass


@dataclass
class _Api:
    automation: object
    property_type: object


_api: _Api | None = None


def _load_api() -> _Api:
    """Load DWSIM's .NET assemblies once per process."""
    global _api
    if _api is not None:
        return _api
    home = find_dwsim()
    if home is None:
        raise DWSIMNotFound(f"DWSIM not found. Install it, or set {DWSIM_ENV} to its folder.")
    import pythonnet

    pythonnet.load("netfx")
    import clr

    # DWSIM finds its own files relative to the working folder while it starts up.
    here = Path.cwd()
    os.chdir(home)
    try:
        sys.path.append(str(home))
        clr.AddReference(str(home / "DWSIM.Automation.dll"))
        clr.AddReference(str(home / "DWSIM.Interfaces.dll"))
        from DWSIM.Automation import Automation3
        from DWSIM.Interfaces.Enums import PropertyType

        _api = _Api(automation=Automation3(), property_type=PropertyType)
    finally:
        os.chdir(here)
    return _api


class Flowsheet:
    """A DWSIM flowsheet file opened through the automation API."""

    def __init__(self, path: str | Path):
        self.path = Path(path).resolve()
        if not self.path.is_file():
            raise FileNotFoundError(self.path)
        self._api = _load_api()
        self.reload()

    def reload(self) -> None:
        self._sim = self._api.automation.LoadFlowsheet(str(self.path))
        self._by_tag = {o.GraphicObject.Tag: o for o in self._sim.SimulationObjects.Values}
        self._props: dict[str, set[str]] = {}

    def tags(self) -> list[str]:
        return sorted(self._by_tag)

    def _obj(self, tag: str):
        try:
            return self._by_tag[tag]
        except KeyError:
            raise KeyError(f"no object tagged {tag!r} in {self.path.name}") from None

    def properties(self, tag: str, writable_only: bool = False) -> list[str]:
        pt = self._api.property_type
        kind = pt.WR if writable_only else pt.ALL
        return list(self._obj(tag).GetProperties(kind))

    def unit(self, tag: str, prop: str) -> str:
        return str(self._obj(tag).GetPropertyUnit(prop, None))

    def get(self, tag: str, prop: str):
        return self._obj(tag).GetPropertyValue(prop, None)

    def set(self, tag: str, prop: str, value: float) -> None:
        if tag not in self._props:
            self._props[tag] = set(self.properties(tag, writable_only=True))
        if prop not in self._props[tag]:
            raise KeyError(f"{tag!r} has no writable property {prop!r}")
        self._obj(tag).SetPropertyValue(prop, float(value), None)

    def solve(self) -> list[str]:
        """Solve the flowsheet. Returns DWSIM's error messages; an empty list means it solved."""
        errors = self._api.automation.CalculateFlowsheet4(self._sim)
        return [str(e.Message) for e in errors] if errors is not None else []


@dataclass
class RunLog:
    """Writes one CSV row per run and flushes it, so a crash keeps the runs already done."""

    path: Path
    inputs: Sequence[Variable]
    outputs: Sequence[Variable]
    _file: object = field(default=None, init=False, repr=False)
    _writer: object = field(default=None, init=False, repr=False)

    def columns(self) -> list[str]:
        return list(RESERVED) + [v.name for v in self.inputs] + [v.name for v in self.outputs]

    def __enter__(self) -> RunLog:
        names = [v.name for v in self.inputs] + [v.name for v in self.outputs]
        clash = sorted({n for n in names if n in RESERVED or names.count(n) > 1})
        if clash:
            raise ValueError(f"names clash with each other or with the log's own columns: {clash}")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        new = not self.path.exists() or self.path.stat().st_size == 0
        if not new:
            with self.path.open(newline="", encoding="utf-8") as f:
                header = next(csv.reader(f), [])
            if header != self.columns():
                raise ValueError(f"{self.path} has other columns; log to a new file")
        self._file = self.path.open("a", newline="", encoding="utf-8")
        self._writer = csv.DictWriter(self._file, fieldnames=self.columns())
        if new:
            self._writer.writeheader()
        return self

    def write(self, row: Mapping) -> None:
        self._writer.writerow({k: row.get(k, "") for k in self.columns()})
        self._file.flush()

    def __exit__(self, *exc) -> None:
        self._file.close()


def _as_number(value) -> float | None:
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def run_case(
    flowsheet, case: Mapping[str, float], inputs: Sequence[Variable], outputs: Sequence[Variable]
) -> dict:
    """Set the inputs, solve, read the outputs. Never raises; failures come back in the row."""
    row: dict = {"started_utc": datetime.now(UTC).isoformat(timespec="seconds")}
    row.update({v.name: case[v.name] for v in inputs})
    t0 = time.perf_counter()
    try:
        for v in inputs:
            flowsheet.set(v.tag, v.prop, case[v.name])
        errors = flowsheet.solve()
        moved = []
        for v in inputs:
            now = _as_number(flowsheet.get(v.tag, v.prop))
            if now is None or not math.isclose(now, case[v.name], rel_tol=1e-6, abs_tol=1e-12):
                moved.append(f"{v.name} (set {case[v.name]}, solved with {now})")
        bad = []
        for v in outputs:
            x = _as_number(flowsheet.get(v.tag, v.prop))
            row[v.name] = "" if x is None else x
            if x is None:
                bad.append(v.name)
        if errors:
            row["status"], row["message"] = "failed", " | ".join(errors)
        elif moved:
            row["status"] = "failed"
            row["message"] = "the solver changed an input: " + "; ".join(moved)
        elif bad:
            row["status"], row["message"] = "failed", f"no numeric value for: {', '.join(bad)}"
        else:
            row["status"], row["message"] = "ok", ""
    except Exception as e:  # a .NET exception from DWSIM, a bad tag, anything: log it, move on
        row["status"], row["message"] = "failed", f"{type(e).__name__}: {e}"
    row["seconds"] = round(time.perf_counter() - t0, 3)
    return row


def run_cases(
    flowsheet,
    cases: Iterable[Mapping[str, float]],
    inputs: Sequence[Variable],
    outputs: Sequence[Variable],
    csv_path: str | Path,
    reload_each_run: bool = True,
    first_run: int = 0,
) -> int:
    """Run every case and append one row each to csv_path. Returns how many failed.

    With reload_each_run the flowsheet is reopened from its file before every case, so one run
    can't leave state (a diverged recycle, a changed guess) behind for the next. It is slower.
    """
    failed = 0
    with RunLog(Path(csv_path), inputs, outputs) as log:
        for i, case in enumerate(cases, start=first_run):
            row = None
            if reload_each_run and i > first_run:
                try:
                    flowsheet.reload()
                except Exception as e:
                    row = {v.name: case[v.name] for v in inputs}
                    row.update(
                        started_utc=datetime.now(UTC).isoformat(timespec="seconds"),
                        seconds=0,
                        status="failed",
                        message=f"reload failed: {type(e).__name__}: {e}",
                    )
            if row is None:
                row = run_case(flowsheet, case, inputs, outputs)
            row["run"] = i
            log.write(row)
            failed += row["status"] != "ok"
    return failed


def next_run_number(csv_path: str | Path) -> int:
    """One more than the highest run number already in a log, or 0 for a new log."""
    path = Path(csv_path)
    if not path.exists() or path.stat().st_size == 0:
        return 0
    with path.open(newline="", encoding="utf-8") as f:
        runs = [int(r["run"]) for r in csv.DictReader(f) if r.get("run", "").isdigit()]
    return max(runs) + 1 if runs else 0


def _cmd_props(args) -> None:
    fs = Flowsheet(args.flowsheet)
    if args.tag is None:
        print("\n".join(fs.tags()))
        return
    for p in fs.properties(args.tag, writable_only=args.writable):
        print(f"{p}\t{fs.unit(args.tag, p)}\t{fs.get(args.tag, p)}")


def _cmd_run(args) -> None:
    from teg.config import load_study
    from teg.sampling import latin_hypercube

    study = load_study(args.config)
    path = args.flowsheet or study.flowsheet
    if path is None:
        raise SystemExit("give a flowsheet, here or as `flowsheet = ...` in the config")
    cases = latin_hypercube(study.inputs, args.n, seed=args.seed)
    out = Path(args.out).resolve()
    first = next_run_number(out)
    fs = Flowsheet(path)
    failed = run_cases(
        fs,
        cases.to_dict("records"),
        study.inputs,
        study.outputs,
        out,
        reload_each_run=not args.keep_state,
        first_run=first,
    )
    print(f"{args.n} runs, {failed} failed, logged to {out}")


def main(argv: Sequence[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m teg.dwsim_runner")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("props", help="list object tags, or one object's property IDs")
    p.add_argument("flowsheet")
    p.add_argument("tag", nargs="?")
    p.add_argument("--writable", action="store_true", help="only properties you can set")
    p.set_defaults(func=_cmd_props)

    r = sub.add_parser("run", help="run a Latin hypercube design from a study config")
    r.add_argument("config")
    r.add_argument("-n", type=int, required=True, help="number of runs")
    r.add_argument("--seed", type=int, required=True)
    r.add_argument("--out", required=True, help="CSV file to append to")
    r.add_argument("--flowsheet", help="overrides `flowsheet` in the config")
    r.add_argument("--keep-state", action="store_true", help="don't reopen the file between runs")
    r.set_defaults(func=_cmd_run)

    args = ap.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
