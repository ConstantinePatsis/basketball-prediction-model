"""Closing prices and Betano comparison for logged paper picks, from OddsPapi's free price history (no request quota).
For each settled fixture: Stoiximan's last price before tip-off for the logged line (-> closing-line value, CLV)
and Betano's price for the same player/stat/line at bet time and at close.
  python3 closing.py nba|el
CLV = our side's no-vig chance at close minus at bet time, in points. Positive = the market moved our way."""
import json, os, sys, time
import numpy as np, pandas as pd, requests

ODDS = os.environ.get("ODDS_DIR", "/home/claude/odds/")
RUN = "/home/claude/runner/"
CACHE = ODDS + "close_cache/"
os.makedirs(CACHE, exist_ok=True)
STAT = {"playertotals-points": "pts", "playertotals-rebounds": "reb", "playertotals-assists": "ast",
        "playertotals-3pointers": "fg3m", "playertotals-ptsreb": "pr", "playertotals-ptsass": "pa",
        "playertotals-ptsassreb": "pra", "playertotals-assreb": "ra"}
BOOKS = ("stoiximan", "betano")


def key():
    k = os.environ.get("ODDSPAPI_KEY")
    return k or open(ODDS + ".oddspapi_key").read().strip()


def history(fid):
    """compacted price history (player props, Stoiximan + Betano) for one settled fixture, cached"""
    p = CACHE + f"{fid}.json"
    if os.path.exists(p):
        return json.load(open(p))
    r = requests.get("https://api.oddspapi.io/v4/historical-odds",
                     params={"apiKey": key(), "fixtureId": fid, "bookmakers": ",".join(BOOKS)}, timeout=120)
    time.sleep(5.2)
    if r.status_code != 200:
        return None
    mm = {str(x["marketId"]): x for x in json.load(open(ODDS + "markets_basketball.json"))}
    j = r.json()
    out = {}
    for bk in BOOKS:
        for m, v in ((j.get("bookmakers") or {}).get(bk, {}).get("markets", {}) or {}).items():
            d = mm.get(m, {})
            if d.get("period", "result") != "result":   # full-game markets only (Stoiximan also lists 1st-quarter props)
                continue
            st = STAT.get(d.get("marketType"))
            if not st:
                continue
            oi, ui = str(d["outcomes"][0]["outcomeId"]), str(d["outcomes"][1]["outcomeId"])
            ov, un = v["outcomes"].get(oi, {}).get("players", {}), v["outcomes"].get(ui, {}).get("players", {})
            for pid in set(ov) & set(un):
                out.setdefault(bk, {})[f"{pid}|{st}|{d['handicap']}"] = {
                    "o": [[h["createdAt"], h["price"], h.get("active", True)] for h in ov[pid]],
                    "u": [[h["createdAt"], h["price"], h.get("active", True)] for h in un[pid]]}
    json.dump(out, open(p, "w"))
    return out


def price_at(h, t):
    ok = [x for x in h if pd.Timestamp(x[0]) <= t]
    return ok[-1][1] if ok and ok[-1][2] else np.nan


