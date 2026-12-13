"""Audit reported wealth ratios and execution comparisons from public aggregates."""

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


def verify_execution(bootstrap=False):
    """Reconcile normalized sessions, benchmarks and paired differences."""
    from math import isclose, fsum

    def same(x, y, label, tol=0.000001):
        check(isclose(float(x), float(y), abs_tol=tol, rel_tol=0), label)

    methods = rows("execution_methods")
    days = rows("execution_daily")
    pairs = rows("execution_pairs")
    slices = rows("execution_slices")
    names = {r["method"] for r in methods}
    check(len(methods) == len(names) == 10 and sum(r["group"] == "main" for r in methods) == 7,
          "method groups")
    check([int(d["session"]) for d in days] == list(range(1, 472)), "trading calendar")
    years = [d["year"] for d in days]
    check(set(years) == {"2025", "2026"} and years == sorted(years), "year order")
    weights = [float(d["base_weight"]) for d in days]
    same(fsum(weights), 1, "base weights")
    check(min(weights) >= 0 and sum(w > 0 for w in weights) == 334, "active sessions")
    total = float(methods[0]["notional_cny"])
    same(total, 161082034.26, "single-counted notional")
    # Each entry is a contribution in bp of the *entire* sample's notional.
    series = {m: [float(d[m]) for d in days] for m in names}
    series["ledger"] = [0.0] * len(days)
    bp = {m: fsum(v) for m, v in series.items()}
    for r in methods:
        m = r["method"]
        same(r["notional_cny"], total, m)
        check(int(r["orders"]) == 1196 and 0 <= int(r["completed"]) <= 1196, m)
        check(0 <= float(r["fill_pct"]) <= 100, m)
        check(all(w > 0 or x == 0 for w, x in zip(weights, series[m])), m)
        same(r["vs_ledger_bp"], bp[m], m)
        same(r["vs_vwap240_bp"], bp[m] - bp["VWAP240"], m)
        same(r["vs_ledger_cny"], bp[m] * total / 1e4, m, 0.01)
        for year in ("2025", "2026"):
            num = fsum(x for x, y in zip(series[m], years) if y == year)
            den = fsum(w for w, y in zip(weights, years) if y == year)
            same(r[f"y{year}_bp"], num / den, (m, year))

    lookup = {(r["model"], r["bench"]): r for r in pairs}
    check(len(lookup) == len(pairs) == 18, "unique method pairs")
    for (m, b), r in lookup.items():
        same(r["bp"], bp[m] - bp[b], (m, b))
        same(r["gain"], (bp[m] - bp[b]) * total / 1e4, (m, b), 0.01)
        check(float(r["lo"]) <= float(r["hi"]) and 0 <= float(r["win"]) <= 1, (m, b))
    groups = {(r["segment"], r["bench"]): r for r in slices}
    check(len(groups) == len(slices) == 12, "sensitivity slices")
    for r in slices:
        check(r["model"] == "VolumeAlpha" and 0 < int(r["n"]) <= 1196, r["segment"])
        same(r["bp"], 1e4 * float(r["gain"]) / float(r["base"]), r["segment"])
    for b in ("ledger", "VWAP240"):
        main = lookup["VolumeAlpha", b]
        for partition in (("2025", "2026"), ("buy", "sell")):
            part = [groups[seg, b] for seg in partition]
            check(sum(int(r["n"]) for r in part) == 1196, partition)
            same(fsum(float(r["base"]) for r in part), total, partition, 0.01)
            same(fsum(float(r["gain"]) for r in part), main["gain"], partition, 0.01)
    scenarios = rows("execution_scenarios")
    tests = {(r["mode"], r["metric"], r["bench"]) for r in scenarios}
    check(len(tests) == len(scenarios) == 19, "distinct scenario comparisons")
    for r in scenarios:
        label = (r["mode"], r["metric"], r["bench"])
        check(r["model"] == "VolumeAlpha" and int(r["n"]) == 1196, label)
        same(r["bp"], 1e4 * float(r["gain"]) / float(r["base"]), label)
        if label[:2] == ("fixed", "gain"):
            same(r["bp"], lookup["VolumeAlpha", r["bench"]]["bp"], label)
    print("10 methods, 1,196 common parents, 471 sessions, 18 pairs and 19 scenario comparisons checked.")
    for b in ("VWAP240", "Volume", "OPD", "TWAP", "ledger"):
        r = lookup["VolumeAlpha", b]
        print(f"VolumeAlpha vs {b}: {float(r['bp']):+.2f} bp, {float(r['gain']):+,.2f} CNY")
    if bootstrap:
        verify_intervals(series, weights, pairs)


def verify_intervals(series, weights, pairs):
    """Rebuild paired circular-block percentiles using only published daily totals."""
    import numpy as np

    n, block, draws = len(weights), 10, 10000
    rng = np.random.default_rng(940)
    # Reuse each draw across all methods. Include sessions with no execution.
    columns = [np.asarray(series[r["model"]]) - np.asarray(series[r["bench"]]) for r in pairs]
    daily = np.column_stack([weights, *columns])
    samples = []
    for _ in range(draws // 250):
        starts = rng.integers(n, size=(250, (n + block - 1) // block))
        ids = ((starts[:, :, None] + np.arange(block)) % n).reshape(250, -1)[:, :n]
        totals = np.stack([np.bincount(i, minlength=n) for i in ids]) @ daily
        totals = totals[totals[:, 0] > 0]
        samples.append(totals[:, 1:] / totals[:, :1])
    actual = np.quantile(np.vstack(samples), [0.025, 0.975], axis=0).T
    expected = np.array([[float(r["lo"]), float(r["hi"])] for r in pairs])
    np.testing.assert_allclose(actual, expected, atol=1e-6, rtol=0)
    print("All 18 paired 95% intervals reproduced with 10,000 circular block draws.")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bootstrap", action="store_true", help="Recompute paired intervals (requires NumPy).")
    args = parser.parse_args()
    main()
    verify_execution(args.bootstrap)
