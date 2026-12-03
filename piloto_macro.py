"""Exploratory paired walk-forward: technical SPY model plus one ALFRED series."""
import argparse
import json
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from alfred_disponibilidad import Archive

SYMBOLS = ("WALCL", "WTREGEN")
TECH = ["r5", "r20", "sma50"]
COST = .0015
FIRST_TEST_YEAR = 2019
PENALTY = .1


def market_rows(prices, horizon):
    dates = pd.to_datetime(prices["date"], format="%Y-%m-%d")
    if dates.isna().any() or dates.duplicated().any() or not dates.is_monotonic_increasing:
        raise ValueError("unsorted or duplicate session dates")
    close, op = (prices[k].astype(float) for k in ("close", "open"))
    if not (np.isfinite(close).all() and np.isfinite(op).all()
            and (close > 0).all() and (op > 0).all()):
        raise ValueError("invalid adjusted prices")
    result = pd.DataFrame({
        "session": dates, "exit": dates.shift(-horizon),
        "r5": close.pct_change(5), "r20": close.pct_change(20),
        "sma50": close / close.rolling(50).mean() - 1,
        "net": close.shift(-horizon) * (1 - COST) / (op.shift(-1) * (1 + COST)) - 1,
    }).dropna()
    return result.assign(y=(result.net > 0).astype(float))


def macro_feature(archive, session):
    latest = archive.at(session, max_age=12)
    if latest["status"] != "available":
        return np.nan
    from datetime import date
    target = date.fromisoformat(latest["observation_date"]) - timedelta(days=28)
    prior = archive.at(session, on_or_before=target)
    if prior["status"] != "available":
        return np.nan
    if (target - date.fromisoformat(prior["observation_date"])).days > 12:
        return np.nan
    a, b = float(latest["value"]), float(prior["value"])
    return a / b - 1 if a > 0 and b > 0 else np.nan


def fit_predict(train, test, cols):
    a, b = train[cols].to_numpy(), test[cols].to_numpy()
    mu, sigma = a.mean(axis=0), a.std(axis=0)
    sigma[sigma == 0] = 1.
    x = np.column_stack((np.ones(len(a)), (a - mu) / sigma))
    z = np.column_stack((np.ones(len(b)), (b - mu) / sigma))
    y = train.y.to_numpy()
    beta = np.zeros(x.shape[1])
    ridge = np.diag([0.] + [PENALTY] * len(cols))
    def logistic(t):
        return 1. / (1. + np.exp(-np.clip(t, -36, 36)))
    for _ in range(50):
        p = logistic(x @ beta)
        grad = x.T @ (p - y) / len(x) + ridge @ beta
        curvature = (x.T * (p * (1 - p))) @ x / len(x) + ridge
        step = np.linalg.solve(curvature, grad)
        beta -= step
        if np.max(np.abs(step)) < 1e-8:
            return logistic(z @ beta)
    raise ValueError("logistic fit did not converge")


def year_split(rows, year):
    boundary = pd.Timestamp(year=year, month=1, day=1)
    return rows[rows.exit < boundary], rows[rows.session.dt.year == year]


def evaluate(rows):
    paired = rows[np.isfinite(rows.macro)]
    folds = []
    for year in sorted(set(rows.session.dt.year)):
        if year < FIRST_TEST_YEAR:
            continue
        train, test = year_split(paired, year)
        if len(train) < 500 or len(test) < 20 or train.y.nunique() != 2:
            continue
        tech, macro = (fit_predict(train, test, features)
                       for features in (TECH, TECH + ["macro"]))
        scored = test.assign(pt=tech, pm=macro).copy()
        folds.append((int(year), len(train), scored))
    if not folds:
        raise ValueError("no eligible paired folds")
    groups = [((df.pm-df.y)**2-(df.pt-df.y)**2).to_numpy() for _, _, df in folds]
    rng = np.random.default_rng(20261203)
    boot = np.zeros(2000)
    n = sum(map(len, groups))
    for delta in groups:
        length = len(delta)
        block = min(40, length)
        chunks = (length + block - 1) // block
        ix = rng.integers(0, length-block+1, size=(len(boot), chunks, 1))
        sampled = delta[ix + np.arange(block)].reshape(len(boot), -1)[:, :length]
        boot += sampled.sum(axis=1) / n
    all_scored = pd.concat([df for _, _, df in folds])
    def metrics(df):
        if not len(df):
            return {"n": 0}
        bt = float(((df.pt-df.y)**2).mean())
        bm = float(((df.pm-df.y)**2).mean())
        return {"n": len(df), "brier_tech": bt, "brier_macro": bm,
                "delta": bm-bt, "positive_fraction": float(df.y.mean()),
                "mean_probability_tech": float(df.pt.mean()),
                "mean_probability_macro": float(df.pm.mean())}
    return {
        "eligible_technical_rows": len(rows),
        "eligible_paired_rows": len(paired),
        "paired_coverage": len(paired)/len(rows),
        "scored": metrics(all_scored),
        "delta_block_ci95_descriptive": np.quantile(boot, [.025,.975]).tolist(),
        "years": {str(y): dict(metrics(df), n_train=ntrain) for y,ntrain,df in folds},
        "regimes": {"above_sma50": metrics(all_scored[all_scored.sma50 >= 0]),
                    "below_sma50": metrics(all_scored[all_scored.sma50 < 0])},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prices", type=Path)
    parser.add_argument("archives", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    prices = pd.read_csv(args.prices)
    archives = {s: Archive(json.loads((args.archives/f"{s}.json").read_text())) for s in SYMBOLS}
    features = {s: {ts: macro_feature(arc, ts.date()) for ts in pd.to_datetime(prices.date)}
                for s, arc in archives.items()}
    horizons = {}
    for h in (10, 5, 20):
        rows = market_rows(prices, h)
        horizons[str(h)] = {s: evaluate(rows.assign(macro=rows.session.map(features[s]))) for s in SYMBOLS}
    args.output.write_text(json.dumps({
        "status": "exploratory_not_prospective", "market": "SPY_USD_adjusted",
        "primary_horizon": 10, "cost_per_side": COST,
        "delta_definition": "paired Brier(tech + macro) - Brier(tech); lower is better",
        "horizons": horizons,
    }, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
