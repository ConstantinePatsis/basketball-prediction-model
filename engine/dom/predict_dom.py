"""Live picks for EuroLeague clubs' domestic games (Greek league, Spain ACB, Italy Serie A).

  python3 predict_dom.py /home/claude/odds/dom_live_today.json     # odds-by-tournaments fixtures (304, 264, 262)
Writes /home/claude/runner/dom_scored_<YYYYMMDD>.csv. Availability: played in one of the team's last 3 domestic games,
minus players ruled OUT on the latest EuroLeague injury report. Model alone (no blend): it beats Stoiximan's prices here.
"""
import glob
import json
import os
import re
import sqlite3
import subprocess
import sys
import unicodedata

import numpy as np
import pandas as pd

sys.path.insert(0, "/home/claude/dom")
import dom_engine as E  # noqa: E402
import teams_dom as T  # noqa: E402

N = "/home/claude/dom/"
RUN = "/home/claude/runner/"
ODDS = "/home/claude/odds/"
STAT = {"playertotals-points": "pts", "playertotals-rebounds": "reb", "playertotals-assists": "ast",
        "playertotals-3pointers": "fg3m", "playertotals-ptsreb": "pr", "playertotals-ptsass": "pa",
        "playertotals-ptsassreb": "pra", "playertotals-assreb": "ra"}


def main_lines(fixtures):
    mm = {str(x["marketId"]): x for x in json.load(open(ODDS + "markets_basketball.json"))}
    rows = []
    for fx in fixtures:
        for m, v in fx.get("bookmakerOdds", {}).get("stoiximan", {}).get("markets", {}).items():
            d = mm.get(m, {})
            if d.get("period", "result") != "result":   # full-game markets only (Stoiximan also lists 1st-quarter props)
                continue
            st = STAT.get(d.get("marketType"))
            if not st:
                continue
            oi, ui = str(d["outcomes"][0]["outcomeId"]), str(d["outcomes"][1]["outcomeId"])
            ov, un = v["outcomes"].get(oi, {}).get("players", {}), v["outcomes"].get(ui, {}).get("players", {})
            for pid in set(ov) & set(un):
                o, u = ov[pid], un[pid]
                if o.get("active") and u.get("active") and o.get("playerName"):
                    rows.append({"fixtureId": fx["fixtureId"], "player_oid": pid, "player_name": o["playerName"], "stat": st,
                                 "line": d["handicap"], "over_odds": o["price"], "under_odds": u["price"]})
    L = pd.DataFrame(rows)
    if L.empty:
        return L
    L["gap"] = (L.over_odds - L.under_odds).abs()
    return L.sort_values("gap").groupby(["fixtureId", "player_name", "stat"]).head(1).drop(columns="gap")


