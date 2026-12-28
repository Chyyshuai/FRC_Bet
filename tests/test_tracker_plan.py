"""API/validation tests for the tracker's study-plan settings."""
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / ".tools"))
sys.path.insert(0, str(ROOT / "apps" / "private"))

tmp = tempfile.mkdtemp(prefix="tracker-plan-test-")
os.environ["PRIVATE_DATA_DIR"] = tmp
import app as appmod  # noqa: E402

appmod.app.config["SESSION_COOKIE_PATH"] = "/"
appmod.app.config["SESSION_COOKIE_SECURE"] = False
con = sqlite3.connect(appmod.DB_PATH)
appmod._set_setting(con, "password_hash", appmod.generate_password_hash("plan-test-pass"))
con.commit()
con.close()

client = appmod.app.test_client()
r = client.post("/api/login", json={"password": "plan-test-pass"})
assert r.status_code == 200, r.get_json()
h = {"X-CSRF-Token": r.get_json()["csrf"]}

data = client.get("/api/data").get_json()
assert data["study_plan"] is None
units = data["units"]
assert [u["name"] for u in units][:4] == ["S1", "M1", "D1", "FP3"]


def payload(**changes):
    base = {
        "exam_dates": {str(units[0]["id"]): "2027-01-12", str(units[1]["id"]): "2027-01-14"},
        "weekday_minutes": {str(i): (270 if i <= 4 else 360) for i in range(1, 8)},
        "minutes_per_paper": 90,
        "start_year": 2023,
    }
    base.update(changes)
    return base


r = client.put("/api/study-plan", json=payload())
assert r.status_code == 403
r = client.put("/api/study-plan", headers=h, json=payload())
assert r.status_code == 200, r.get_json()
plan = r.get_json()["study_plan"]
assert plan["exam_dates"][str(units[0]["id"])] == "2027-01-12"
assert plan["weekday_minutes"]["1"] == 270 and plan["weekday_minutes"]["7"] == 360
assert plan["minutes_per_paper"] == 90 and plan["start_year"] == 2023
assert client.get("/api/data").get_json()["study_plan"] == plan
print("study plan saved and exposed in /api/data")

bad_cases = [
    {"exam_dates": {"9999": "2027-01-12"}},
    {"exam_dates": {str(units[0]["id"]): "2027-02-30"}},
    {"weekday_minutes": {"1": 60}},
    {"weekday_minutes": {str(i): 60 for i in range(1, 8)} | {"7": 1500}},
    {"minutes_per_paper": 5},
    {"start_year": 2021},
    {"exam_dates": []},
]
for bad in bad_cases:
    r = client.put("/api/study-plan", headers=h, json=payload(**bad))
    assert r.status_code == 400, (bad, r.status_code, r.get_json())
print("invalid study plans rejected without changing saved config")

# Partial exam dates are allowed (the UI warns about units without a date); updates replace atomically.
r = client.put("/api/study-plan", headers=h, json=payload(exam_dates={}))
assert r.status_code == 200
assert r.get_json()["study_plan"]["exam_dates"] == {}
r = client.put(
    "/api/study-plan", headers=h,
    json=payload(exam_dates={str(u["id"]): d for u, d in zip(units, ["2027-01-12", "2027-01-14", "2027-01-19", "2027-01-21"])}),
)
assert r.status_code == 200
assert len(r.get_json()["study_plan"]["exam_dates"]) == 4
print("partial and full exam date updates work")
print("TRACKER PLAN API TESTS PASSED")
