"""Playwright check for the tracker's daily study planner.

Runs against a temporary SQLite database + local Flask server, on a fake
21:00 clock so the screenshot/assertions are deterministic.  It never touches
the live tracker.  Run: python tests/ui_check_tracker_planner.py
"""
import os
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / ".tools"))
sys.path.insert(0, str(ROOT / "apps" / "private"))

tmp = tempfile.mkdtemp(prefix="tracker-ui-plan-")
os.environ["PRIVATE_DATA_DIR"] = tmp
import app as appmod  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

appmod.app.config["SESSION_COOKIE_PATH"] = "/"
appmod.app.config["SESSION_COOKIE_SECURE"] = False
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
BASE = "http://127.0.0.1:8140/"
SHOTS = ROOT / "tests" / "shots"
SHOTS.mkdir(parents=True, exist_ok=True)
PASSWORD = "tracker-ui-plan-pass"

con = appmod._connect()
appmod._set_setting(con, "password_hash", appmod.generate_password_hash(PASSWORD))
units = {r["name"]: r["id"] for r in con.execute("SELECT id, name FROM units")}
stamp = appmod.now_iso()

# The full set of Edexcel IAL S1/M1/D1/FP3 papers that were available for
# 2023–2026 when the planner was built (including A variants where they exist).
sessions = {
    "S1": [
        (2023, "01", "global"), (2023, "06", "global"), (2023, "10", "global"),
        (2024, "01", "global"), (2024, "06", "global"), (2024, "10", "global"),
        (2025, "01", "global"), (2025, "06", "global"), (2025, "10", "global"), (2025, "10", "regional_a"),
        (2026, "01", "global"), (2026, "01", "regional_a"), (2026, "06", "global"), (2026, "06", "regional_a"),
        (2026, "10", "global"), (2026, "10", "regional_a"),
    ],
    "M1": [
        (2023, "01", "global"), (2023, "06", "global"), (2023, "10", "global"),
        (2024, "01", "global"), (2024, "06", "global"), (2024, "10", "global"),
        (2025, "01", "global"), (2025, "06", "global"), (2025, "10", "global"), (2025, "10", "regional_a"),
        (2026, "01", "global"), (2026, "01", "regional_a"), (2026, "06", "global"), (2026, "06", "regional_a"),
        (2026, "10", "global"), (2026, "10", "regional_a"),
    ],
    "D1": [
        (2023, "01", "global"), (2023, "06", "global"), (2024, "01", "global"), (2024, "06", "global"),
        (2025, "01", "global"), (2025, "06", "global"), (2026, "01", "global"), (2026, "01", "regional_a"),
        (2026, "06", "global"), (2026, "06", "regional_a"),
    ],
    "FP3": [
        (2023, "01", "global"), (2023, "06", "global"), (2024, "01", "global"), (2024, "06", "global"),
        (2025, "01", "global"), (2025, "06", "global"), (2026, "01", "global"), (2026, "01", "regional_a"),
        (2026, "06", "global"), (2026, "06", "regional_a"),
    ],
}
for unit_name, rows in sessions.items():
    for year, month, variant in rows:
        status = "to_fix" if (unit_name == "S1" and year == 2023 and month == "01") else "pending"
        con.execute(
            "INSERT INTO papers(unit_id, year, month, variant, score, completed_on, status, notes, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (units[unit_name], year, month, variant, "", "", status, "", stamp, stamp),
        )
# A 2022 row exists but must not count in the 2023+ plan.
con.execute(
    "INSERT INTO papers(unit_id, year, month, variant, score, completed_on, status, notes, created_at, updated_at) "
    "VALUES (?,?,?,?,?,?,?,?,?,?)",
    (units["FP3"], 2022, "06", "global", "", "", "pending", "", stamp, stamp),
)
con.commit()
con.close()

server = make_server("127.0.0.1", 8140, appmod.app, threaded=True)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()

