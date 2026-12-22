"""Tests for per-unit goals added to the Past Paper Tracker."""
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / ".tools"))
sys.path.insert(0, str(ROOT / "apps" / "private"))

tmp = tempfile.mkdtemp(prefix="tracker-goal-test-")
os.environ["PRIVATE_DATA_DIR"] = tmp
import app as appmod  # noqa: E402

appmod.app.config["SESSION_COOKIE_PATH"] = "/"
appmod.app.config["SESSION_COOKIE_SECURE"] = False

con = sqlite3.connect(appmod.DB_PATH)
appmod._set_setting(con, "password_hash", appmod.generate_password_hash("goal-test-pass"))
con.commit()
con.close()

client = appmod.app.test_client()
r = client.post("/api/login", json={"password": "goal-test-pass"})
assert r.status_code == 200, r.get_json()
csrf = r.get_json()["csrf"]
h = {"X-CSRF-Token": csrf}

data = client.get("/api/data").get_json()
s1, m1 = data["units"][0], data["units"][1]
assert s1["name"] == "S1" and all(u["goal"] is None for u in data["units"])


def new_paper(**fields):
    r = client.post("/api/papers", headers=h, json={"unit_id": s1["id"], **fields})
    assert r.status_code == 201, r.get_json()
    return r.get_json()["paper"]


p1 = new_paper(year=2023, month="06", variant="global", status="finished")
p2 = new_paper(year=2024, month="01", variant="regional_a", status="finished")
p3 = new_paper(year=2026, month="10", variant="global", status="to_fix")
p4 = new_paper(year=None, month="", variant="global", status="finished")
# a paper from another unit must never count for S1's goal
r = client.post("/api/papers", headers=h, json={
    "unit_id": m1["id"], "year": 2024, "month": "06", "variant": "global", "status": "finished"
})
assert r.status_code == 201
print("seeded 5 papers")

# auth / validation
r = client.put(f"/api/units/{s1['id']}/goal", json={"start_year": 2023, "end_year": 2026})
assert r.status_code == 403
r = client.put("/api/units/99999/goal", headers=h, json={"start_year": 2023, "end_year": 2026})
assert r.status_code == 404
for bad in (
    {"start_year": 2026, "end_year": 2023},
    {"start_year": None, "end_year": 2026},
    {"start_year": 2023, "end_year": 2026, "months": ["03"]},
    {"start_year": 2023, "end_year": 2026, "variants": ["china"]},
    {"start_year": 2023, "end_year": 2026, "target_count": 0},
    {"start_year": 2023, "end_year": 2026, "target_count": "abc"},
):
    r = client.put(f"/api/units/{s1['id']}/goal", headers=h, json=bad)
    assert r.status_code == 400, (bad, r.status_code, r.get_json())
print("goal validation rejects bad payloads")

# automatic target = recorded papers in 2023–2026 (including p3, excluding p4/year null)
r = client.put(f"/api/units/{s1['id']}/goal", headers=h,
               json={"start_year": 2023, "end_year": 2026, "months": [], "variants": []})
assert r.status_code == 200, r.get_json()
goal = r.get_json()["goal"]
assert goal["start_year"] == 2023 and goal["end_year"] == 2026
assert goal["months"] == [] and goal["variants"] == [] and goal["target_count"] is None
assert goal["progress"] == {"finished": 2, "matched": 3, "target": 3, "percent": 67}, goal
state = client.get("/api/data").get_json()
s1_data = next(u for u in state["units"] if u["id"] == s1["id"])
assert s1_data["goal"] == goal
assert next(u for u in state["units"] if u["id"] == m1["id"])["goal"] is None
print("auto goal:", goal["progress"])

# narrow by month and variant
r = client.put(f"/api/units/{s1['id']}/goal", headers=h,
               json={"start_year": 2023, "end_year": 2026, "months": ["06"], "variants": ["global"]})
g = r.get_json()["goal"]
assert g["months"] == ["06"] and g["variants"] == ["global"]
assert g["progress"] == {"finished": 1, "matched": 1, "target": 1, "percent": 100}, g["progress"]
r = client.put(f"/api/units/{s1['id']}/goal", headers=h,
               json={"start_year": 2023, "end_year": 2026, "variants": ["regional_a"]})
g = r.get_json()["goal"]
assert g["progress"] == {"finished": 1, "matched": 1, "target": 1, "percent": 100}, g["progress"]
print("narrow goals work")

# manual target count
r = client.put(f"/api/units/{s1['id']}/goal", headers=h,
               json={"start_year": 2023, "end_year": 2026, "target_count": 5})
g = r.get_json()["goal"]
assert g["target_count"] == 5
assert g["progress"] == {"finished": 2, "matched": 3, "target": 5, "percent": 40}, g["progress"]
print("manual target:", g["progress"])

# editing a status updates the goal progress on the next /api/data
r = client.patch(f"/api/papers/{p3['id']}", headers=h, json={"status": "finished"})
assert r.status_code == 200
g = next(u for u in client.get("/api/data").get_json()["units"] if u["id"] == s1["id"])["goal"]
assert g["progress"]["finished"] == 3 and g["progress"]["target"] == 5 and g["progress"]["percent"] == 60
# deleting the unmatched (year-null) paper does not change the goal count
r = client.delete(f"/api/papers/{p4['id']}", headers=h)
assert r.status_code == 200
g = next(u for u in client.get("/api/data").get_json()["units"] if u["id"] == s1["id"])["goal"]
assert g["progress"]["matched"] == 3
# deleting a matched paper changes the matched count; a manual target stays 5
r = client.delete(f"/api/papers/{p1['id']}", headers=h)
assert r.status_code == 200
g = next(u for u in client.get("/api/data").get_json()["units"] if u["id"] == s1["id"])["goal"]
assert g["progress"]["matched"] == 2 and g["progress"]["target"] == 5
assert g["progress"]["finished"] == 2 and g["progress"]["percent"] == 40
print("goal progress follows paper edits")

# clearing a goal returns null; repeat delete stays idempotent
r = client.delete(f"/api/units/{s1['id']}/goal", headers=h)
assert r.status_code == 200 and r.get_json()["goal"] is None
r = client.delete(f"/api/units/{s1['id']}/goal", headers=h)
assert r.status_code == 200 and r.get_json()["goal"] is None
assert next(u for u in client.get("/api/data").get_json()["units"] if u["id"] == s1["id"])["goal"] is None
print("goal cleared")

con = sqlite3.connect(appmod.DB_PATH)
assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
con.close()
client.post("/api/logout", headers=h)
shutil.rmtree(tmp, ignore_errors=True)
print("TRACKER GOAL TESTS PASSED")
