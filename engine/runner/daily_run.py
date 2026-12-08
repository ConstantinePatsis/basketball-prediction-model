"""Autopilot for game days (run by GitHub Actions).

  python3 daily_run.py picks   # morning / pre-game: update data, read injuries, pull Stoiximan lines, run model, log picks
  python3 daily_run.py grade   # night: update EuroLeague box scores, grade the paper log
  python3 daily_run.py nba_picks / nba_grade   # the same for the NBA (ESPN data, top 10 per game)
Both end by exporting the website's JSON files.

Uses 1 OddsPapi request per 'picks' run (odds-by-tournaments), only on days with EuroLeague games.
Paper trading only.
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests

BASE = "/home/claude"
RUN = f"{BASE}/runner"
ODDS = f"{BASE}/odds"
STAT = {"playertotals-points": "pts", "playertotals-rebounds": "reb", "playertotals-assists": "ast",
        "playertotals-3pointers": "fg3m", "playertotals-ptsreb": "pr", "playertotals-ptsass": "pa",
        "playertotals-ptsassreb": "pra", "playertotals-assreb": "ra"}


def key():
    k = os.environ.get("ODDSPAPI_KEY")
    if not k and os.path.exists(f"{ODDS}/.oddspapi_key"):
        k = open(f"{ODDS}/.oddspapi_key").read().strip()
    if not k:
        sys.exit("ODDSPAPI_KEY not set")
    return k


def sh(cmd, cwd):
    print("$", " ".join(cmd), flush=True)
    r = subprocess.run(cmd, cwd=cwd)
    return r.returncode == 0


def main_lines(fixtures):
    """Stoiximan player-prop main lines (over/under odds closest together) for the given fixtures."""
    mm = {str(x["marketId"]): x for x in json.load(open(f"{ODDS}/markets_basketball.json"))}
    rows = []
    for fx in fixtures:
        mk = fx.get("bookmakerOdds", {}).get("stoiximan", {}).get("markets", {})
        for m, v in mk.items():
            d = mm.get(m, {})
            if d.get("period", "result") != "result":   # full-game markets only (Stoiximan also lists 1st-quarter props)
                continue
            st = STAT.get(d.get("marketType"))
            if not st:
                continue
            o_id, u_id = str(d["outcomes"][0]["outcomeId"]), str(d["outcomes"][1]["outcomeId"])
            ov = v["outcomes"].get(o_id, {}).get("players", {})
            un = v["outcomes"].get(u_id, {}).get("players", {})
            for pid in set(ov) & set(un):
                o, u = ov[pid], un[pid]
                if o.get("active") and u.get("active") and o.get("playerName"):
                    rows.append({"player": o["playerName"], "stat": st, "line": d["handicap"],
                                 "over_odds": o["price"], "under_odds": u["price"], "book": "Stoiximan"})
    if not rows:
        return pd.DataFrame()
    L = pd.DataFrame(rows)
    L["gap"] = (L.over_odds - L.under_odds).abs()
    return L.sort_values("gap").groupby(["player", "stat"]).head(1).drop(columns="gap")


def remember_players(fixtures, league):
    """fixture -> player name/ID list, so closing prices can be looked up after the game (closing.py)"""
    rows = []
    for fx in fixtures:
        for m, v in fx.get("bookmakerOdds", {}).get("stoiximan", {}).get("markets", {}).items():
            for o in v.get("outcomes", {}).values():
                for pid, x in o.get("players", {}).items():
                    if x.get("playerName"):
                        rows.append({"league": league, "fixtureId": fx["fixtureId"], "startTime": fx["startTime"],
                                     "player_name": x["playerName"], "player_oid": pid})
    if not rows:
        return
    f = f"{ODDS}/fixture_players.csv"
    new = pd.DataFrame(rows).drop_duplicates(["fixtureId", "player_oid"])
    if os.path.exists(f):
        new = pd.concat([pd.read_csv(f, dtype=str), new.astype(str)]).drop_duplicates(["fixtureId", "player_oid"])
    new.to_csv(f, index=False)


DOM = f"{BASE}/dom"
DOM_LIVE = os.path.exists(f"{DOM}/LIVE")     # EuroLeague clubs' domestic games (Greek league, ACB, Serie A)
DOM_T = (304, 264, 262)


def refresh_data(now):
    """full data refresh (all leagues) once per day; later runs only refresh odds, injuries and picks"""
    marker = f"{BASE}/dbs/.updated_{now.strftime('%Y%m%d')}"
    if not os.path.exists(marker):
        if sh([sys.executable, "update_data.py"], RUN):
            os.makedirs(os.path.dirname(marker), exist_ok=True)
            open(marker, "w").write(now.isoformat())
    else:
        print("Data already refreshed today; skipping the full update.", flush=True)


def has_props(f):
    mm = {str(x["marketId"]): x for x in json.load(open(f"{ODDS}/markets_basketball.json"))}
    return any(STAT.get(mm.get(m, {}).get("marketType")) and mm.get(m, {}).get("period", "result") == "result"
               for m in f.get("bookmakerOdds", {}).get("stoiximan", {}).get("markets", {}))


def picks():
    """EuroLeague + (if switched on) the EuroLeague clubs' domestic games: one OddsPapi request for all of them."""
    now = datetime.now(timezone.utc)
    ids = "138," + ",".join(map(str, DOM_T)) if DOM_LIVE else 138
    r = requests.get("https://api.oddspapi.io/v4/odds-by-tournaments",
                     params={"apiKey": key(), "tournamentIds": ids, "bookmaker": "stoiximan"}, timeout=120)
    r.raise_for_status()
    fx = [f for f in r.json() if now < pd.Timestamp(f["startTime"]) < now + timedelta(hours=30)]
    soon = [f for f in fx if f.get("tournamentId", 138) == 138]
    dom = [f for f in fx if f.get("tournamentId") in DOM_T and has_props(f)]
    print(f"{len(soon)} EuroLeague games and {len(dom)} domestic games with player props in the next 30 hours", flush=True)
    if not soon and not dom:
        return False
    refresh_data(now)
    if dom:
        json.dump(dom, open(f"{ODDS}/dom_live_today.json", "w"))
        remember_players(dom, "dom")
        sh([sys.executable, "make_dom_db.py"], DOM)
        if sh([sys.executable, "predict_dom.py", f"{ODDS}/dom_live_today.json"], DOM):
            scored = sorted((f for f in os.listdir(RUN) if f.startswith("dom_scored_")), key=lambda f: os.path.getmtime(f"{RUN}/{f}"))
            if scored:
                sh([sys.executable, "dom_paper.py", "record", f"{RUN}/{scored[-1]}"], DOM)
    if not soon:
        return True
    json.dump(soon, open(f"{ODDS}/live_today.json", "w"))
    remember_players(soon, "el")
    L = main_lines(soon)
    if L.empty:
        print("No EuroLeague player props posted yet.")
        return bool(dom)
    L.to_csv(f"{RUN}/lines.csv", index=False)
    print(f"{len(L)} EuroLeague player-prop lines", flush=True)
    if not sh([sys.executable, "predict_round.py"], RUN):
        return False
    rounds = [int(f[18:-4]) for f in os.listdir(RUN) if f.startswith("lines_scored_round") and f.endswith(".csv")]
    if rounds:
        sh([sys.executable, "paper_trade.py", "record", "--round", str(max(rounds))], RUN)
    return True


