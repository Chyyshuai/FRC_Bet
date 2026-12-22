"""Playwright check for tracker column filters and per-unit goals.

Uses a throwaway SQLite database and local Flask server; it never touches the
live tracker.  Run: python tests/ui_check_tracker_filters.py
"""
import os
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / ".tools"))
sys.path.insert(0, str(ROOT / "apps" / "private"))

tmp = tempfile.mkdtemp(prefix="tracker-ui-goals-")
os.environ["PRIVATE_DATA_DIR"] = tmp
import app as appmod  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

appmod.app.config["SESSION_COOKIE_PATH"] = "/"
appmod.app.config["SESSION_COOKIE_SECURE"] = False
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
BASE = "http://127.0.0.1:8139/"
SHOTS = ROOT / "tests" / "shots"
SHOTS.mkdir(parents=True, exist_ok=True)
PASSWORD = "tracker-ui-goal-pass"

con = appmod._connect()
appmod._set_setting(con, "password_hash", appmod.generate_password_hash(PASSWORD))
units = {r["name"]: r["id"] for r in con.execute("SELECT id, name FROM units")}
stamp = appmod.now_iso()
seed = [
    (units["S1"], 2023, "06", "global", "54", "2026-12-21", "finished", "done one"),
    (units["S1"], 2024, "06", "global", "", "2026-12-22", "to_fix", "fix me"),
    (units["S1"], 2026, "01", "regional_a", "", "", "pending", ""),
    (units["M1"], 2023, "06", "global", "68/75", "2026-12-20", "finished", "m1 done"),
    (units["M1"], 2024, "10", "global", "", "", "pending", "m1 waiting"),
]
for unit_id, year, month, variant, score, done, status, notes in seed:
    con.execute(
        "INSERT INTO papers(unit_id, year, month, variant, score, completed_on, status, notes, created_at, updated_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?)",
        (unit_id, year, month, variant, score, done, status, notes, stamp, stamp),
    )
con.commit()
con.close()

