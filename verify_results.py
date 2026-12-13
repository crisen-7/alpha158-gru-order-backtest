"""Audit reported wealth ratios without a portfolio engine or private holdings."""

import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def rows(name):
    with (ROOT / "results" / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def check(ok, detail):
    if not ok:
        raise ValueError(f"Inconsistent result: {detail}")


def main():
    signals = rows("published_factor_metrics")
    fixed = rows("published_fixed_holdings_5d")
    top = rows("published_top_percent_backtests")
    pools = {"all_a", "small_tenth"}
    check(len(signals) == 2 and {r["pool"] for r in signals} == pools, "signal pools")
    check(len(fixed) == 6 and {(x["pool"], int(x["target_holdings"])) for x in fixed}
          == {(p, n) for p in pools for n in (5, 10, 20)}, "fixed combinations")
    check(len(top) == 6 and {(int(x["target_rank_top_pct"]), int(x["rebalance_sessions"])) for x in top}
          == {(k, d) for k in (5, 10) for d in (1, 5, 10)}, "percentage combinations")
    check(all(x["pool"] == "all_a" for x in top), "percentage pool")
    check(all(int(x["rebalance_sessions"]) == 5 for x in fixed), "rebalance")

    for signal in signals:
        p = signal["pool"]
        runs = [x for x in fixed + top if x["pool"] == p]
        # Both inputs are printed to 3 decimals. Bound the implied benchmark
        # instead of dividing rounded numbers and requiring exact equality.
        bounds = []
        for x in runs:
            nav, ratio = float(x["ending_nav"]), float(x["relative_pool_wealth"])
            check(-100 <= float(x["max_drawdown_pct"]) <= 0 and min(nav, ratio) > 0.0005, x)
            bounds.append(((nav - 0.0005) / (ratio + 0.0005), (nav + 0.0005) / (ratio - 0.0005)))
        low, high = max(b[0] for b in bounds), min(b[1] for b in bounds)
        check(low <= high, f"{p} has no common benchmark within rounding tolerance")
        r = next(x for x in runs if x.get("target_holdings") == "20")
        print(f"{p}: Rank IC {signal['rank_ic']}, net NAV {r['ending_nav']}, "
              f"implied benchmark [{low:.4f}, {high:.4f}], relative wealth {r['relative_pool_wealth']}")
    for r in top:
        if r["rebalance_sessions"] == "5":
            print(f"all_a top {r['target_rank_top_pct']}%: mean holdings {r['mean_holdings']}, "
                  f"relative wealth {r['relative_pool_wealth']}, drawdown {r['max_drawdown_pct']}%")


if __name__ == "__main__":
    main()