NBA = f"{BASE}/nba"
NCAA = f"{BASE}/ncaa"
NCAA_LIVE = os.path.exists(f"{NCAA}/LIVE")   # NCAA picks only once its backtest passed (flag file)


def nba_picks():
    """NBA: 1 OddsPapi request. Games tipping off in the next 20 hours."""
    now = datetime.now(timezone.utc)
    r = requests.get("https://api.oddspapi.io/v4/odds-by-tournaments",
                     params={"apiKey": key(), "tournamentIds": "132,648" if NCAA_LIVE else 132, "bookmaker": "stoiximan"}, timeout=120)
    r.raise_for_status()
    allf = [f for f in r.json() if now < pd.Timestamp(f["startTime"]) < now + timedelta(hours=20)]
    if NCAA_LIVE:
        ncaa_picks([f for f in allf if f.get("tournamentId") == 648])
    soon = [f for f in allf if f.get("tournamentId", 132) == 132]
    if soon:   # one NBA night at a time (a team can't appear twice in the feature build)
        night = lambda f: (pd.Timestamp(f["startTime"]) - timedelta(hours=10)).date()
        first = min(night(f) for f in soon)
        soon = [f for f in soon if night(f) == first]
    print(f"{len(soon)} NBA games in the next 20 hours with Stoiximan odds", flush=True)
    if not soon:
        return False
    json.dump(soon, open(f"{ODDS}/nba_live_today.json", "w"))
    remember_players(soon, "nba")
    sh([sys.executable, "collect_nba.py", "2026", "2026"], NBA)
    if not sh([sys.executable, "predict_nba.py", f"{ODDS}/nba_live_today.json"], NBA):
        return False
    scored = sorted((f for f in os.listdir(RUN) if f.startswith("nba_scored_")), key=lambda f: os.path.getmtime(f"{RUN}/{f}"))
    if scored:
        sh([sys.executable, "nba_paper.py", "record", f"{RUN}/{scored[-1]}"], NBA)
    return True


