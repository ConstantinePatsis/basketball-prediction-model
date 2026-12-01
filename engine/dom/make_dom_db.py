"""basketball.db (ACB, GBL, LBA) -> /home/claude/dom/dom.db in the NBA/NCAA schema (games, box), plus EuroLeague
fatigue table. athlete_id = EuroLeague player ID when linked (so EL history joins), else league:id."""
import sqlite3, sys
import pandas as pd
LG = ("ACB", "GBL", "LBA")
src = sqlite3.connect("/home/claude/basketball.db")
g = pd.read_sql(f"SELECT * FROM dom_games WHERE league IN {LG}", src)
b = pd.read_sql(f"SELECT * FROM dom_box WHERE league IN {LG}", src)
g["event_id"] = g.league + ":" + g.game_id.astype(str)
b["event_id"] = b.league + ":" + b.game_id.astype(str)
games = pd.DataFrame({"event_id": g.event_id, "season": g.season, "season_type": (g.phase.fillna("RS") != "RS").astype(int) + 2,
                      "date": pd.to_datetime(g.date).dt.strftime("%Y-%m-%d"), "home": g.league + ":" + g.home_team, "away": g.league + ":" + g.away_team,
                      "home_score": g.home_score, "away_score": g.away_score, "neutral": 0, "venue": None, "city": None, "state": None,
                      "league": g.league})
el = b.el_player_id.fillna("").astype(str).str.strip().fillna("")
aid = pd.Series(["EL:" + str(e) if isinstance(e, str) and e not in ("", "None", "nan") else f"{l}:{p}" for e, l, p in zip(el, b.league, b.player_id)])
box = pd.DataFrame({"event_id": b.event_id, "team": b.league + ":" + b.team, "athlete_id": aid.values, "player": b.player_name,
                    "position": None, "starter": b.starter.fillna(0).astype(int), "dnp": (b.minutes.fillna(0) <= 0).astype(int),
                    "dnp_reason": None, "min": b.minutes.fillna(0), "pts": b.points, "fgm": None, "fga": b.fg2a.fillna(0) + b.fg3a.fillna(0),
                    "fg3m": b.fg3m, "fg3a": b.fg3a, "ftm": b.ftm, "fta": b.fta, "reb": b.reb, "ast": b.ast, "tov": b.tov, "stl": b.stl,
                    "blk": b.blk, "oreb": b.oreb, "dreb": b.dreb, "pf": b.pf, "plus_minus": b.plus_minus, "el_player_id": el})
box = box[box.event_id.isin(games.event_id)]
dst = sqlite3.connect("/home/claude/dom/dom.db")
games.to_sql("games", dst, if_exists="replace", index=False)
box.to_sql("box", dst, if_exists="replace", index=False)
# EuroLeague appearances (for fatigue: days since last EL game, minutes in it)
eb = pd.read_sql("SELECT b.Season, b.Gamecode, b.Player_ID, b.Minutes_float, g.date FROM el_box b JOIN el_games g "
                 "ON b.Season = g.Season AND b.Gamecode = g.gameCode", src)
eb["date"] = pd.to_datetime(eb.date, format="%b %d, %Y", errors="coerce").dt.strftime("%Y-%m-%d")
eb = eb.dropna(subset=["date"])
pd.DataFrame({"athlete_id": "EL:" + eb.Player_ID.astype(str).str.strip(), "date": eb.date, "min": eb.Minutes_float.fillna(0)}).to_sql(
    "el_apps", dst, if_exists="replace", index=False)
dst.execute("CREATE INDEX IF NOT EXISTS ix_box_ev ON box(event_id)")
dst.commit()
print(games.groupby("league").size().to_dict(), len(box), "box rows;", round(float(box.athlete_id.str.startswith("EL:").mean()), 3), "linked to EuroLeague")
