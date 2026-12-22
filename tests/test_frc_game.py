"""Local API / auth / window / settlement tests for FRCBET Live."""
import os
import sqlite3
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / ".tools"))
sys.path.insert(0, str(ROOT / "apps" / "frc-game"))

tmp = tempfile.mkdtemp(prefix="frc-game-test-")
os.environ["FRC_GAME_DATA_DIR"] = tmp
os.environ["FRC_GAME_NOW"] = "2027-03-11T01:00:00Z"

import app as m  # noqa: E402

# Test-client requests hit /api/... without Caddy's /frc prefix, and plain HTTP.
m.app.config["SESSION_COOKIE_PATH"] = "/"
m.app.config["SESSION_COOKIE_SECURE"] = False

EVENT_KEY = "2027cngu1"


def set_now(iso):
    os.environ["FRC_GAME_NOW"] = iso


def ts(iso):
    return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp())


def seed_event():
    con = m._connect()
    m._upsert_event(
        con,
        {
            "key": EVENT_KEY,
            "year": 2027,
            "code": "CNGU1",
            "name": "Guangzhou Regional",
            "location": "Guangzhou, GD China",
            "start_date": "2027-03-11",
            "end_date": "2027-03-14",
            "week": 2,
            "registered": 34,
            "url": "https://frc-events.firstinspires.org/2027/CNGU1",
        },
        ts("2027-03-11T00:00:00Z"),
    )
    matches = [
        ("q1", "Q1", "Qualification 1", "2027-03-11T01:30:00Z"),
        ("q2", "Q2", "Qualification 2", "2027-03-11T04:30:00Z"),  # > 2h from 01:00Z
        ("q3", "Q3", "Qualification 3", "2027-03-11T00:30:00Z"),  # already started
        ("q4", "Q4", "Qualification 4", "2027-03-11T02:50:00Z"),  # < 2h
        ("q5", "Q5", "Qualification 5", "2027-03-11T03:30:00Z"),  # > 2h
    ]
    for short, code, label, when in matches:
        m._upsert_match(
            con,
            {
                "key": f"{EVENT_KEY}_{short}",
                "event_key": EVENT_KEY,
                "stage": "qual",
                "match_number": int(short[1:]),
                "code": code,
                "label": label,
                "red": [1, 2, 3],
                "blue": [4, 5, 6],
                "scheduled_time": ts(when),
                "red_score": None,
                "blue_score": None,
                "winner": None,
            },
            ts("2027-03-11T00:00:00Z"),
        )
    con.commit()
    con.close()


def finish(short, red, blue, winner):
    con = m._connect()
    con.execute(
        "UPDATE matches SET red_score=?, blue_score=?, winner=? WHERE key=?",
        (red, blue, winner, f"{EVENT_KEY}_{short}"),
    )
    con.commit()
    con.close()


seed_event()
client = m.app.test_client()

# public page + empty login state
r = client.get("/")
assert r.status_code == 200 and b"FRCBET" in r.data
r = client.get("/api/state")
body = r.get_json()
assert r.status_code == 200 and body["ok"]
assert [x["code"] for x in body["window_matches"]] == ["Q1", "Q4"], body["window_matches"]
assert body["user"] is None and body["leaderboard"]["rows"] == []
print("window (01:00Z):", [x["code"] for x in body["window_matches"]])

# registration validation + login
r = client.post("/api/register", json={"username": "a", "password": "12345678"})
assert r.status_code == 400
r = client.post("/api/register", json={"username": "Alice_1", "password": "short"})
assert r.status_code == 400
r = client.post("/api/register", json={"username": "Alice_1", "password": "strongpass1"})
assert r.status_code == 201, r.get_json()
alice_csrf = r.get_json()["csrf"]
r = client.get("/api/state")
assert r.get_json()["user"]["username"] == "Alice_1"
print("registered Alice_1")

# duplicate username is case-insensitive
r = client.post("/api/register", json={"username": "alice_1", "password": "anotherpass1"})
assert r.status_code == 409
# logged-out client cannot predict; logged-in needs CSRF
r = client.post("/api/predictions", json={"match_key": f"{EVENT_KEY}_q1", "side": "red"})
assert r.status_code == 403
client2 = m.app.test_client()
r = client2.post("/api/predictions", json={"match_key": f"{EVENT_KEY}_q1", "side": "red"})
assert r.status_code == 401

# outside the 2h window / already started / unknown match are rejected
r = client.post("/api/predictions", headers={"X-CSRF-Token": alice_csrf},
                json={"match_key": f"{EVENT_KEY}_q2", "side": "red"})
assert r.status_code == 409 and "2 小时" in r.get_json()["error"], r.get_json()
r = client.post("/api/predictions", headers={"X-CSRF-Token": alice_csrf},
                json={"match_key": f"{EVENT_KEY}_q3", "side": "red"})
assert r.status_code == 409
r = client.post("/api/predictions", headers={"X-CSRF-Token": alice_csrf},
                json={"match_key": "nope", "side": "red"})
assert r.status_code == 404
r = client.post("/api/predictions", headers={"X-CSRF-Token": alice_csrf},
                json={"match_key": f"{EVENT_KEY}_q1", "side": "purple"})
