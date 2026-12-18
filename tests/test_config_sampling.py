import numpy as np
import pytest

from teg.config import ConfigError, load_study
from teg.sampling import latin_hypercube

# Made-up names and ranges, only to exercise the code.
STUDY = """
flowsheet = "model.dwxmz"

[inputs.a]
tag = "S1"
property = "PROP_A"
low = 1.0
high = 3.0

[inputs.b]
tag = "S2"
property = "PROP_B"
unit = "K"
low = -5.0
high = 5.0

[outputs.c]
tag = "S3"
property = "PROP_C"
"""


def _write(tmp_path, text):
    p = tmp_path / "study.toml"
    p.write_text(text)
    return p


def test_load_study(tmp_path):
    study = load_study(_write(tmp_path, STUDY))
    assert study.flowsheet == (tmp_path / "model.dwxmz").resolve()
    assert [v.name for v in study.inputs] == ["a", "b"]
    assert study.inputs[1].unit == "K"
    assert (study.inputs[0].low, study.inputs[0].high) == (1.0, 3.0)
    assert [(v.name, v.tag, v.prop) for v in study.outputs] == [("c", "S3", "PROP_C")]


@pytest.mark.parametrize(
    "bad, message",
    [
        (STUDY.replace("high = 3.0", "high = 1.0"), "low must be below high"),
        (STUDY.replace('tag = "S1"\n', ""), "missing 'tag'"),
        (STUDY.replace("[outputs.c]", "[inputs.c]"), "missing 'low'"),
        (STUDY.split("[outputs.c]")[0], "no \\[outputs"),
        (STUDY.replace("[outputs.c]", "[outputs.a]"), "names used twice"),
        (STUDY.replace("[outputs.c]", "[outputs.status]"), "used by the run log"),
    ],
)
def test_load_study_rejects(tmp_path, bad, message):
    with pytest.raises(ConfigError, match=message):
        load_study(_write(tmp_path, bad))


def test_latin_hypercube_stays_in_range_and_stratifies(tmp_path):
    study = load_study(_write(tmp_path, STUDY))
    n = 40
    cases = latin_hypercube(study.inputs, n, seed=1)
    assert list(cases.columns) == ["a", "b"]
    assert len(cases) == n
    for v in study.inputs:
        col = cases[v.name].to_numpy()
        assert col.min() >= v.low and col.max() <= v.high
        # One point in each of the n equal slices of the range: what makes it a Latin hypercube.
        bins = np.floor((col - v.low) / (v.high - v.low) * n).astype(int)
        assert sorted(bins) == list(range(n))


def test_latin_hypercube_repeats_with_a_seed(tmp_path):
    study = load_study(_write(tmp_path, STUDY))
    a = latin_hypercube(study.inputs, 10, seed=7)
    b = latin_hypercube(study.inputs, 10, seed=7)
    assert a.equals(b)
