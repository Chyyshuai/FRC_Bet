"""Unit tests for the TBA API v3 match/team mapping (no network/key needed)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "apps" / "frc-game"))

import frc_tba  # noqa: E402


def raw_match(**kw):
    data = {
        "key": "2026cnsh_qm1", "event_key": "2026cnsh", "comp_level": "qm",
        "set_number": 1, "match_number": 1, "time": 1773449400,
        "winning_alliance": "blue",
        "alliances": {
            "red": {"team_keys": ["frc6941", "frc11485", "frc6986"], "score": 204},
            "blue": {"team_keys": ["frc6399", "frc10711", "frc9597"], "score": 232},
        },
    }
    data.update(kw)
    return data


m = frc_tba.map_tba_match(raw_match(), "2026cnsh")
assert m["key"] == "2026cnsh_qm1" and m["stage"] == "qual"
assert m["code"] == "Q1" and m["label"] == "Qualification 1"
assert m["red"] == [6941, 11485, 6986] and m["blue"] == [6399, 10711, 9597]
assert m["red_score"] == 204 and m["blue_score"] == 232 and m["winner"] == "blue"
assert m["scheduled_time"] == 1773449400
print("qualification mapped:", m["code"], m["winner"])

# not-yet-played match: TBA uses -1 scores and an empty winning_alliance
future = raw_match(
    key="2026cnsh_qm2", match_number=2,
    alliances={
        "red": {"team_keys": ["frc1", "frc2", "frc3"], "score": -1},
        "blue": {"team_keys": ["frc4", "frc5", "frc6"], "score": -1},
    },
    winning_alliance="",
)
m2 = frc_tba.map_tba_match(future, "2026cnsh")
assert m2["code"] == "Q2" and m2["red_score"] is None and m2["blue_score"] is None
assert m2["winner"] is None and m2["scheduled_time"] == 1773449400
print("future match has no scores/winner")

# official ties + undeclared result
tie = raw_match(
    key="2026cnsh_qm3", match_number=3, winning_alliance="",
    alliances={
        "red": {"team_keys": ["frc1", "frc2", "frc3"], "score": 100},
        "blue": {"team_keys": ["frc4", "frc5", "frc6"], "score": 100},
    },
)
assert frc_tba.map_tba_match(tie, "2026cnsh")["winner"] == "tie"

# playoffs: TBA uses sf<set>m<match> and f<set>m<match> keys
sf = frc_tba.map_tba_match(raw_match(key="2026cnsh_sf7m1", comp_level="sf", set_number=7, match_number=1), "2026cnsh")
assert sf["code"] == "P7" and sf["label"] == "Match 7" and sf["stage"] == "playoff"
fin = frc_tba.map_tba_match(raw_match(key="2026cnsh_f1m2", comp_level="f", set_number=1, match_number=2), "2026cnsh")
assert fin["code"] == "F2" and fin["label"] == "Final 2" and fin["stage"] == "playoff"
print("playoff labels mapped:", sf["code"], fin["code"])

# no time yet / malformed alliance rows
notime = frc_tba.map_tba_match(raw_match(time=None), "2026cnsh")
assert notime["scheduled_time"] is None
bad = raw_match()
bad["alliances"]["red"]["team_keys"] = ["frc1", "frc2"]
assert frc_tba.map_tba_match(bad, "2026cnsh") is None
assert len(frc_tba.map_tba_matches([raw_match(), bad], "2026cnsh")) == 1
print("incomplete rows are skipped")

# team list mapping
t = frc_tba.map_tba_team({"team_number": 6941, "nickname": "IronPulse Robotics", "name": "某学校"})
assert t == {"number": 6941, "nickname": "IronPulse Robotics", "name": "某学校"}
assert frc_tba.map_tba_team({"team_number": "bad"}) is None
print("FRC TBA MAPPING TESTS PASSED")