def toks(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper()
    return [w for w in re.sub(r"[^A-Z ]", " ", s).split() if w not in ("JR", "SR", "II", "III", "IV")]


GR = dict(zip("ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩΆΈΉΊΌΎΏΪΫ", ["A", "V", "G", "D", "E", "Z", "I", "TH", "I", "K", "L", "M", "N", "X", "O", "P", "R", "S", "T", "I", "F", "CH", "PS", "O",
                                                         "A", "E", "I", "I", "O", "I", "O", "I", "I"]))
DIGRAPH = [("ΟΥ", "OU"), ("ΑΙ", "E"), ("ΕΙ", "I"), ("ΟΙ", "I"), ("ΜΠ", "B"), ("ΝΤ", "D"), ("ΓΚ", "G"), ("ΤΣ", "TS"), ("ΤΖ", "J")]


def latin(s):
    s = str(s).upper()
    if not any("\u0370" <= ch <= "\u03ff" for ch in s):
        return s
    for a, b in DIGRAPH:
        s = s.replace(a, b)
    return "".join(GR.get(ch, ch) for ch in s)


def match(name, cands):
    """Stoiximan 'Surname, First' vs our names ('First Surname', Latin or Greek letters)"""
    import difflib
    sur, _, first = str(name).partition(",")
    st, ft = toks(sur), toks(first)
    lc = [(a, toks(latin(n))) for a, n in cands]
    hits = [a for a, t in lc if st and " ".join(st) in " ".join(t)]
    if len(hits) > 1 and ft:
        hits = [a for a, t in lc if a in hits and t and t[0][:3] == ft[0][:3]]
    if len(hits) == 1:
        return hits[0]
    if hits or not st:
        return None
    # fuzzy: best surname similarity within this game's two rosters; must be clearly best
    sc = []
    for a, t in lc:
        if not t:
            continue
        s1 = max(difflib.SequenceMatcher(None, " ".join(st), w).ratio() for w in t + [" ".join(t[1:])])
        s2 = difflib.SequenceMatcher(None, ft[0], t[0]).ratio() if ft else 0.5
        sc.append((0.75 * s1 + 0.25 * s2, a))
    sc.sort(reverse=True)
    if sc and sc[0][0] >= 0.72 and (len(sc) == 1 or sc[0][0] - sc[1][0] >= 0.08):
        return sc[0][1]
    return None


def el_out():
    """players ruled OUT on the latest EuroLeague injury report (EuroLeague IDs)"""
    files = sorted(glob.glob(RUN + "injuries_round*.csv"), key=os.path.getmtime)
    if not files:
        return set()
    i = pd.read_csv(files[-1], dtype=str)
    return {"EL:" + p.strip() for p, s in zip(i.get("player_id", []), i.get("status", [])) if s == "OUT" and isinstance(p, str)}


def main(path):
    fixtures = json.load(open(path))
    pn = json.load(open(ODDS + "dom_participants.json")) if os.path.exists(ODDS + "dom_participants.json") else {}
    for f in fixtures:
        f.setdefault("participant1Name", pn.get(str(f.get("participant1Id"))))
        f.setdefault("participant2Name", pn.get(str(f.get("participant2Id"))))
    for f in fixtures:   # EuroLeague clubs' games were backtested; other teams' games are a trial since Stoiximan began pricing them (Dec 2026)
        f["scope"] = "el_club" if (T.is_el_club(f.get("participant1Name")) or T.is_el_club(f.get("participant2Name"))) else "trial"
    L = main_lines(fixtures)
    if L.empty:
        print("no domestic player props posted yet")
        return None
    con = sqlite3.connect(N + "dom.db")
    teams = pd.read_sql("SELECT DISTINCT home FROM games WHERE season = 2026", con).home.tolist()
    box = pd.read_sql("SELECT b.athlete_id, b.team, b.player, b.min, g.date FROM box b JOIN games g USING(event_id) WHERE g.season >= 2026", con)
    out_ids = el_out()
    fut, meta = [], {}
    for f in fixtures:
        if f["fixtureId"] not in set(L.fixtureId):
            continue
        lg = T.TOURNAMENT[f["tournamentId"]]
        h, a = T.dom_team(f["participant1Name"], lg, teams), T.dom_team(f["participant2Name"], lg, teams)
        if not (h and a):
            print("could not map", f["participant1Name"], f["participant2Name"])
            continue
        ev, tip = "LIVE:" + f["fixtureId"], pd.Timestamp(f["startTime"])
        meta[f["fixtureId"]] = {"event_id": ev, "tip": tip, "home": h, "away": a, "league": lg, "scope": f["scope"]}
        for team, opp, home in ((h, a, 1), (a, h, 0)):
            dates = box[box.team == team].date.drop_duplicates().sort_values().tail(3)
            ids = box[(box.team == team) & box.date.isin(dates) & (box["min"] > 0)].drop_duplicates("athlete_id")
            for aid, name in zip(ids.athlete_id, ids.player):
                if aid in out_ids:
                    continue
                fut.append({"event_id": ev, "team": team, "athlete_id": aid, "player": name, "date": tip.strftime("%Y-%m-%d"),
                            "season": 2026, "season_type": 2, "home": h, "away": a, "neutral": 0, "is_home": home, "opp": opp,
                            "playoff": 0, "dnp": 0})
    if not fut:
        return None
    pd.DataFrame(fut).to_parquet(N + "future_rows.parquet", index=False)
    env = dict(os.environ, MIN_SEASON="2025", NBA_FUTURE=N + "future_rows.parquet", NBA_OUT=N + "dom_dataset_live.parquet")
    subprocess.run([sys.executable, N + "build_dom.py"], env=env, check=True)
    d = pd.read_parquet(N + "dom_dataset_live.parquet")
    d = d[d.event_id.astype(str).str.startswith("LIVE:") & d["min"].isna()].reset_index(drop=True)
    eln = pd.read_sql("SELECT DISTINCT Player_ID, Player FROM el_box", sqlite3.connect("/home/claude/basketball.db"))
    eln = {"EL:" + str(p).strip(): " ".join(reversed([x.strip() for x in str(n).split(",")])) for p, n in zip(eln.Player_ID, eln.Player)}
    d["player"] = [eln.get(a, p) for a, p in zip(d.athlete_id, d.player)]
    d = E.add_predictions(d)
    rng = np.random.default_rng(11)
    rows = []
    for f, lines in L.groupby("fixtureId"):
        if f not in meta:
            continue
        g = meta[f]
        gd = d[d.event_id == g["event_id"]].reset_index(drop=True)
        cands = list(zip(gd.athlete_id, gd.player))
        lines = lines.assign(athlete_id=[match(n, cands) for n in lines.player_name]).dropna(subset=["athlete_id"])
        if lines.empty:
            continue
        gd = gd[gd.athlete_id.isin(lines.athlete_id)].reset_index(drop=True)
        sims = E.simulate(gd, N=8000, rng=rng)
        idx = {x: i for i, x in enumerate(gd.athlete_id)}
        for r in lines.itertuples():
            i = idx[r.athlete_id]
            x = gd.iloc[i]
            p = E.p_over(sims, r.stat, i, r.line)
            bp = (1 / r.over_odds) / (1 / r.over_odds + 1 / r.under_odds)
            eo, eu = p - bp, (1 - p) - (1 - bp)
            flag = ("OVER" if eo > eu else "UNDER") if max(eo, eu) >= 0.05 else ""
            rows.append({"date": g["tip"].strftime("%Y-%m-%d"), "tipoff": g["tip"].isoformat(), "event_id": g["event_id"], "fixtureId": f,
                         "league": g["league"], "scope": g["scope"], "game": f"{g['home'].split(':', 1)[1]} vs {g['away'].split(':', 1)[1]}",
                         "home": g["home"], "away": g["away"], "athlete_id": r.athlete_id, "player": x.player, "book_name": r.player_name,
                         "player_oid": r.player_oid, "team": x.team, "opp": x.opp, "stat": r.stat, "line": r.line,
                         "over_odds": r.over_odds, "under_odds": r.under_odds, "book": "Stoiximan",
                         "book_P_over_novig": round(bp, 4), "model_P_over": round(p, 4), "model_mean": round(float(sims[r.stat][i].mean()), 2),
                         "expected_minutes": round(float(x.m_median), 1), "min_low": round(float(x.m_q10), 1), "min_high": round(float(x.m_q90), 1),
                         "edge_over": round(eo, 4), "edge_under": round(eu, 4), "flag": flag, "status": "AVAILABLE", "caution": "",
                         "tags": "", "missing_min": round(float(x.missing_min), 1),
                         "days_since_el": x.days_since_el, "el_last_min": x.el_last_min})
    S = pd.DataFrame(rows)
    stamp = min(m["tip"] for m in meta.values()).strftime("%Y%m%d")
    S.to_csv(RUN + f"dom_scored_{stamp}.csv", index=False)
    print(f"{len(S)} domestic lines scored, {int((S.flag != '').sum())} flagged ->", RUN + f"dom_scored_{stamp}.csv")
    return RUN + f"dom_scored_{stamp}.csv"


if __name__ == "__main__":
    main(sys.argv[1])