server = make_server("127.0.0.1", 8139, appmod.app, threaded=True)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=EDGE, headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 1000}, locale="zh-CN")
        page = context.new_page()
        errors = []
        page.on("console", lambda msg: errors.append(f"console.{msg.type}: {msg.text}") if msg.type == "error" else None)
        page.on("pageerror", lambda exc: errors.append(f"pageerror: {exc}"))

        page.goto(BASE, wait_until="networkidle")
        page.fill("#login-password", PASSWORD)
        page.click("#login-btn")
        page.wait_for_selector(".page-title", timeout=10000)
        page.wait_for_selector(".db-table")
        assert page.locator("tbody tr[data-row-id]").count() == 5
        print("logged in; 5 seeded papers")

        # status header opens a filter panel and filters the table
        page.click('[data-action="column-filter"][data-col="status"]')
        page.wait_for_selector('.filter-panel[data-filter-panel="status"]')
        options = page.locator('input[data-filter-option="status"]').count()
        assert options == 6, options
        page.check('input[data-filter-option="status"][value="finished"]')
        page.wait_for_timeout(200)
        assert page.locator("tbody tr[data-row-id]").count() == 2
        ids_finished = set(page.eval_on_selector_all("tbody tr[data-row-id]", "els => els.map(e => e.dataset.rowId)"))
        print("status=finished rows:", len(ids_finished))
        # multi-select union inside the same column
        page.check('input[data-filter-option="status"][value="pending"]')
        page.wait_for_timeout(200)
        assert page.locator("tbody tr[data-row-id]").count() == 4
        assert page.locator(".filter-chip").count() >= 1
        page.screenshot(path=str(SHOTS / "tracker-filters-01-status.png"))

        # another column intersects with the first one
        page.click('[data-action="column-filter"][data-col="year"]')
        page.wait_for_selector('.filter-panel[data-filter-panel="year"]')
        page.check('input[data-filter-option="year"][value="2023"]')
        page.wait_for_timeout(200)
        assert page.locator("tbody tr[data-row-id]").count() == 2
        assert page.locator(".filter-chip").count() >= 2
        print("status + year intersection rows:", page.locator("tbody tr[data-row-id]").count())
        page.screenshot(path=str(SHOTS / "tracker-filters-02-intersection.png"))

        # clear all filters via the chip action
        page.click(".filter-clear-all")
        page.wait_for_timeout(200)
        assert page.locator("tbody tr[data-row-id]").count() == 5
        assert page.locator(".filter-chip").count() == 0

        # score / notes / completed binary filters are available too
        page.click('[data-action="column-filter"][data-col="notes"]')
        page.wait_for_selector('.filter-panel[data-filter-panel="notes"]')
        page.check('input[data-filter-option="notes"][value="has"]')
        page.wait_for_timeout(200)
        assert page.locator("tbody tr[data-row-id]").count() == 4
        page.click(".filter-clear-all")
        page.wait_for_timeout(200)
        print("binary notes filter works")

        # enter S1 and set a goal: no goal -> preset 2023–2026 -> save
        page.locator("a.nav-item.unit-item").first.click()
        page.wait_for_function("() => document.querySelector('.page-title')?.textContent === 'S1'")
        page.wait_for_selector(".goal-card.is-unset")
        assert page.locator("thead th").count() == 8
        page.click(".goal-toolbar-btn")
        page.wait_for_selector("#goal-form")
        page.click("#goal-preset")
        page.click("#goal-save")
        page.wait_for_selector("#goal-form", state="detached", timeout=8000)
        page.wait_for_selector(".goal-card:not(.is-unset)")
        card = page.locator(".goal-card").inner_text()
        print("goal card after save:", " ".join(card.split()))
        assert "2023–2026 所有卷子" in card
        assert "1" in card and "/ 3" in card and "33%" in card
        page.screenshot(path=str(SHOTS / "tracker-filters-03-goal.png"))

        # editing a status updates the goal progress without another save
        row2 = page.locator("tbody tr[data-row-id]").nth(1)
        # find the S1 2024/to_fix row's status select by its visible value through evaluate
        target_id = page.evaluate(
            "() => Array.from(document.querySelectorAll('tbody tr[data-row-id]')).find(r => { const y=r.querySelector('select[data-field=year]'); return y && y.value==='2024'; })?.getAttribute('data-row-id')"
        )
        assert target_id, "S1 2024 row not found"
        page.select_option(f'tr[data-row-id="{target_id}"] select[data-field="status"]', "finished")
        page.wait_for_function("() => document.querySelector('.goal-card')?.textContent.includes('2 / 3')", timeout=8000)
        print("goal progress updated after status change")

        # manual target count and a month limit
        page.click(".goal-toolbar-btn")
        page.wait_for_selector("#goal-form")
        page.fill("#goal-target", "5")
        page.check('input[name="goal-month"][value="06"]')
        page.click("#goal-save")
        page.wait_for_selector("#goal-form", state="detached", timeout=8000)
        card = page.locator(".goal-card").inner_text()
        print("narrow/manual goal card:", " ".join(card.split())[:240])
        assert "目标 5 份" in card and "/ 5" in card and "06 月" in card
        assert "40%" in card
        page.screenshot(path=str(SHOTS / "tracker-filters-04-goal-manual.png"))

        # clear the goal again and confirm the unset prompt returns
        page.click(".goal-toolbar-btn")
        page.wait_for_selector("#goal-form")
        page.once("dialog", lambda dialog: dialog.accept())
        page.click("#goal-clear")
        page.wait_for_selector("#goal-form", state="detached", timeout=8000)
        page.wait_for_selector(".goal-card.is-unset")
        print("goal cleared")

        # mobile sanity
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_timeout(250)
        assert page.evaluate("document.documentElement.scrollWidth") <= 390 + 1
        page.screenshot(path=str(SHOTS / "tracker-filters-05-mobile.png"))

        print("console/page errors:", errors)
        assert not errors, errors
        print("TRACKER FILTER/GOAL UI CHECK PASSED")
        browser.close()
finally:
    server.shutdown()
    thread.join(timeout=3)