def run(league):
    log_path = RUN + {"nba": "nba_paper_log.csv", "ncaa": "ncaa_paper_log.csv", "dom": "dom_paper_log.csv"}.get(league, "paper_log.csv")
    if not os.path.exists(log_path):
        return
    log = pd.read_csv(log_path, dtype=str)
    names = json.load(open(ODDS + "player_names_all.json")) if os.path.exists(ODDS + "player_names_all.json") else {}
    by_name = {}
    for k, v in names.items():
        by_name.setdefault(v.upper(), []).append(k)
    fp = pd.read_csv(ODDS + "fixture_players.csv", dtype=str) if os.path.exists(ODDS + "fixture_players.csv") else \
        pd.DataFrame(columns=["league", "fixtureId", "startTime", "player_name", "player_oid"])
    for n, o in zip(fp.player_name, fp.player_oid):
        by_name.setdefault(n.upper(), []).append(o)
    for c in ("close_over_odds", "close_under_odds", "clv", "betano_over_bet", "betano_under_bet",
              "betano_over_close", "betano_under_close", "player_oid", "close_checked"):
        if c not in log:
            log[c] = np.nan
        log[c] = log[c].astype(object)
    side_col, fx_col = "bet_side", "fixtureId"
    if league in ("nba", "ncaa", "dom"):
        name_col = "book_name"
        tip = pd.to_datetime(log.tipoff, utc=True, errors="coerce")
        if "logged_at" not in log:
            log["logged_at"] = np.nan
    else:   # EuroLeague log: tip-off in Madrid time, no fixture id -> find it from fixture_players.csv
        name_col = "player"
        tip = pd.to_datetime(log.tipoff, format="%b %d, %Y %H:%M", errors="coerce").dt.tz_localize("Europe/Madrid").dt.tz_convert("UTC")
        log["logged_at"] = pd.to_datetime(log.logged_at_utc, utc=True, errors="coerce").astype(str)
        f_el = fp[fp.league == "el"].assign(t=lambda x: pd.to_datetime(x.startTime, utc=True), n=lambda x: x.player_name.str.upper())
        look = {(t, n): f for t, n, f in zip(f_el.t, f_el.n, f_el.fixtureId)}
        if fx_col not in log:
            log[fx_col] = np.nan
        log[fx_col] = [f if isinstance(f, str) else look.get((t, str(n).upper())) for f, t, n in zip(log[fx_col], tip, log.player)]
    todo = log[log.close_checked.isna() & log[fx_col].notna() & log[side_col].isin(["OVER", "UNDER"]) &
               (tip < pd.Timestamp.now(tz="UTC") - pd.Timedelta(hours=4))]
    n = 0
    for fid, rows in todo.groupby(fx_col):
        h = history(fid)
        if not h:
            continue
        log.loc[rows.index, "close_checked"] = "1"   # each fixture is looked up once
        for i, r in rows.iterrows():
            t_tip = tip[i]
            t_bet = pd.Timestamp(r.logged_at) if isinstance(r.get("logged_at"), str) and r.logged_at not in ("NaT", "nan") else t_tip - pd.Timedelta(hours=6)
            if t_bet.tzinfo is None:
                t_bet = t_bet.tz_localize("UTC")
            oids = [r.player_oid] if isinstance(r.player_oid, str) else by_name.get(str(r[name_col]).upper(), [])
            key_ = next((f"{o}|{r.stat}|{float(r.line):g}" for o in oids
                         if f"{o}|{r.stat}|{float(r.line):g}" in h.get("stoiximan", {})), None)
            if key_ is None:
                key_ = next((f"{o}|{r.stat}|{float(r.line)}" for o in oids
                             if f"{o}|{r.stat}|{float(r.line)}" in h.get("stoiximan", {})), None)
            if key_ is None:
                continue
            s = h["stoiximan"][key_]
            co, cu = price_at(s["o"], t_tip - pd.Timedelta(minutes=1)), price_at(s["u"], t_tip - pd.Timedelta(minutes=1))
            bo, bu = float(r.over_odds), float(r.under_odds)
            if not (np.isnan(co) or np.isnan(cu)):
                p_open, p_close = (1 / bo) / (1 / bo + 1 / bu), (1 / co) / (1 / co + 1 / cu)
                log.loc[i, ["close_over_odds", "close_under_odds"]] = [co, cu]
                log.loc[i, "clv"] = round((p_close - p_open) if r[side_col] == "OVER" else (p_open - p_close), 4)
            b = h.get("betano", {}).get(key_)
            if b:
                log.loc[i, ["betano_over_bet", "betano_under_bet"]] = [price_at(b["o"], t_bet), price_at(b["u"], t_bet)]
                log.loc[i, ["betano_over_close", "betano_under_close"]] = [price_at(b["o"], t_tip - pd.Timedelta(minutes=1)),
                                                                           price_at(b["u"], t_tip - pd.Timedelta(minutes=1))]
            log.loc[i, "player_oid"] = key_.split("|")[0]
            n += 1
    log.to_csv(log_path, index=False)
    c = pd.to_numeric(log.clv, errors="coerce")
    print(f"{league}: closing prices added for {n} picks; with CLV {int(c.notna().sum())}, "
          f"avg CLV {100 * c.mean():+.2f} pts, moved our way {100 * (c.dropna() > 0).mean():.0f}%, against us {100 * (c.dropna() < 0).mean():.0f}%")


if __name__ == "__main__":
    run(sys.argv[1])
