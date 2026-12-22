"""Build apps/frc-demo/data.js from real 2026 Shanghai Regional sources.

Inputs live in .tools/ (gitignored), downloaded 2026-12-22:
  - sb_team_events.json : Statbotics team-event EPAs (community mirror,
    because the official api.statbotics.io was returning HTTP 500)
  - sb_matches.json     : Statbotics match predictions/EPA snapshots
  - sb_event.json       : Statbotics event metadata
  - tba_event.html      : The Blue Alliance event page (official results,
    rankings, awards)

The script cross-checks every TBA match row (teams, winner, scores) against
Statbotics and fails loudly on any mismatch.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from lxml import html

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / ".tools"
OUT = ROOT / "apps" / "frc-demo" / "data.js"
EVENT_KEY = "2026cnsh"


def close(a, b, tol=0.011):
    return abs(float(a) - float(b)) <= tol


team_events = json.loads((RAW / "sb_team_events.json").read_text(encoding="utf-8"))
sb_matches = json.loads((RAW / "sb_matches.json").read_text(encoding="utf-8"))
sb_event = json.loads((RAW / "sb_event.json").read_text(encoding="utf-8"))
tba_html = (RAW / "tba_event.html").read_text(encoding="utf-8", errors="replace")
doc = html.fromstring(tba_html)


def num_cells(tr):
    return [re.sub(r"\s+", " ", " ".join(td.xpath(".//text()"))).strip() for td in tr.xpath("./td")]


# ---- TBA rankings -----------------------------------------------------------
rank_rows = []
for table in doc.xpath("//table"):
    heads = [x.strip() for x in table.xpath(".//th//text()")]
    if "Ranking Score" in heads and "Record (W-L-T)" in heads:
        for tr in table.xpath(".//tbody/tr"):
            cells = num_cells(tr)
            if len(cells) >= 10 and cells[0].isdigit():
                rank_rows.append(cells)
        break
assert len(rank_rows) == 50, len(rank_rows)
tba_rank = {}
for cells in rank_rows:
    tba_rank[int(cells[1])] = {
        "rank": int(cells[0]),
        "rankingScore": float(cells[2]),
        "avgMatch": float(cells[3]),
        "avgAutoFuel": float(cells[4]),
        "avgTower": float(cells[5]),
        "record": cells[6],
        "played": int(cells[8]),
    }

# ---- TBA awards -------------------------------------------------------------
awards = {}
for table in doc.xpath("//table"):
    heads = [x.strip() for x in table.xpath(".//th//text()")]
    if "Award" in heads and "Winner" in heads:
        for tr in table.xpath(".//tbody/tr"):
            cells = num_cells(tr)
            if len(cells) >= 2:
                awards.setdefault(cells[0], []).append(cells[1])
        break
champions = sorted(int(n) for n in awards.get("Regional Winners", []) if n.isdigit())
finalists = sorted(int(n) for n in awards.get("Regional Finalists", []) if n.isdigit())
assert champions, awards.keys()

# ---- TBA match rows ---------------------------------------------------------
tba_matches = {}
for a in doc.xpath('//a[contains(@href,"/match/2026cnsh_")]'):
    key = a.get("href").split("/match/")[-1].split("/")[0].split("?")[0]
    if "_pm" in key:
        continue
    trs = a.xpath("ancestor::tr[1]")
    if not trs:
        continue
    tr = trs[0]

    def team_nums(cls):
        out = []
        for td in tr.xpath("./td"):
            classes = (td.get("class") or "").split()
            if cls in classes and "Score" not in classes:
                for ta in td.xpath(".//a"):
                    txt = ta.text_content().strip()
                    if txt.isdigit():
                        out.append(int(txt))
        return out

    def score(cls):
        for td in tr.xpath('./td[contains(@class,"' + cls + '")]'):
            m = re.search(r"(\d+)\s*$", td.text_content())
            if m:
                return int(m.group(1))
        return None

    red_win = any("winner" in (td.get("class") or "").split() for td in tr.xpath("./td"))
    # only team cells can carry "winner" in their class list
    red_win = any(
        "winner" in (td.get("class") or "").split() and "red" in (td.get("class") or "").split()
        for td in tr.xpath("./td")
    )
    blue_win = any(
        "winner" in (td.get("class") or "").split() and "blue" in (td.get("class") or "").split()
        for td in tr.xpath("./td")
    )
    rec = {
        "key": key,
        "red": team_nums("red"),
        "blue": team_nums("blue"),
        "redScore": score("redScore"),
        "blueScore": score("blueScore"),
        "winner": "red" if red_win else ("blue" if blue_win else None),
    }
    old = tba_matches.get(key)
    if old is None or (old.get("winner") is None and rec.get("winner")):
        tba_matches[key] = rec

assert len(tba_matches) == 74, len(tba_matches)
assert set(tba_matches) == {m["key"] for m in sb_matches}

# ---- Cross-check every match: teams, scores, winner -------------------------
for m in sb_matches:
    t = tba_matches[m["key"]]
    assert t["red"] == [int(x) for x in m["alliances"]["red"]["team_keys"]], m["key"]
    assert t["blue"] == [int(x) for x in m["alliances"]["blue"]["team_keys"]], m["key"]
    assert t["winner"] == m["result"]["winner"], m["key"]
    assert t["redScore"] == m["result"]["red_score"], m["key"]
    assert t["blueScore"] == m["result"]["blue_score"], m["key"]
    assert t["winner"] in ("red", "blue")

# ---- Teams ------------------------------------------------------------------
assert len(team_events) == 50
team_numbers = {t["team"] for t in team_events}
for m in tba_matches.values():
    assert set(m["red"] + m["blue"]) <= team_numbers

teams = []
for t in sorted(team_events, key=lambda x: x["team"]):
    number = int(t["team"])
    epa = t["epa"]
    rank = tba_rank.get(number)
    assert rank is not None, number
    teams.append(
        {
            "number": number,
            "name": t["team_name"],
            "initial": round(float(epa["stats"]["start"]), 2),
            "finalEpa": round(float(epa["total_points"]), 2),
            "rank": rank["rank"],
            "record": rank["record"],
            "rankingScore": rank["rankingScore"],
        }
    )

# ---- Matches in replay order: all quals by number, then playoffs by time ----
def sort_key(m):
    if m["comp_level"] == "qm":
        return (0, m["match_number"], 0, m["key"])
    return (1, m.get("time") or 0, m["match_number"], m["key"])


ordered = sorted(sb_matches, key=sort_key)
assert [m["comp_level"] for m in ordered].count("qm") == 59

out_matches = []
for i, m in enumerate(ordered, 1):
    t = tba_matches[m["key"]]
    comp = m["comp_level"]
    if comp == "qm":
        code = "Q" + str(m["match_number"])
        label = "Quals " + str(m["match_number"])
        stage = "qual"
    elif comp == "sf":
        code = "SF" + str(m.get("set_number") or m["match_number"])
        label = m.get("match_name") or m.get("display_name") or m["key"]
        stage = "playoff"
    else:
        code = "F" + str(m["match_number"])
        label = m.get("match_name") or m.get("display_name") or m["key"]
        stage = "final"
    stat_prob = float(m["pred"]["red_win_prob"])
    assert 0 < stat_prob < 1
    out_matches.append(
        {
            "id": i,
            "key": m["key"],
            "code": code,
            "label": label,
            "stage": stage,
            "red": t["red"],
            "blue": t["blue"],
            "redScore": t["redScore"],
            "blueScore": t["blueScore"],
            "winner": t["winner"],
            "statProb": round(stat_prob, 4),
            "time": m.get("time"),
        }
    )

data = {
    "generated": "2026-12-22",
    "event": {
        "key": EVENT_KEY,
        "name": sb_event["name"],
        "year": sb_event["year"],
        "startDate": sb_event["start_date"],
        "endDate": sb_event["end_date"],
        "city": sb_event.get("city"),
        "country": sb_event.get("country"),
        "week": sb_event.get("week"),
        "numTeams": sb_event.get("num_teams"),
        "qualMatches": sb_event.get("qual_matches"),
    },
    "champions": champions,
    "finalists": finalists,
    "awards": {k: v for k, v in awards.items() if k in ("Regional Winners", "Regional Finalists", "Regional FIRST Impact Award")},
    "sources": {
        "tba": "https://www.thebluealliance.com/event/2026cnsh",
        "statbotics": "https://www.statbotics.io/event/2026cnsh",
        "statboticsApi": "https://api-statbotics.iterativerefinement.com/v3/event/2026cnsh (community mirror; official API returned HTTP 500 on 2026-12-22)",
    },
    "upcoming": [
        {
            "code": "CNGU1",
            "name": "Guangzhou Regional",
            "startDate": "2027-03-11",
            "endDate": "2027-03-14",
            "week": 2,
            "venue": "Nansha International Convention and Exhibition Center, Nansha District, Guangzhou",
            "url": "https://frc-events.firstinspires.org/2027/CNGU1",
            "teamCount": 34,
        },
        {
            "code": "CNGU2",
            "name": "Tiangong Regional",
            "startDate": "2027-03-18",
            "endDate": "2027-03-21",
            "week": 3,
            "venue": "Nansha International Convention and Exhibition Center, Nansha District, Guangzhou",
            "url": "https://frc-events.firstinspires.org/2027/CNGU2",
            "teamCount": 35,
        },
    ],
    "teams": teams,
    "matches": out_matches,
}

# sanity
assert data["event"]["key"] == "2026cnsh"
assert data["event"]["numTeams"] == 50
assert len(data["matches"]) == 74
assert sorted(set(sum([m["red"] + m["blue"] for m in data["matches"]], []))) == sorted(team_numbers)
assert sum(m["stage"] == "qual" for m in data["matches"]) == 59

payload = "window.FRCBET_DATA = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n"
OUT.write_text(payload, encoding="utf-8", newline="\n")
print("wrote", OUT, len(payload), "bytes")
print("teams", len(teams), "matches", len(out_matches), "champions", champions)
print("top initial EPA:", [(t["number"], t["name"], t["initial"]) for t in sorted(teams, key=lambda x: -x["initial"])[:5]])
