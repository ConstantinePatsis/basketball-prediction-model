"""Pinnacle NBA player-prop prices at bet time (6h before tip, or when first posted) for every line/handicap."""
import glob, json, os
import numpy as np, pandas as pd
O = "/home/claude/odds/"
mm = {str(x["marketId"]): x for x in json.load(open(O + "markets_basketball.json"))}
fx = pd.read_parquet(O + "nba_fixtures.parquet").set_index("fixtureId")
STAT = {"playertotals-points": "pts", "playertotals-rebounds": "reb", "playertotals-assists": "ast", "playertotals-3pointers": "fg3m",
        "playertotals-ptsreb": "pr", "playertotals-ptsass": "pa", "playertotals-ptsassreb": "pra", "playertotals-assreb": "ra"}
def price_at(h, t):
    ok = [x for x in h if pd.Timestamp(x["createdAt"]) <= t]
    return ok[-1]["price"] if ok and ok[-1].get("active", True) else np.nan
rows = []
for p in glob.glob(O + "nba_hist/*.json"):
    f = os.path.basename(p)[:-5]
    if f not in fx.index: continue
    mk = json.load(open(p))["bookmakers"].get("pinnacle", {}).get("markets", {})
    tip = fx.loc[f, "startTime"]; bt = tip - pd.Timedelta(hours=6)
    for m, v in mk.items():
        d = mm.get(m, {}); st = STAT.get(d.get("marketType"))
        if not st: continue
        oi, ui = str(d["outcomes"][0]["outcomeId"]), str(d["outcomes"][1]["outcomeId"])
        ov, un = v["outcomes"].get(oi, {}).get("players", {}), v["outcomes"].get(ui, {}).get("players", {})
        for pid in set(ov) & set(un):
            oh, uh = ov[pid], un[pid]
            first = max(pd.Timestamp(oh[0]["createdAt"]), pd.Timestamp(uh[0]["createdAt"]))
            t = bt if first <= bt else first
            if t >= tip: continue
            o, u = price_at(oh, t), price_at(uh, t)
            if np.isnan(o) or np.isnan(u): continue
            rows.append({"fixtureId": f, "player_oid": pid, "stat": st, "line": d["handicap"], "pin_over": o, "pin_under": u})
P = pd.DataFrame(rows)
P["pin_p_over"] = (1 / P.pin_over) / (1 / P.pin_over + 1 / P.pin_under)
P.to_parquet("/home/claude/nba/pinnacle_lines.parquet", index=False)
print(len(P), "Pinnacle lines;", P.fixtureId.nunique(), "games;", P.stat.value_counts().to_dict())
print("avg Pinnacle margin:", round(float((1 / P.pin_over + 1 / P.pin_under - 1).mean()), 4))
