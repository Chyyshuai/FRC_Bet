"""Headless Edge end-to-end check for FRCBET Live.

Starts a throwaway Flask server with a temporary SQLite database and a fake
clock, then checks registration, automatic window, pick persistence, hourly
settlement, leaderboard and responsive layout.  It never touches the live
server's data.  Run:  python tests/ui_check_frc_game.py
"""
import os
import sys
import tempfile
import threading
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / ".tools"))
sys.path.insert(0, str(ROOT / "apps" / "frc-game"))

tmp = tempfile.mkdtemp(prefix="frc-game-ui-")
os.environ["FRC_GAME_DATA_DIR"] = tmp
os.environ["FRC_GAME_NOW"] = "2027-03-11T01:00:00Z"
os.environ["FRC_GAME_COOKIE_PATH"] = "/"
os.environ["FRC_GAME_COOKIE_SECURE"] = "0"

import app as m  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

EVENT_KEY = "2027cngu1"
BASE = "http://127.0.0.1:8137/"
SHOTS = ROOT / "tests" / "shots"
SHOTS.mkdir(parents=True, exist_ok=True)
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


def ts(iso):
    return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp())


def seed():
    con = m._connect()
    m._upsert_event(
        con,
        {
            "key": EVENT_KEY, "year": 2027, "code": "CNGU1", "name": "Guangzhou Regional",
            "location": "Guangzhou, GD China", "start_date": "2027-03-11",
            "end_date": "2027-03-14", "week": 2, "registered": 34,
            "url": "https://frc-events.firstinspires.org/2027/CNGU1",
        },
        ts("2027-03-11T00:00:00Z"),
    )
    for short, code, when in [
        ("q1", "Q1", "2027-03-11T01:30:00Z"),
        ("q2", "Q2", "2027-03-11T04:30:00Z"),
        ("q3", "Q3", "2027-03-11T00:30:00Z"),
        ("q4", "Q4", "2027-03-11T02:45:00Z"),
    ]:
        m._upsert_match(
            con,
            {
                "key": f"{EVENT_KEY}_{short}", "event_key": EVENT_KEY, "stage": "qual",
                "match_number": int(short[1:]), "code": code, "label": f"Qualification {short[1:]}",
                "red": [1, 2, 3], "blue": [4, 5, 6], "scheduled_time": ts(when),
                "red_score": None, "blue_score": None, "winner": None,
            },
            ts("2027-03-11T00:00:00Z"),
        )
    for number, nickname in [(1, "Alpha"), (2, "Beta"), (3, "Gamma"), (4, "Delta"), (5, "Epsilon"), (6, "Zeta")]:
        m._upsert_team(con, {"number": number, "nickname": nickname, "name": nickname + " School"}, ts("2027-03-11T00:00:00Z"))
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


seed()
server = make_server("127.0.0.1", 8137, m.app, threaded=True)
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
        page.wait_for_function("() => document.getElementById('hero-open-count').textContent === '2'")
        assert page.locator(".match-card").count() == 2, page.locator(".match-card").count()
        assert "Q1" in page.locator("#window-matches").inner_text()
        assert "Alpha" in page.locator("#window-matches .side-names").first.inner_text()
        print("guest window:", page.locator(".match-card .match-code").all_inner_texts())
        page.screenshot(path=str(SHOTS / "frc-live-01-guest.png"))

        # clicking a pick while logged out opens the auth modal
        page.click('.side-button.red[data-match-key="2027cngu1_q1"]')
        page.wait_for_selector("#auth-modal:not([hidden])")
        page.wait_for_selector("#auth-username")
        print("login modal opened from pick")

        # switch to registration, sign up, get logged in automatically
        page.click('#auth-switch [data-mode="register"]')
        page.fill("#auth-username", "E2E_Alice")
        page.fill("#auth-password", "e2e-strong-pass")
        page.screenshot(path=str(SHOTS / "frc-live-02-register-modal.png"))
        page.click("#auth-submit")
        page.wait_for_selector("#auth-modal", state="hidden", timeout=10000)
        page.wait_for_function("() => document.querySelector('#auth-area')?.textContent.includes('E2E_Alice')")
        print("registered and logged in through UI")

        # predict Q1 red, then switch to blue before the lock, then reload
        card = '.match-card[data-match-key="2027cngu1_q1"]'
        page.click(card + ' .side-button.red')
        page.wait_for_selector(card + ' .side-button.red.is-picked', timeout=8000)
        page.click(card + ' .side-button.blue')
        page.wait_for_selector(card + ' .side-button.blue.is-picked', timeout=8000)
        page.reload(wait_until="networkidle")
        page.wait_for_selector(card + ' .side-button.blue.is-picked', timeout=8000)
        assert "E2E_Alice" in page.locator("#auth-area").inner_text()
        print("pick persisted across reload")

        # dark theme persists across reload too
        page.click("#theme-toggle")
        page.wait_for_function("() => document.documentElement.getAttribute('data-theme') === 'dark'")
        page.reload(wait_until="networkidle")
        page.wait_for_function("() => document.documentElement.getAttribute('data-theme') === 'dark'")
        print("dark theme persisted")

        # Switch Q1 to the winning side, settle it via the worker, then reload.
        if page.locator(card + ' .side-button.blue.is-picked').count():
            page.click(card + ' .side-button.red')
            page.wait_for_selector(card + ' .side-button.red.is-picked', timeout=8000)
        finish("q1", 232, 204, "red")
        os.environ["FRC_GAME_NOW"] = "2027-03-11T02:30:00Z"
        con = m._connect()
        res = m.settle_now(con, ts("2027-03-11T02:30:00Z"))
        con.close()
        assert res["predictions_settled"] == 1, res
        page.reload(wait_until="networkidle")
        page.wait_for_function("() => document.querySelector('#me-panel')?.textContent.includes('1')")
        assert "E2E_Alice" in page.locator("#leaderboard-table").inner_text()
        assert "1" in page.locator('.leader-row[data-user-id="1"] .leader-points').inner_text()
        assert "猜中" in page.locator("#recent-wrap").inner_text()
        print("leaderboard after settlement:", page.locator("#leaderboard-table").inner_text().replace("\n", " | "))

        # per-event leaderboard tab works
        page.click('[data-action="leader-scope"][data-scope="2027cngu1"]')
        page.wait_for_function("() => document.querySelector('#leaderboard-head')?.textContent.includes('CNGU1') && document.querySelector('#leaderboard-table').textContent.includes('E2E_Alice')")
        assert "CNGU1" in page.locator("#leaderboard-head").inner_text()
        page.screenshot(path=str(SHOTS / "frc-live-03-leaderboard.png"))

        # mobile layout: no horizontal overflow, modal usable
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_timeout(250)
        sw = page.evaluate("document.documentElement.scrollWidth")
        iw = page.evaluate("window.innerWidth")
        assert sw <= iw + 1, (sw, iw)
        page.screenshot(path=str(SHOTS / "frc-live-04-mobile.png"))

        # empty window after the next match has started
        page.set_viewport_size({"width": 1440, "height": 1000})
        os.environ["FRC_GAME_NOW"] = "2027-03-11T05:30:00Z"
        page.reload(wait_until="networkidle")
        page.wait_for_selector("#window-empty:not([hidden])")
        assert "接下来两小时没有可预测的比赛" in page.locator("#window-empty").inner_text()
        assert "CNGU1" in page.locator("#window-empty").inner_text()
        print("empty-window state shown")

        print("console/page errors:", errors)
        assert not errors, errors
        print("FRC LIVE UI CHECK PASSED")
        browser.close()
finally:
    server.shutdown()
    thread.join(timeout=3)
