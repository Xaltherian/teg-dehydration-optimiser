"""Runner tests.

The first group uses a stand-in flowsheet, so it runs anywhere (including CI). The second
group drives the real DWSIM on one of DWSIM's own sample files, Cavett's Problem, and skips
when DWSIM isn't installed. Neither uses a TEG flowsheet.
"""

import csv

import pytest

from teg.config import Variable
from teg.dwsim_runner import find_dwsim, next_run_number, run_case, run_cases

A = Variable("a", "S1", "P_IN")
OUT = Variable("y", "S2", "P_OUT")


class FakeFlowsheet:
    """Doubles its input; fails to solve when the input is negative."""

    def __init__(self):
        self.x = 0.0
        self.reloads = 0

    def reload(self):
        self.x = 0.0
        self.reloads += 1

    def set(self, tag, prop, value):
        if (tag, prop) != ("S1", "P_IN"):
            raise KeyError(f"{tag!r} has no property {prop!r}")
        self.x = value

    def solve(self):
        return ["did not converge"] if self.x < 0 else []

    def get(self, tag, prop):
        if (tag, prop) == ("S1", "P_IN"):
            return self.x
        # DWSIM returns an empty string for a property ID it doesn't know.
        return 2 * self.x if (tag, prop) == ("S2", "P_OUT") else ""


class OverwritingFlowsheet(FakeFlowsheet):
    """Like a stream with something upstream of it: solving replaces the value set."""

    def solve(self):
        self.x = 1.0
        return []


class BrokenReload(FakeFlowsheet):
    def reload(self):
        self.reloads += 1
        if self.reloads == 1:
            raise OSError("file locked")


def _rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def test_run_case_ok_and_failures():
    fs = FakeFlowsheet()
    ok = run_case(fs, {"a": 2.0}, [A], [OUT])
    assert ok["status"] == "ok" and ok["y"] == 4.0 and ok["message"] == ""

    no_converge = run_case(fs, {"a": -1.0}, [A], [OUT])
    assert no_converge["status"] == "failed" and "did not converge" in no_converge["message"]

    bad_output = run_case(fs, {"a": 1.0}, [A], [Variable("z", "S2", "TYPO")])
    assert bad_output["status"] == "failed" and "no numeric value for: z" in bad_output["message"]

    bad_input = run_case(fs, {"a": 1.0}, [Variable("a", "S9", "P_IN")], [OUT])
    assert bad_input["status"] == "failed" and "KeyError" in bad_input["message"]


def test_run_cases_logs_every_run(tmp_path):
    fs = FakeFlowsheet()
    log = tmp_path / "runs.csv"
    failed = run_cases(fs, [{"a": 1.0}, {"a": -1.0}, {"a": 3.0}], [A], [OUT], log)
    assert failed == 1
    assert fs.reloads == 2  # reopened before every run but the first
    rows = _rows(log)
    assert [r["run"] for r in rows] == ["0", "1", "2"]
    assert [r["status"] for r in rows] == ["ok", "failed", "ok"]
    assert rows[2]["y"] == "6.0"

    # A second batch appends under the same header and carries on the numbering.
    assert next_run_number(log) == 3
    run_cases(fs, [{"a": 5.0}], [A], [OUT], log, first_run=next_run_number(log))
    assert [r["run"] for r in _rows(log)] == ["0", "1", "2", "3"]


def test_input_changed_by_the_solver_is_a_failure():
    row = run_case(OverwritingFlowsheet(), {"a": 5.0}, [A], [OUT])
    assert row["status"] == "failed" and "the solver changed an input: a" in row["message"]


def test_a_failed_reload_is_logged_and_the_batch_goes_on(tmp_path):
    log = tmp_path / "runs.csv"
    failed = run_cases(BrokenReload(), [{"a": 1.0}, {"a": 2.0}, {"a": 3.0}], [A], [OUT], log)
    rows = _rows(log)
    assert failed == 1
    assert [r["status"] for r in rows] == ["ok", "failed", "ok"]
    assert rows[1]["message"].startswith("reload failed: OSError") and rows[1]["a"] == "2.0"
    assert rows[1]["started_utc"] and rows[1]["seconds"] == "0"


def test_run_log_refuses_clashing_names(tmp_path):
    with pytest.raises(ValueError, match="clash"):
        run_cases(
            FakeFlowsheet(),
            [{"status": 1.0}],
            [Variable("status", "S1", "P_IN")],
            [OUT],
            tmp_path / "x.csv",
        )