FIXED_DATE_JS = """
(() => {
  const RealDate = Date;
  const fixed = new RealDate(2026, 11, 28, 21, 0, 0).getTime();
  class FixedDate extends RealDate {
    constructor(...args) { if (args.length === 0) super(fixed); else super(...args); }
    static now() { return fixed; }
  }
  window.Date = FixedDate;
})();
"""

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=EDGE, headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 1000}, locale="zh-CN")
        page = context.new_page()
        page.add_init_script(FIXED_DATE_JS)
        errors = []
        page.on("console", lambda msg: errors.append(f"console.{msg.type}: {msg.text}") if msg.type == "error" else None)
        page.on("pageerror", lambda exc: errors.append(f"pageerror: {exc}"))

        page.goto(BASE, wait_until="networkidle")
        page.fill("#login-password", PASSWORD)
        page.click("#login-btn")
        page.wait_for_selector(".db-table", timeout=10000)
        assert page.locator("tbody tr[data-row-id]").count() == 53
        page.wait_for_selector(".study-plan.is-empty")
        print("logged in; 53 seeded papers (52 in 2023+, one 2022 excluded from plan)")
        page.screenshot(path=str(SHOTS / "tracker-planner-01-empty.png"), full_page=False)

        # open settings; fill exam dates from the user's Jan-2027 timetable
        page.click('.study-plan.is-empty [data-action="edit-plan"]')
        page.wait_for_selector("#plan-form")
        page.screenshot(path=str(SHOTS / "tracker-planner-02-settings.png"))
        for unit_name, date_value in {"S1": "2027-01-12", "M1": "2027-01-14", "D1": "2027-01-19", "FP3": "2027-01-21"}.items():
            page.fill(f'#plan-exam-{units[unit_name]}', date_value)
        for weekday, minutes in enumerate([450, 690, 510, 510, 780, 780, 780], 1):
            page.fill(f"#plan-min-{weekday}", str(minutes))
        page.fill("#plan-minutes-per-paper", "90")
        page.select_option("#plan-start-year", "2023")
        page.click("#plan-save")
        page.wait_for_selector("#plan-form", state="detached", timeout=8000)
        page.wait_for_selector(".study-plan:not(.is-empty)", timeout=8000)

        plan_text = page.locator(".study-plan").inner_text()
        assert page.locator(".plan-exam-card").count() == 4, "four exam cards"
        assert "还有 15 天" in plan_text and "1月12日 · 周二" in plan_text
        assert "已完成 0 / 52 份" in " ".join(plan_text.split())
        assert "下一学习日" in plan_text and "12月29日 · 周二" in plan_text
        assert page.locator(".plan-focus .plan-task-row").count() == 4, "Dec 29 has four tasks"
        assert page.locator(".plan-upcoming .plan-day-cell").count() == 7
        assert "待修正 · Under review" in page.locator(".plan-focus .plan-task-list").inner_text()
        page.wait_for_timeout(3600)  # let the save toast fade before the README screenshot
        page.screenshot(path=str(SHOTS / "tracker-planner-03-desktop.png"), full_page=False)
        print("plan: 52 papers, four exam cards, next study day has four tasks")

        first_task = page.locator(".plan-focus .plan-task-main strong").first.inner_text()
        first_task_id = page.locator(".plan-focus .plan-task-done").first.get_attribute("data-id")
        page.locator(".plan-focus .plan-task-done").first.click()
        page.wait_for_function(
            "() => document.querySelector('.study-plan-scope')?.textContent.includes('1 / 52')", timeout=8000
        )
        print("completed task was:", repr(first_task))
        assert page.locator(f'.study-plan [data-action="plan-complete"][data-id="{first_task_id}"]').count() == 0
        assert page.locator(".plan-focus .plan-task-row").count() <= 4
        # the one-click action also updated the Status in the underlying table
        changed = page.evaluate(
            "() => Array.from(document.querySelectorAll('tbody tr[data-row-id] select[data-field=status]')).some(s => s.value === 'finished')"
        )
        assert changed
        print("one-click plan completion recalculates progress and removes the paper")

        # editing status in the table also re-renders the plan immediately
        pending_id = page.evaluate(
            "() => Array.from(document.querySelectorAll('tbody tr[data-row-id]')).map(r=>[r.dataset.rowId, r.querySelector('select[data-field=status]')?.value]).find(x=>x[1]==='pending')?.[0]"
        )
        assert pending_id
        page.select_option(f'tr[data-row-id="{pending_id}"] select[data-field="status"]', "finished")
        page.wait_for_function(
            "() => document.querySelector('.study-plan-scope')?.textContent.includes('2 / 52')", timeout=8000
        )
        print("changing Status in the table also updates the plan in real time")

        # settings modal can be reopened and exposes the saved values
        page.click('[data-action="edit-plan"]')
        page.wait_for_selector("#plan-form")
        assert page.input_value(f'#plan-exam-{units["S1"]}') == "2027-01-12"
        assert page.input_value("#plan-min-1") == "450"
        page.click('[data-action="close-modal"]')
        page.wait_for_selector("#plan-form", state="detached")

        # mobile sanity
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_timeout(3600)  # let the completion toast fade
        assert page.evaluate("document.documentElement.scrollWidth") <= 390 + 1
        page.screenshot(path=str(SHOTS / "tracker-planner-04-mobile.png"), full_page=False)

        print("console/page errors:", errors)
        assert not errors, errors
        print("TRACKER STUDY PLANNER UI CHECK PASSED")
        browser.close()
finally:
    server.shutdown()
    thread.join(timeout=3)
