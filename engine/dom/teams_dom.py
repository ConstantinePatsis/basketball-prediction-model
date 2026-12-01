"""OddsPapi team name -> domestic team key in dom.db ("LEAGUE:name"). Sponsors change team names, so the
domestic side is matched by keyword against the current season's teams."""
import re
import unicodedata

TOURNAMENT = {304: "GBL", 264: "ACB", 262: "LBA"}
# keyword in the OddsPapi name -> keyword in the dom.db team name (Greek league is in Greek letters)
KEYS = {
    "GBL": {"doxa": "ΔΟΞΑ", "mykono": "ΜΥΚΟΝΟΣ", "karditsa": "ΚΑΡΔΙΤΣΑ", "aek": "ΑΕΚ", "aris": "ΑΡΗΣ", "kolossos": "ΚΟΛΟΣΣΟΣ",
            "maroussi": "ΜΑΡΟΥΣΙ", "olympiakos": "ΟΛΥΜΠΙΑΚΟΣ", "iraklis": "ΗΡΑΚΛΗΣ", "paok": "ΠΑΟΚ", "panathinaikos": "ΠΑΝΑΘΗΝΑΪΚΟΣ",
            "peristeri": "ΠΕΡΙΣΤΕΡΙ", "promitheas": "ΠΡΟΜΗΘΕΑΣ", "vikos": "VIKOS", "lavrio": "ΛΑΥΡΙΟ", "apollon": "ΑΠΟΛΛΩΝ"},
    "ACB": {"andorra": "Andorra", "zaragoza": "Zaragoza", "baskonia": "Baskonia", "girona": "Girona", "manresa": "Manresa",
            "bilbao": "Bilbao", "canarias": "Tenerife", "tenerife": "Tenerife", "breogan": "Breogán", "coruna": "Coruña", "malaga": "Unicaja",
            "unicaja": "Unicaja", "burgos": "Burgos", "lleida": "Lleida", "joventut": "Joventut", "barcelona": "Barça", "obradoiro": "Obradoiro",
            "real madrid": "Real Madrid", "murcia": "Murcia", "valencia": "Valencia", "granada": "Granada", "gran canaria": "Gran Canaria"},
    "LBA": {"udine": "Udine", "trento": "Trentino", "bc roma": "BC Roma", "scafati": "Scafati", "derthona": "Derthona", "tortona": "Derthona",
            "maxima": "Maxima", "napoli": "Napoli", "milano": "Milano", "cantu": "Cantù", "reggiana": "Reggio", "trieste": "Trieste",
            "varese": "Varese", "venezia": "Venezia", "verona": "Verona", "treviso": "Treviso", "virtus": "Virtus", "brescia": "Brescia",
            "sassari": "Sassari", "pistoia": "Pistoia"},
}
EL_CLUB_KEYS = ("olympiakos", "panathinaikos", "real madrid", "barcelona", "baskonia", "valencia", "virtus", "milano")


def plain(s):
    return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()


def dom_team(odds_name, league, teams):
    """teams: list of dom.db team keys for the league's current season"""
    n = plain(odds_name)
    for k in sorted(KEYS[league], key=len, reverse=True):
        if k in n:
            want = KEYS[league][k]
            hits = [t for t in teams if t.startswith(league + ":") and want.lower() in t.lower()]
            if len(hits) == 1:
                return hits[0]
    return None


def is_el_club(odds_name):
    n = plain(odds_name)
    return any(k in n for k in EL_CLUB_KEYS)
