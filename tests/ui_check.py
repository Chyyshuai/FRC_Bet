"""Headless Edge UI check for /private/ (does not touch the user's open browser).

Usage (password is never stored here):
  $env:PRIVATE_TEST_PASSWORD = '...'
  python tests/ui_check.py
Optional: PRIVATE_TEST_BASE (defaults to the public /private/ URL).
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / ".tools"))

from playwright.sync_api import sync_playwright

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
# Domain HTTPS is wired but ICP-blocked as of 2026-12-22; use the IP fallback
# until the filing is approved. Set PRIVATE_TEST_BASE to override.
BASE = os.environ.get("PRIVATE_TEST_BASE", "http://47.117.60.253/private/")
SHOTS = ROOT / "tests" / "shots"
SHOTS.mkdir(parents=True, exist_ok=True)

password = os.environ.get("PRIVATE_TEST_PASSWORD")
if not password:
    raise SystemExit("Set PRIVATE_TEST_PASSWORD (the current Private Space password) before running")


def wait_saved(page):
    page.wait_for_timeout(250)
    page.wait_for_function(
        "() => { const e = document.getElementById('save-state'); return e && e.textContent.trim() === '已保存'; }",
        timeout=8000,
    )


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=EDGE, headless=True)
    context = browser.new_context(viewport={"width": 1600, "height": 1000}, locale="zh-CN")
    page = context.new_page()
    errors = []
    page.on("console", lambda msg: errors.append(f"console.{msg.type}: {msg.text}") if msg.type == "error" else None)
    page.on("pageerror", lambda exc: errors.append(f"pageerror: {exc}"))

    page.goto(BASE, wait_until="networkidle")
    page.wait_for_selector("#login-password")
    page.evaluate("localStorage.setItem('frc-tracker-theme', 'light'); document.documentElement.setAttribute('data-theme', 'light');")
    page.screenshot(path=str(SHOTS / "01-login.png"))
    print("login title:", page.title())

    page.fill("#login-password", password)
    page.click("#login-btn")
    page.wait_for_selector(".page-title", timeout=10000)
    page.wait_for_timeout(300)
    assert page.locator(".page-title").inner_text() == "EDX"
    print("logged in:", page.title())
    page.screenshot(path=str(SHOTS / "02-edx-before.png"))

    nav_units = page.locator("a.nav-item.unit-item .nav-label").all_inner_texts()
    print("sidebar units:", nav_units)
    assert nav_units == ["S1", "M1", "D1", "FP3"], nav_units

    existing_ids = page.eval_on_selector_all(
        "tbody tr[data-row-id]", "els => els.map(e => e.getAttribute('data-row-id'))"
    )
    print("existing rows before test:", existing_ids)

    # create a row through the real UI; focus lands on the year input of the new row
    page.click(".toolbar [data-action='new-paper']")
    page.wait_for_function(
        "() => document.activeElement && document.activeElement.matches('select[data-field=\"year\"]')",
        timeout=8000,
    )
    pid = page.evaluate("document.activeElement.getAttribute('data-paper-id')")
    assert pid and pid not in existing_ids
    print("temporary test row id:", pid)

    def sel(field):
        return f'[data-paper-id="{pid}"][data-field="{field}"]'

    assert page.input_value(sel("status")) == "pending"  # new rows start as 待完成

    year_labels = page.locator(sel("year") + " option").all_inner_texts()
    assert year_labels == ["—", "2022", "2023", "2024", "2025", "2026", "2027"], year_labels
    page.select_option(sel("year"), "2024")
    wait_saved(page)

    assert page.locator(sel("month") + " option").count() == 4  # —, 01, 06, 10
    month_labels = page.locator(sel("month") + " option").all_inner_texts()
    assert month_labels == ["—", "01 · Jan", "06 · Jun", "10 · Oct"], month_labels
    page.select_option(sel("month"), "06")
    wait_saved(page)
    assert "month-06" in (page.get_attribute(sel("month"), "class") or "")
    light_month_bg = page.evaluate("(s) => getComputedStyle(document.querySelector(s)).backgroundColor", sel("month"))

    variant_labels = page.locator(sel("variant") + " option").all_inner_texts()
    print("variant options:", variant_labels)
    assert "A卷（国内卷）" in variant_labels
    page.select_option(sel("variant"), "regional_a")
    wait_saved(page)

    page.fill(sel("score"), "68/75")
    page.press(sel("score"), "Enter")
    wait_saved(page)
    page.fill(sel("completed_on"), "2026-12-20")
    page.locator(sel("completed_on")).press("Tab")
    wait_saved(page)
    page.select_option(sel("status"), "finished")
    wait_saved(page)

    assert page.input_value(sel("year")) == "2024"
    assert page.input_value(sel("month")) == "06"
    assert page.input_value(sel("variant")) == "regional_a"
    status_labels = page.locator(sel("status") + " option").all_inner_texts()
    assert status_labels == [
        "待完成 · Pending", "待批改 · To be marked", "批改中 · Marking",
        "待修正 · Under review", "已修正 · Corrected", "已完成 · Done",
    ], status_labels
    assert page.input_value(sel("status")) == "finished"
    # term_desc: the new 2024/06 row should be above any empty/older row
    first_row_id = page.get_attribute("tbody tr[data-row-id]", "data-row-id")
    assert first_row_id == pid, (first_row_id, pid)
    page.screenshot(path=str(SHOTS / "03-edx-one-row.png"))

    # dark theme: toggle, colours change, and the choice survives a reload
    page.click('[data-action="toggle-theme"]')
    page.wait_for_function("() => document.documentElement.getAttribute('data-theme') === 'dark'")
    dark_month_bg = page.evaluate("(s) => getComputedStyle(document.querySelector(s)).backgroundColor", sel("month"))
    assert light_month_bg != dark_month_bg, (light_month_bg, dark_month_bg)
    assert page.evaluate("localStorage.getItem('frc-tracker-theme')") == "dark"
    page.screenshot(path=str(SHOTS / "03b-edx-dark.png"))

    # open the detail drawer via the notes cell, edit status + notes, save
    page.click(f'tr[data-row-id="{pid}"] button.notes-button')
    page.wait_for_selector("#drawer-form")
    assert page.locator("#d-title").count() == 0  # name field is gone
    assert page.locator("#d-year").evaluate("el => el.tagName") == "SELECT"
    page.screenshot(path=str(SHOTS / "04-drawer-dark.png"))
    page.fill("#d-notes", "Review Q5 and Q9.\nRedo the vectors question tomorrow.")
    page.select_option("#d-status", "to_fix")
    page.click("#drawer-save")
    page.wait_for_function("() => !document.querySelector('#drawer-form')")
    wait_saved(page)
    assert page.input_value(sel("status")) == "to_fix"
    print("notes preview:", page.locator(f'tr[data-row-id="{pid}"] button.notes-button').inner_text()[:80])
    page.screenshot(path=str(SHOTS / "05-after-drawer-save.png"))

    # reload: session cookie and data should persist
    page.reload(wait_until="networkidle")
    page.wait_for_selector(".db-table")
    assert page.evaluate("document.documentElement.getAttribute('data-theme')") == "dark"
    assert page.input_value(sel("year")) == "2024"
    assert page.input_value(sel("month")) == "06"
    assert page.input_value(sel("variant")) == "regional_a"
    assert page.input_value(sel("score")) == "68/75"
    assert page.input_value(sel("completed_on")) == "2026-12-20"
    assert page.input_value(sel("status")) == "to_fix"
    print("after reload: values persisted")

    # switch to the S1 small table (the new row was created in S1)
    page.locator("a.nav-item.unit-item").first.click()
    page.wait_for_function("() => document.querySelector('.page-title')?.textContent === 'S1'")
    assert page.locator(f'tr[data-row-id="{pid}"]').count() == 1
    assert page.locator("thead th").count() == 8  # no Unit column; Year/Month/Paper + 3 + Notes + edit
    header_texts = page.locator("thead th").all_inner_texts()
    print("unit table headers:", header_texts)
    page.screenshot(path=str(SHOTS / "06-unit-s1.png"))

    # open the "new unit" dialog and cancel it (do not add test data to prod)
    page.click("[data-action='add-unit']")
    page.wait_for_selector("#unit-name-input")
    page.screenshot(path=str(SHOTS / "07-add-unit-dialog.png"))
    page.locator(".dialog [data-action='close-modal']").click()
    page.wait_for_function("() => !document.querySelector('#unit-name-input')")

    # back to EDX overview: search and status header filter work, test row is filtered out
    page.click("a.nav-item[href='#/edx']")
    page.wait_for_function("() => document.querySelector('.page-title')?.textContent === 'EDX'")
    page.fill("#search-input", "zzzz-no-match")
    page.wait_for_timeout(200)
    assert "没有符合条件的试卷" in page.locator("#table-shell").inner_text()
    page.click("[data-action='clear-filters']")
    page.wait_for_selector(".db-table")
    page.click('[data-action="column-filter"][data-col="status"]')
    page.wait_for_selector('.filter-panel[data-filter-panel="status"]')
    page.check('input[data-filter-option="status"][value="finished"]')
    page.wait_for_timeout(200)
    assert page.locator(f'tr[data-row-id="{pid}"]').count() == 0
    page.click(".filter-clear-all")
    page.wait_for_selector(f'tr[data-row-id="{pid}"]')

    # delete ONLY the test row with the new one-click row trash button + confirm dialog
    page.once("dialog", lambda dialog: dialog.accept())
    page.click(f'tr[data-row-id="{pid}"] .row-delete-btn')
    page.wait_for_timeout(500)
    assert page.locator(f'tr[data-row-id="{pid}"]').count() == 0
    remaining = page.eval_on_selector_all(
        "tbody tr[data-row-id]", "els => els.map(e => e.getAttribute('data-row-id'))"
    )
    assert sorted(remaining) == sorted(existing_ids), (remaining, existing_ids)
    print("remaining rows after cleanup:", remaining)
    page.screenshot(path=str(SHOTS / "08-back-to-before.png"))

    # mobile sanity: resize viewport, hamburger opens sidebar
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(200)
    assert page.locator(".mobile-topbar").is_visible()
    page.click("[data-action='toggle-sidebar']")
    page.wait_for_timeout(250)
    assert "sidebar-open" in page.get_attribute("#app-inner", "class")
    page.screenshot(path=str(SHOTS / "09-mobile.png"))

    print("console/page errors:", errors)
    assert not errors, errors
    print("UI CHECK PASSED - test row cleaned up")
    browser.close()
