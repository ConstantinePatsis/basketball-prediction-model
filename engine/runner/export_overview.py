"""Track-record summary for the partner overview page -> web/data/overview.json.
Everything comes from the timestamped paper logs (prices logged before tip-off, graded from official box scores)
and the backtest summaries. No picks or methods are exported here."""
import glob
import json
import os
from datetime import datetime, timezone

import numpy as np
import pandas as pd

RUN = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(RUN)
OUT = os.environ.get("SITE_DATA", os.path.join(os.path.dirname(BASE), "web", "data"))
STAKE = 10.0


def load(name):
    p = os.path.join(RUN, name)
    return pd.read_csv(p, low_memory=False) if os.path.exists(p) else pd.DataFrame()


def tip_utc(l, league):
    if league == "EuroLeague":
        return pd.to_datetime(l.tipoff, format="%b %d, %Y %H:%M", errors="coerce").dt.tz_localize("Europe/Madrid").dt.tz_convert("UTC")
    return pd.to_datetime(l.tipoff, utc=True, errors="coerce")


def league_stats(l, league):
    if l.empty:
        return None
    l = l[l.get("bet_side").isin(["OVER", "UNDER"])].copy()
    l["t"] = tip_utc(l, league)
    g = l[l.result.isin(["win", "loss"])].copy()
    if g.empty:
        return None
    g["profit"] = np.where(g.result == "win", STAKE * (g.bet_odds - 1), -STAKE)
    y = (g.actual > g.line).astype(float)
    c = pd.to_numeric(l.get("clv"), errors="coerce").dropna()
    return {
        "since": str(l.t.min().date()), "priced_picks": int(len(l)), "graded": int(len(g)),
        "games": int(l[[x for x in ("gamecode", "event_id", "game") if x in l][0]].nunique()),
        "win_pct": round(100 * float((g.result == "win").mean()), 1),
        "breakeven_pct": round(100 * float((1 / g.bet_odds).mean()), 1),
        "roi_pct": round(100 * float(g.profit.sum()) / (STAKE * len(g)), 1),
        "profit_eur": round(float(g.profit.sum()), 2),
        "brier_model": round(float(((g.model_P_over - y) ** 2).mean()), 4),
        "brier_book": round(float(((g.book_P_over_novig - y) ** 2).mean()), 4),
        "clv_n": int(len(c)), "clv_avg_pts": round(100 * float(c.mean()), 2) if len(c) else None,
        "clv_toward_pct": round(100 * float((c > 0).mean())) if len(c) else None,
        "clv_away_pct": round(100 * float((c < 0).mean())) if len(c) else None,
        "daily": g.groupby(g.t.dt.tz_convert("Europe/Athens").dt.date).profit.sum().round(2).to_dict(),
    }


def lines_priced():
    n = {"EuroLeague": 0, "NBA": 0, "NCAA": 0, "Domestic leagues": 0}
    for f in glob.glob(os.path.join(RUN, "*scored*.csv")):
        b = os.path.basename(f)
        k = "EuroLeague" if b.startswith("lines_scored") else "NBA" if b.startswith("nba_") else "NCAA" if b.startswith("ncaa_") else \
            "Domestic leagues" if b.startswith("dom_") else None
        if k:
            n[k] += sum(1 for _ in open(f)) - 1
    return n


def backtests():
    out = {}
    for k, p in (("NBA", "nba/nba_backtest_site.json"), ("NCAA", "ncaa/ncaa_backtest_site.json"), ("Domestic leagues", "dom/dom_backtest_site.json")):
        f = os.path.join(BASE, p)
        if os.path.exists(f):
            j = json.load(open(f))
            a = j.get("accuracy (Brier, lower=better)", {})
            out[k] = {"lines": j.get("lines graded"), "games": j.get("games"), "from": j.get("from"), "to": j.get("to"),
                      "brier_model": a.get("model"), "brier_book": a.get("Stoiximan at bet time")}
    f = os.path.join(BASE, "..", "web", "data", "backtest.json")
    if os.path.exists(f):
        j = json.load(open(f))
        a = j.get("accuracy (Brier, lower=better)", {})
        out["EuroLeague"] = {"lines": j.get("lines graded"), "games": j.get("games"),
                             "brier_model": next((v for k, v in a.items() if "model" in k.lower() and "blend" not in k.lower()), None),
                             "brier_book": next((v for k, v in a.items() if "stoix" in k.lower()), None)}
    return out


def main():
    leagues = {"EuroLeague": league_stats(load("paper_log.csv"), "EuroLeague"), "NBA": league_stats(load("nba_paper_log.csv"), "NBA"),
               "NCAA": league_stats(load("ncaa_paper_log.csv"), "NCAA"), "Domestic leagues": league_stats(load("dom_paper_log.csv"), "Domestic leagues")}
    leagues = {k: v for k, v in leagues.items() if v}
    daily = {}
    for v in leagues.values():
        for d, p in v.pop("daily").items():
            daily[str(d)] = daily.get(str(d), 0) + p
    cum, run = [], 0.0
    for d in sorted(daily):
        run += daily[d]
        cum.append({"date": d, "profit_eur": round(run, 2)})
    tot_g = sum(v["graded"] for v in leagues.values())
    tot_p = sum(v["profit_eur"] for v in leagues.values())
    clv = [(v["clv_n"], v["clv_avg_pts"], v["clv_toward_pct"], v["clv_away_pct"]) for v in leagues.values() if v["clv_n"]]
    n_clv = sum(c[0] for c in clv)
    data = {
        "generated": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "leagues": leagues, "lines_priced": lines_priced(), "backtests": backtests(), "cumulative": cum,
        "totals": {"graded": tot_g, "profit_eur": round(tot_p, 2), "roi_pct": round(100 * tot_p / (STAKE * tot_g), 1) if tot_g else None,
                   "priced_lines": sum(lines_priced().values()),
                   "clv_n": n_clv, "clv_avg_pts": round(sum(c[0] * c[1] for c in clv) / n_clv, 2) if n_clv else None,
                   "clv_toward_pct": round(sum(c[0] * c[2] for c in clv) / n_clv) if n_clv else None,
                   "clv_away_pct": round(sum(c[0] * c[3] for c in clv) / n_clv) if n_clv else None,
                   "since": min(v["since"] for v in leagues.values()) if leagues else None},
        "repo": "https://github.com/ConstantinePatsis/basketball-prediction-model",
    }
    os.makedirs(OUT, exist_ok=True)
    json.dump(data, open(os.path.join(OUT, "overview.json"), "w"), indent=1, default=str)
    print("overview written:", {k: (v["graded"], v["roi_pct"]) for k, v in leagues.items()})


if __name__ == "__main__":
    main()
