"""research/stock_copy_lab: the forward rule for our copy filters (2026-11-24)."""

def test_the_stock_copy_forward_rule_reads_copied_against_skipped_shorts():
    """research/stock_copy_lab.forward (2026-11-24): only shorts first seen from FORWARD_FROM, verdict only at FORWARD_N each."""
    import numpy as np
    import pandas as pd
    from research import stock_copy_lab as lab

    def legs(n, mean, copied, day="2026-11-26", side="short"):
        return pd.DataFrame({"side": side, "day": day, "copied": copied, "xb_24h": mean + np.where(np.arange(n) % 2, 1.0, -1.0)})
    old = legs(50, 9.0, True, day="2026-11-20")                                                   # before the rule: never counted
    f = lab.forward(pd.concat([old, legs(10, 2.0, True), legs(40, 0.0, False), legs(40, 5.0, True, side="long")]))
    assert f["copied"]["n"] == 10 and f["skipped"]["n"] == 40 and f["verdict"].startswith("measuring")
    f = lab.forward(pd.concat([old, legs(30, 2.0, True), legs(30, 0.0, False)]))
    assert f["verdict"].startswith("adds") and f["t"] >= 2
    assert lab.forward(pd.concat([legs(30, -0.5, True), legs(30, 0.5, False)]))["verdict"].startswith("does not")
    assert lab.forward(pd.concat([legs(30, 0.2, True), legs(30, 0.0, False)]))["verdict"].startswith("unclear")
    assert lab.forward(pd.concat([legs(60, 0.2, True), legs(60, 0.0, False)]))["verdict"].startswith("does not")
