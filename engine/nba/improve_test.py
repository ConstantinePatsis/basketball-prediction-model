"""Out-of-time test of the three improvements on real Stoiximan lines.
Fit period: games before FIT_END. Test period: games after. Every tuned number is fitted on the fit period only.
  python3 improve_test.py nba_backtest_graded_v_mkt.csv
Methods (each gives P(over); a pick = the side with the bigger gap, gap >= 5 points vs Stoiximan's no-vig price):
  raw        model as is
  recal      model recalibrated on real lines:  logit p = a + b*logit(model)
  blend      logistic blend of model and Stoiximan
  blend+pin  blend of model, Stoiximan and Pinnacle (Pinnacle only where it has the same line)
  pin-agree  raw model picks, kept only when Pinnacle (same line) leans the same way vs Stoiximan
"""
import json
import sys

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

FIT_END = pd.Timestamp("2026-11-06", tz="UTC")
B = pd.read_csv(sys.argv[1], dtype={"player_oid": str, "event_id": str})
P = pd.read_parquet("/home/claude/nba/pinnacle_lines.parquet")
B = B.merge(P[["fixtureId", "player_oid", "stat", "line", "pin_p_over"]], on=["fixtureId", "player_oid", "stat", "line"], how="left")
B["t"] = pd.to_datetime(B.tipoff, utc=True)
lg = lambda p: np.log(np.clip(p, .01, .99) / (1 - np.clip(p, .01, .99)))
B["lm"], B["lb"] = lg(B.model_p_over), lg(B.book_p)
B["has_pin"] = B.pin_p_over.notna()
B["lp"] = np.where(B.has_pin, lg(B.pin_p_over.fillna(.5)), 0.0)
fit, test = B[B.t < FIT_END].copy(), B[B.t >= FIT_END].copy()
print(f"fit: {len(fit)} lines / {fit.event_id.nunique()} games; test: {len(test)} lines / {test.event_id.nunique()} games; "
      f"Pinnacle same-line coverage {B.has_pin.mean():.0%}")

m_recal = LogisticRegression(C=1e6).fit(fit[["lm"]], fit.over)
m_blend = LogisticRegression(C=1e6).fit(fit[["lm", "lb"]], fit.over)
fp = fit[fit.has_pin]
m_pin = LogisticRegression(C=1e6).fit(fp[["lm", "lb", "lp"]], fp.over)
coef = {"recal": m_recal.coef_[0].round(3).tolist(), "blend (model, stoiximan)": m_blend.coef_[0].round(3).tolist(),
        "blend+pin (model, stoiximan, pinnacle)": m_pin.coef_[0].round(3).tolist()}


def probs(d):
    out = {"raw": d.model_p_over.to_numpy(), "recal": m_recal.predict_proba(d[["lm"]])[:, 1],
           "blend": m_blend.predict_proba(d[["lm", "lb"]])[:, 1]}
    bp = out["blend"].copy()
    if d.has_pin.any():
        bp[d.has_pin.to_numpy()] = m_pin.predict_proba(d.loc[d.has_pin, ["lm", "lb", "lp"]])[:, 1]
    out["blend+pin"] = bp
    return out


def bets(d, p, min_edge=0.05):
    eo = p - d.book_p.to_numpy()
    side = np.where(eo > 0, "over", "under")
    x = d.assign(p=p, edge=np.abs(eo), side=side)
    x["odds"] = np.where(x.side == "over", x.over_bet, x.under_bet)
    x["won"] = np.where(x.side == "over", x.over == 1, x.over == 0)
    x["profit"] = np.where(x.won, x.odds - 1, -1.0)
    return x[x.edge >= min_edge]


def cboot(x, n=2000):
    r = np.random.default_rng(5)
    gs = [v.profit.to_numpy() for _, v in x.groupby("event_id")]
    m = [np.concatenate([gs[i] for i in r.integers(0, len(gs), len(gs))]).mean() for _ in range(n)]
    return [round(100 * float(np.percentile(m, 2.5)), 1), round(100 * float(np.percentile(m, 97.5)), 1)]


def summ(x):
    if len(x) < 20:
        return {"bets": int(len(x))}
    return {"bets": int(len(x)), "win %": round(100 * x.won.mean(), 1), "needed %": round(100 * float((1 / x.odds).mean()), 1),
            "ROI %": round(100 * x.profit.mean(), 1), "range": cboot(x)}


res = {"coefficients (fitted on fit period)": coef, "test period": {}}
pt = probs(test)
y = test.over.to_numpy()
res["test period"]["Brier"] = {k: round(float(np.mean((v - y) ** 2)), 4) for k, v in pt.items()} | \
    {"stoiximan": round(float(np.mean((test.book_p - y) ** 2)), 4)}
tp = test[test.has_pin]
res["test period"]["Brier on lines Pinnacle also prices"] = {
    "model": round(float(np.mean((tp.model_p_over - tp.over) ** 2)), 4), "stoiximan": round(float(np.mean((tp.book_p - tp.over) ** 2)), 4),
    "pinnacle": round(float(np.mean((tp.pin_p_over - tp.over) ** 2)), 4), "n": int(len(tp))}
for name, p in pt.items():
    b5 = bets(test, p)
    res["test period"][name] = {"gap 5+": summ(b5), "gap 10+": summ(b5[b5.edge >= .10]),
                                "top 10 per game": summ(b5.sort_values("edge", ascending=False).groupby("event_id").head(10)),
                                "top 10 per game, 1 line per player": summ(
                                    b5.sort_values("edge", ascending=False).groupby(["event_id", "player_oid"]).head(1)
                                    .groupby("event_id").head(10))}
raw = bets(test, pt["raw"])
agree = raw[raw.has_pin & (np.where(raw.side == "over", raw.pin_p_over - raw.book_p, raw.book_p - raw.pin_p_over) > 0)]
disagree = raw[raw.has_pin & (np.where(raw.side == "over", raw.pin_p_over - raw.book_p, raw.book_p - raw.pin_p_over) <= 0)]
res["test period"]["pin-agree (raw model, gap 5+)"] = {"Pinnacle agrees": summ(agree), "Pinnacle disagrees": summ(disagree),
                                                       "no Pinnacle line": summ(raw[~raw.has_pin])}
# the same split, fit period (in-sample for the fitted methods; for the raw model it's just another period)
pf = probs(fit)
res["fit period (in-sample)"] = {k: summ(bets(fit, v).sort_values("edge", ascending=False).groupby("event_id").head(10)) for k, v in pf.items()}
print(json.dumps(res, indent=1))
json.dump(res, open(sys.argv[1].replace(".csv", "_improve.json"), "w"), indent=1)
