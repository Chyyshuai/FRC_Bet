"""Local smoke tests for the private past-paper tracker."""
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / ".tools"))
sys.path.insert(0, str(ROOT / "apps" / "private"))

tmp = tempfile.mkdtemp(prefix="private-test-")
os.environ["PRIVATE_DATA_DIR"] = tmp

import app as appmod  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

# Test client requests hit /api/... without Caddy's /private prefix, so use a
# root cookie path just for the local test. Production uses /private.
appmod.app.config["SESSION_COOKIE_PATH"] = "/"
appmod.app.config["SESSION_COOKIE_SECURE"] = False

def set_password(pw):
    con = sqlite3.connect(appmod.DB_PATH)
    appmod._set_setting(con, "password_hash", generate_password_hash(pw))
    con.commit()
    con.close()


set_password("test-password-123")
client = appmod.app.test_client()


def show(label, resp):
    body = resp.get_json(silent=True)
    print(f"{label}: {resp.status_code} {str(body)[:180] if body is not None else ''}")


# unauthenticated surface
r = client.get("/api/me")
assert r.status_code == 200 and r.get_json()["authenticated"] is False
r = client.get("/api/data")
assert r.status_code == 401
r = client.post("/api/papers", json={"unit_id": 1})
assert r.status_code == 401
r = client.get("/")
assert r.status_code == 200 and b"app.js" in r.data

# login
r = client.post("/api/login", json={"password": "wrong"})
assert r.status_code == 401
r = client.post("/api/login", json={"password": "test-password-123"})
assert r.status_code == 200
csrf = r.get_json()["csrf"]
h = {"X-CSRF-Token": csrf}

r = client.get("/api/me")
assert r.get_json()["authenticated"] is True
r = client.get("/api/data")
data = r.get_json()
assert r.status_code == 200
units = data["units"]
papers = data["papers"]
assert [u["name"] for u in units] == ["S1", "M1", "D1", "FP3"], units
assert len(papers) == 0
assert [s["key"] for s in data["statuses"]] == ["pending", "to_mark", "marking", "to_fix", "fixed", "finished"]
assert data["statuses"][0]["label"] == "待完成 · Pending"
assert data["statuses"][1]["label"] == "待批改 · To be marked"
assert data["statuses"][3]["label"] == "待修正 · Under review"
assert data["statuses"][5]["label"] == "已完成 · Done"
assert [m["key"] for m in data["months"]] == ["01", "06", "10"]
assert [v["key"] for v in data["variants"]] == ["global", "regional_a"]
assert data["years"] == [2022, 2023, 2024, 2025, 2026, 2027]

s1, m1 = units[0], units[1]

# create without CSRF must fail
r = client.post("/api/papers", json={"unit_id": s1["id"]})
assert r.status_code == 403, r.status_code

# create
r = client.post(
    "/api/papers",
    headers=h,
    json={
        "unit_id": s1["id"],
        "year": 2024,
        "month": "06",
        "variant": "regional_a",
        "score": "68/75",
        "completed_on": "2026-12-20",
        "status": "finished",
        "notes": "  first paper  ",
    },
)
assert r.status_code == 201, r.get_json()
p = r.get_json()["paper"]
pid = p["id"]
assert "title" not in p
assert p["notes"] == "first paper" and p["month"] == "06" and p["variant"] == "regional_a"
assert p["year"] == 2024 and p["unit_name"] == "S1"
print("created paper", pid, p["year"], p["month"], p["variant"])

# create with defaults
r = client.post("/api/papers", headers=h, json={"unit_id": s1["id"]})
assert r.status_code == 201
p2 = r.get_json()["paper"]
assert p2["status"] == "pending" and p2["year"] is None
assert p2["month"] == "" and p2["variant"] == "global"

# validation
for bad in (
    {"year": 12},
    {"year": "abcd"},
    {"year": 2021},
    {"year": 2028},
    {"status": "nope"},
    {"completed_on": "2024-13-40"},
    {"month": "03"},
    {"month": "6"},
    {"variant": "china"},
    {"unit_id": 99999},
):
    r = client.patch(f"/api/papers/{pid}", headers=h, json=bad)
    assert r.status_code == 400, (bad, r.status_code, r.get_json())
    print("rejected", list(bad.keys()), r.get_json()["error"])

# patch
r = client.patch(
    f"/api/papers/{pid}",
    headers=h,
    json={"status": "to_fix", "year": 2023, "month": "10", "variant": "global", "completed_on": "", "unit_id": m1["id"]},
)
assert r.status_code == 200, r.get_json()
p = r.get_json()["paper"]
assert p["status"] == "to_fix" and p["year"] == 2023 and p["completed_on"] == ""
assert p["month"] == "10" and p["variant"] == "global"
assert p["unit_id"] == m1["id"] and p["unit_name"] == "M1"
r = client.patch(f"/api/papers/{pid}", headers=h, json={})
assert r.status_code == 400

# new unit
r = client.post("/api/units", headers=h, json={"name": "S2"})
assert r.status_code == 201, r.get_json()
u = r.get_json()["unit"]
assert u["name"] == "S2" and u["accent"] == "rose"
r = client.post("/api/units", headers=h, json={"name": "s2"})
assert r.status_code == 409
r = client.post("/api/units", headers=h, json={"name": "   "})
assert r.status_code == 400
r = client.get("/api/data")
assert [x["name"] for x in r.get_json()["units"]] == ["S1", "M1", "D1", "FP3", "S2"]

# delete
r = client.delete(f"/api/papers/{pid}", headers=h)
assert r.status_code == 200
r = client.delete(f"/api/papers/{pid}", headers=h)
assert r.status_code == 404

# password change rotates the CSRF token
r = client.post(
    "/api/password",
    headers=h,
    json={"current_password": "test-password-123", "new_password": "new-password-456"},
)
assert r.status_code == 200, r.get_json()
csrf2 = r.get_json()["csrf"]
assert csrf2 != csrf
h2 = {"X-CSRF-Token": csrf2}
r = client.post("/api/logout", headers=h2)
assert r.status_code == 200
r = client.post("/api/login", json={"password": "test-password-123"})
assert r.status_code == 401
r = client.post("/api/login", json={"password": "new-password-456"})
assert r.status_code == 200
csrf3 = r.get_json()["csrf"]

# cleanup
client.post("/api/logout", headers={"X-CSRF-Token": csrf3})
shutil.rmtree(tmp, ignore_errors=True)
print("ALL LOCAL TESTS PASSED")
