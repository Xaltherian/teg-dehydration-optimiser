"""Runner tests.

The first group uses a stand-in flowsheet, so it runs anywhere (including CI). The second
group drives the real DWSIM on one of DWSIM's own sample files, Cavett's Problem, and skips
when DWSIM isn't installed. Neither uses a TEG flowsheet.
"""

import csv

import pytest

from teg.config import Variable
from teg.dwsim_runner import find_dwsim, run_case, run_cases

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
        # DWSIM returns an empty string for a property ID it doesn't know.
        return 2 * self.x if (tag, prop) == ("S2", "P_OUT") else ""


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

    # A second batch appends under the same header.
    run_cases(fs, [{"a": 5.0}], [A], [OUT], log, first_run=3)
    assert [r["run"] for r in _rows(log)] == ["0", "1", "2", "3"]


def test_run_cases_refuses_a_log_with_other_columns(tmp_path):
    log = tmp_path / "runs.csv"
    log.write_text("something,else\n")
    with pytest.raises(ValueError, match="other columns"):
        run_cases(FakeFlowsheet(), [{"a": 1.0}], [A], [OUT], log)


needs_dwsim = pytest.mark.skipif(find_dwsim() is None, reason="DWSIM is not installed")
SAMPLE = "Cavett's Problem.dwxmz"
FEED_T = Variable("feed_T", "1", "PROP_MS_0", "K")  # stream "1" is Cavett's feed
OUT_T = Variable("s4_T", "4", "PROP_MS_0", "K")
OUT_FLOW = Variable("s4_mass_flow", "4", "PROP_MS_2", "kg/s")


@pytest.fixture(scope="module")
def cavett():
    from teg.dwsim_runner import Flowsheet

    return Flowsheet(find_dwsim() / "samples" / SAMPLE)


@pytest.mark.dwsim
@needs_dwsim
def test_dwsim_sample_lists_and_reads(cavett):
    assert {"1", "4"} <= set(cavett.tags())
    assert "PROP_MS_0" in cavett.properties("1", writable_only=True)
    assert cavett.unit("1", "PROP_MS_0") == "K"
    assert cavett.solve() == []
    assert float(cavett.get("4", "PROP_MS_0")) > 0


@pytest.mark.dwsim
@needs_dwsim
def test_dwsim_sample_batch(cavett, tmp_path):
    log = tmp_path / "runs.csv"
    cases = [{"feed_T": 300.0}, {"feed_T": -5.0}, {"feed_T": 320.0}]
    failed = run_cases(cavett, cases, [FEED_T], [OUT_T, OUT_FLOW], log)
    rows = _rows(log)
    assert failed == 1
    assert [r["status"] for r in rows] == ["ok", "failed", "ok"]
    # A negative temperature can't flash; DWSIM's own message is kept.
    assert "Flash" in rows[1]["message"]
    for r in (rows[0], rows[2]):
        assert float(r["s4_T"]) > 0 and float(r["s4_mass_flow"]) > 0
    # The input really reached the solver: a different feed gives a different result.
    assert rows[0]["s4_T"] != rows[2]["s4_T"]

    # A property ID DWSIM doesn't know is caught, not logged as a blank success.
    bad = run_case(cavett, {"feed_T": 300.0}, [FEED_T], [Variable("x", "4", "PROP_XX_99")])
    assert bad["status"] == "failed"
