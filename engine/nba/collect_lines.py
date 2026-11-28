"""Pre-game spread and total for every game from ESPN's pickcenter -> nba.db table game_lines (resumable).
home_spread < 0 means the home team is favoured."""
import re, sqlite3, sys, time
from concurrent.futures import ThreadPoolExecutor
import requests
DB = "/home/claude/nba/nba.db"
U = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary"
S = requests.Session(); S.headers["User-Agent"] = "Mozilla/5.0"
con = sqlite3.connect(DB)
con.execute("CREATE TABLE IF NOT EXISTS game_lines (event_id TEXT PRIMARY KEY, provider TEXT, home_spread REAL, total REAL)")
PREF = ["consensus", "DraftKings", "ESPN BET", "teamrankings", "numberfire", "Caesars Sportsbook", "William Hill"]


def parse(eid, j):
    g = j.get("header", {}).get("competitions", [{}])[0].get("competitors", [])
    home = next((c["team"]["abbreviation"] for c in g if c.get("homeAway") == "home"), None)
    best = None
    for p in sorted(j.get("pickcenter", []), key=lambda p: PREF.index(p.get("provider", {}).get("name")) if p.get("provider", {}).get("name") in PREF else 99):
        d = str(p.get("details") or "")
        m = re.match(r"([A-Z]+)\s+(-?\d+(\.\d+)?)", d)
        hs = None
        if d.upper() in ("EVEN", "PK", "PICK"):
            hs = 0.0
        elif m and home:
            v = float(m.group(2)); hs = v if m.group(1) == home else -v
        tot = p.get("overUnder")
        if hs is not None or tot:
            if best is None: best = [p.get("provider", {}).get("name"), hs, tot]
            if best[1] is None and hs is not None: best[1] = hs
            if best[2] is None and tot: best[2] = tot
    return (eid, *(best or [None, None, None]))


def get(eid):
    for k in range(3):
        try:
            r = S.get(U, params={"event": eid}, timeout=30)
            if r.status_code == 200: return eid, r.json()
        except Exception: pass
        time.sleep(1 + k)
    return eid, None


if __name__ == "__main__":
    only = sys.argv[1:]  # optional event ids (live use)
    have = {r[0] for r in con.execute("SELECT event_id FROM game_lines")}
    todo = only or [r[0] for r in con.execute("SELECT event_id FROM games") if r[0] not in have]
    print(len(todo), "games", flush=True)
    with ThreadPoolExecutor(10) as ex:
        for i, (eid, j) in enumerate(ex.map(get, todo), 1):
            if j: con.execute("INSERT OR REPLACE INTO game_lines VALUES (?,?,?,?)", parse(eid, j))
            if i % 500 == 0: con.commit(); print(i, flush=True)
    con.commit()
    print(con.execute("SELECT count(*), sum(home_spread IS NOT NULL), sum(total IS NOT NULL) FROM game_lines").fetchone())