def ncaa_picks(soon):
    """NCAA: rides on the NBA request (no extra OddsPapi cost)."""
    if soon:
        night = lambda f: (pd.Timestamp(f["startTime"]) - timedelta(hours=10)).date()
        first = min(night(f) for f in soon)
        soon = [f for f in soon if night(f) == first]
    print(f"{len(soon)} NCAA games in the next 20 hours with Stoiximan odds", flush=True)
    if not soon:
        return
    json.dump(soon, open(f"{ODDS}/ncaa_live_today.json", "w"))
    remember_players(soon, "ncaa")
    sh([sys.executable, "collect_ncaa.py", "2026", "2026"], NCAA)
    if sh([sys.executable, "predict_ncaa.py", f"{ODDS}/ncaa_live_today.json"], NCAA):
        scored = sorted((f for f in os.listdir(RUN) if f.startswith("ncaa_scored_")), key=lambda f: os.path.getmtime(f"{RUN}/{f}"))
        if scored:
            sh([sys.executable, "ncaa_paper.py", "record", f"{RUN}/{scored[-1]}"], NCAA)


def nba_grade():
    sh([sys.executable, "collect_nba.py", "2026", "2026"], NBA)
    sh([sys.executable, "nba_paper.py", "grade"], NBA)
    sh([sys.executable, "closing.py", "nba"], RUN)
    if NCAA_LIVE:
        sh([sys.executable, "collect_ncaa.py", "2026", "2026"], NCAA)
        sh([sys.executable, "ncaa_paper.py", "grade"], NCAA)
        sh([sys.executable, "closing.py", "ncaa"], RUN)


def grade():
    sh([sys.executable, "collect_euroleague.py", "--start", "2026", "--end", "2026"], BASE)
    sh([sys.executable, "paper_trade.py", "grade"], RUN)
    sh([sys.executable, "closing.py", "el"], RUN)
    if DOM_LIVE:   # domestic box scores: refresh the three leagues, rebuild dom.db, grade
        for lg in ("gbl", "acb", "lba"):
            sh([sys.executable, "run_league.py", lg, "2026", "2026", "6"], f"{BASE}/leagues")
        sh([sys.executable, "match_players.py"], f"{BASE}/leagues")
        sh([sys.executable, "make_dom_db.py"], DOM)
        sh([sys.executable, "dom_paper.py", "grade"], DOM)
        sh([sys.executable, "closing.py", "dom"], RUN)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "picks"
    if mode == "picks":
        picks()
    elif mode == "grade":
        grade()
    elif mode == "nba_picks":
        nba_picks()
    elif mode == "nba_grade":
        nba_grade()
    sh([sys.executable, "export_site.py"], RUN)
    sh([sys.executable, "export_nba.py"], NBA)
    if NCAA_LIVE:
        sh([sys.executable, "export_ncaa.py"], NCAA)
    if DOM_LIVE:
        sh([sys.executable, "export_dom.py"], DOM)
    sh([sys.executable, "export_overview.py"], RUN)