def test_next_run_number_for_a_new_log(tmp_path):
    assert next_run_number(tmp_path / "none.csv") == 0


def test_run_cases_refuses_a_log_with_other_columns(tmp_path):
    log = tmp_path / "runs.csv"
    log.write_text("something,else\n")
    with pytest.raises(ValueError, match="other columns"):
        run_cases(FakeFlowsheet(), [{"a": 1.0}], [A], [OUT], log)


needs_dwsim = pytest.mark.skipif(find_dwsim() is None, reason="DWSIM is not installed")
SAMPLE = "Cavett's Problem.dwxmz"
# In Cavett's Problem, stream "2" is the only feed (nothing flows into it) and streams "18"
# and "8" are the only products (they flow nowhere).
FEED_FLOW = Variable("feed_flow", "2", "PROP_MS_2", "kg/s")
FEED_T = Variable("feed_T", "2", "PROP_MS_0", "K")
OUT_18 = Variable("flow_18", "18", "PROP_MS_2", "kg/s")
OUT_8 = Variable("flow_8", "8", "PROP_MS_2", "kg/s")


@pytest.fixture(scope="module")
def cavett():
    from teg.dwsim_runner import Flowsheet

    return Flowsheet(find_dwsim() / "samples" / SAMPLE)


@pytest.mark.dwsim
@needs_dwsim
def test_dwsim_sample_lists_and_reads(cavett):
    cavett.reload()
    assert {"2", "8", "18"} <= set(cavett.tags())
    assert "PROP_MS_2" in cavett.properties("2", writable_only=True)
    assert cavett.unit("2", "PROP_MS_0") == "K"
    assert cavett.solve() == []
    assert float(cavett.get("18", "PROP_MS_2")) > 0


@pytest.mark.dwsim
@needs_dwsim
def test_dwsim_sample_batch(cavett, tmp_path):
    cavett.reload()
    feed = float(cavett.get("2", "PROP_MS_2"))
    log = tmp_path / "runs.csv"
    cases = [{"feed_flow": feed}, {"feed_flow": -feed}, {"feed_flow": 1.2 * feed}]
    failed = run_cases(cavett, cases, [FEED_FLOW], [OUT_18, OUT_8], log)
    rows = _rows(log)
    assert failed == 1
    assert [r["status"] for r in rows] == ["ok", "failed", "ok"]
    assert rows[1]["message"]  # DWSIM's own reason for the negative flow is kept

    for r in (rows[0], rows[2]):
        # Mass balance: what leaves is what came in. This only holds if the value we set is
        # the one DWSIM solved with.
        out = float(r["flow_18"]) + float(r["flow_8"])
        assert out == pytest.approx(float(r["feed_flow"]), rel=1e-3)
    assert float(rows[2]["flow_18"]) > 1.1 * float(rows[0]["flow_18"])


@pytest.mark.dwsim
@needs_dwsim
def test_dwsim_sample_failures(cavett):
    cavett.reload()
    # A negative temperature can't be flashed; DWSIM's message comes back in the row.
    frozen = run_case(cavett, {"feed_T": -5.0}, [FEED_T], [OUT_18])
    assert frozen["status"] == "failed" and "Flash" in frozen["message"]

    # A read-only property (density) can't be an input.
    cavett.reload()
    density = run_case(cavett, {"rho": 1.0}, [Variable("rho", "2", "PROP_MS_5")], [OUT_18])
    assert density["status"] == "failed" and "no writable property" in density["message"]

    # Stream "1" has a unit upstream, so the solve overwrites what was set.
    cavett.reload()
    flow_1 = float(cavett.get("1", "PROP_MS_2"))
    recalc = run_case(cavett, {"f1": 1.2 * flow_1}, [Variable("f1", "1", "PROP_MS_2")], [OUT_18])
    assert recalc["status"] == "failed" and "the solver changed an input" in recalc["message"]

    # A property ID DWSIM doesn't know is caught, not logged as a blank success.
    cavett.reload()
    bad = run_case(cavett, {"feed_T": 300.0}, [FEED_T], [Variable("x", "18", "PROP_XX_99")])
    assert bad["status"] == "failed" and "no numeric value" in bad["message"]