assert r.status_code == 400

# create, then change pick before the match starts
r = client.post("/api/predictions", headers={"X-CSRF-Token": alice_csrf},
                json={"match_key": f"{EVENT_KEY}_q1", "side": "blue"})
assert r.status_code == 200
r = client.post("/api/predictions", headers={"X-CSRF-Token": alice_csrf},
                json={"match_key": f"{EVENT_KEY}_q1", "side": "red"})
assert r.status_code == 200
state = client.get("/api/state").get_json()
assert state["window_matches"][0]["picked_side"] == "red"
assert state["my_stats"]["pending"] == 1
assert state["my_stats"]["points"] == 0
print("Alice_1 picked Q1 red")

# prediction window closes as time advances
set_now("2027-03-11T01:31:00Z")
r = client.post("/api/predictions", headers={"X-CSRF-Token": alice_csrf},
                json={"match_key": f"{EVENT_KEY}_q1", "side": "blue"})
assert r.status_code == 409 and "锁定" in r.get_json()["error"]

# second user picks the other side; settle Q1 after its official result
bob = m.app.test_client()
r = bob.post("/api/register", json={"username": "Bob_2", "password": "strongpass2"})
assert r.status_code == 201
bob_csrf = r.get_json()["csrf"]
r = bob.post("/api/predictions", headers={"X-CSRF-Token": bob_csrf},
             json={"match_key": f"{EVENT_KEY}_q4", "side": "blue"})
assert r.status_code == 200
finish("q1", 232, 204, "red")
finish("q4", 100, 99, "red")
con = m._connect()
res = m.settle_now(con, ts("2027-03-11T02:30:00Z"))
con.close()
assert res["predictions_settled"] == 2, res
state = client.get("/api/state").get_json()
assert state["my_stats"]["points"] == 1 and state["my_stats"]["total"] == 1
assert state["my_stats"]["accuracy"] == 1.0
rows = state["leaderboard"]["rows"]
assert [(r["username"], r["points"], r["correct"], r["total"]) for r in rows] == [
    ("Alice_1", 1, 1, 1),
    ("Bob_2", 0, 0, 1),
], rows
assert state["recent"][0]["winner"] == "red"
print("after settlement:", [(r["rank"], r["username"], r["points"]) for r in rows])

# event leaderboard scope is live and has the same rows before it ends
ev_board = client.get(f"/api/state?event={EVENT_KEY}").get_json()["leaderboard"]
assert ev_board["kind"] == "event" and ev_board["is_final"] is False
assert len(ev_board["rows"]) == 2
# after start, the settled pick cannot be changed
r = client.post("/api/predictions", headers={"X-CSRF-Token": alice_csrf},
                json={"match_key": f"{EVENT_KEY}_q1", "side": "blue"})
assert r.status_code == 409 and "开赛" in r.get_json()["error"]

# all other matches complete; before the event's final day the board is not final yet
for short, score in [("q2", 150), ("q3", 120), ("q5", 130)]:
    finish(short, score, score - 10, "red")
con = m._connect()
res2 = m.settle_now(con, ts("2027-03-12T00:00:00Z"))
con.close()
assert res2["events_finalized"] == 0, res2
assert client.get(f"/api/state?event={EVENT_KEY}").get_json()["leaderboard"]["is_final"] is False

# after the official end date + all results in -> freeze the event snapshot
con = m._connect()
res3 = m.settle_now(con, ts("2027-03-15T00:00:00Z"))
con.close()
assert res3["events_finalized"] == 1, res3
final_board = client.get(f"/api/state?event={EVENT_KEY}").get_json()["leaderboard"]
assert final_board["is_final"] is True and final_board["finalized_at"] is not None
assert [(r["rank"], r["username"], r["points"]) for r in final_board["rows"]] == [
    (1, "Alice_1", 1),
    (2, "Bob_2", 0),
]
# snapshots live in their own table
con = m._connect()
n = con.execute("SELECT COUNT(*) FROM event_final_standings WHERE event_key=?", (EVENT_KEY,)).fetchone()[0]
con.close()
assert n == 2

# logout is CSRF-protected and clears the session
r = client.post("/api/logout", json={})
assert r.status_code == 403
r = client.post("/api/logout", headers={"X-CSRF-Token": alice_csrf}, json={})
assert r.status_code == 200
assert client.get("/api/state").get_json()["user"] is None

# wrong password / unknown user don't log in
r = client.post("/api/login", json={"username": "Alice_1", "password": "wrongpass"})
assert r.status_code == 401
r = client.post("/api/login", json={"username": "nobody", "password": "whatever-pass"})
assert r.status_code == 401

# TBA team names are exposed in the public state as a lookup by team number
con = m._connect()
m._upsert_team(con, {"number": 6941, "nickname": "IronPulse Robotics", "name": "test school"}, ts("2027-03-11T00:00:00Z"))
con.commit()
con.close()
state = client.get("/api/state").get_json()
assert state["teams"]["6941"]["nickname"] == "IronPulse Robotics"

print("FRC GAME TESTS PASSED")
