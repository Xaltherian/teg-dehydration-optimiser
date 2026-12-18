import matplotlib

matplotlib.use("Agg")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from teg import plots  # noqa: E402


def test_helpers_draw_without_error():
    rng = np.random.default_rng(0)
    df = pd.DataFrame(rng.random((20, 3)), columns=["x", "y", "z"])
    df["status"] = ["ok"] * 18 + ["failed"] * 2
    for fig in (
        plots.design_pairs(df, ["x", "y", "z"]),
        plots.design_pairs(df[["x", "y"]], df[["x", "y"]].columns),
        plots.run_status(df),
        plots.response(df, "x", "y"),
        plots.response(df, "x", "y", color="z"),
        plots.parity(df["x"], df["y"], "x"),
    ):
        assert fig.axes
        matplotlib.pyplot.close(fig)
