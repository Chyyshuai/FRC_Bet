"""Headless Edge interaction test for the public /frc/ real-data replay demo."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / ".tools"))

from playwright.sync_api import sync_playwright

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
BASE = os.environ.get("FRC_DEMO_BASE", "https://shuibuxing.com.cn/frc/replay/")
SHOTS = ROOT / "tests" / "shots"
SHOTS.mkdir(parents=True, exist_ok=True)


def balance(page):
    return page.locator("#account-card .balance-num").inner_text().strip()


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=EDGE, headless=True)
    context = browser.new_context(viewport={"width": 1440, "height": 1100}, locale="zh-CN")
    page = context.new_page()
    errors = []
    page.on("console", lambda msg: errors.append(f"console.{msg.type}: {msg.text}") if msg.type == "error" else None)
    page.on("pageerror", lambda exc: errors.append(f"pageerror: {exc}"))

    page.goto(BASE, wait_until="networkidle")
    page.wait_for_selector("#account-card .balance-num")
    page.evaluate("localStorage.setItem('frc-tracker-theme', 'light'); localStorage.removeItem('frcbet-demo-v2');")
    page.reload(wait_until="networkidle")
    page.wait_for_selector("#account-card .balance-num")

    print("title:", page.title())
    assert "2026" in page.title() and "FRCBET" in page.title()
    assert page.evaluate("document.documentElement.getAttribute('data-theme')") == "light"
    assert balance(page) == "500"
    assert page.locator(".match-card").count() == 4
    assert page.locator("#account-card .account-sub").inner_text().find("0 / 74") != -1
    assert "2026 Shanghai Regional" in page.locator("#event-bar").inner_text()
    # CNGU1/CNGU2 are now correctly presented as two separate 2027 events, not rooms
    events_text = page.locator("#events-2027").inner_text()
    assert "CNGU1" in events_text and "Guangzhou Regional" in events_text
    assert "CNGU2" in events_text and "Tiangong Regional" in events_text
    assert page.locator('[data-action="set-room"]').count() == 0
    first_code = page.locator(".match-card .match-code").first.inner_text()
    assert first_code == "Q1", first_code
    page.screenshot(path=str(SHOTS / "frc-v2-01-initial.png"), full_page=True)

    # claim daily coins
    page.click('#account-card [data-action="claim"]')
    page.wait_for_timeout(150)
    assert balance(page) == "600"
    assert page.locator('#account-card [data-action="claim"]').is_disabled()
    print("claim ->", balance(page))

    # stake 50, bet Q1 BLUE (actual winner = blue), check locked odds
    page.click('#account-card [data-action="set-stake"][data-stake="50"]')
    page.wait_for_timeout(120)
    blue_odds = float(page.locator('.team-side.blue[data-match-id="1"] .odds-num').inner_text())
    red_odds = float(page.locator('.team-side.red[data-match-id="1"] .odds-num').inner_text())
    print("Q1 odds red/blue:", red_odds, blue_odds)
    assert abs(red_odds - 1.76) < 0.011 and abs(blue_odds - 2.31) < 0.011, (red_odds, blue_odds)
    page.click('.team-side.blue[data-match-id="1"]')
    page.wait_for_timeout(150)
    assert balance(page) == "550"
    assert page.locator('.team-side.blue[data-match-id="1"]').is_disabled()
    assert page.locator('.team-side.red[data-match-id="1"]').is_disabled()
    assert "已猜 蓝方 · 50 币" in page.locator('.match-card').first.inner_text()
    page.screenshot(path=str(SHOTS / "frc-v2-02-bet.png"), full_page=True)

    before = page.evaluate("JSON.parse(localStorage.getItem('frcbet-demo-v2'))")
    init_rating = before["ratings"]["6399"]

    # simulate Q1 -> actual TBA result is BLUE (232-204)
    page.click("#simulate-next")
    page.wait_for_function("() => document.querySelector('.match-card .match-code')?.textContent === 'Q2'")
    page.wait_for_timeout(150)
    payout = int(50 * blue_odds)
    expected = 550 + payout
    print("Q1 blue odds", blue_odds, "payout", payout, "balance", balance(page), "expected", expected)
    assert balance(page) == format(expected, ",")
    recent = page.locator("#recent-results").inner_text()
    assert "Q1" in recent and "蓝方胜" in recent and "232" in recent
    assert "返还" in recent
    state = page.evaluate("JSON.parse(localStorage.getItem('frcbet-demo-v2'))")
    assert state["cursor"] == 1
    assert state["bets"]["2026cnsh_qm1"]["status"] == "won"
    assert state["bets"]["2026cnsh_qm1"]["payout"] == payout
    assert abs(state["preds"]["2026cnsh_qm1"]["p"] - 0.5673) < 0.001
    assert state["ratings"]["6399"] > init_rating  # blue team rating updated after real result
    assert state["ratings"]["6941"] < before["ratings"]["6941"]
    assert page.locator(".match-card").count() == 4
    assert page.locator(".match-card .match-code").first.inner_text() == "Q2"
    sub_text = page.locator("#match-sub").inner_text()
    assert "1 / 74" in sub_text and "第 2–5 场" in sub_text, sub_text
    page.screenshot(path=str(SHOTS / "frc-v2-03-settled-q1.png"), full_page=True)

    # Q2: actual winner is blue. Bet RED 50 -> lose. (odds ~3.54)
    red2 = float(page.locator('.team-side.red[data-match-id="2"] .odds-num').inner_text())
    print("Q2 red odds:", red2)
    page.click('.team-side.red[data-match-id="2"]')
    page.wait_for_timeout(120)
    bal_after_bet = int(balance(page).replace(",", ""))
    assert bal_after_bet == expected - 50
    page.click("#simulate-next")
    page.wait_for_function("() => document.querySelector('.match-card .match-code')?.textContent === 'Q3'")
    page.wait_for_timeout(150)
    assert int(balance(page).replace(",", "")) == bal_after_bet  # lost stake, no payout
    state = page.evaluate("JSON.parse(localStorage.getItem('frcbet-demo-v2'))")
    assert state["cursor"] == 2
    assert state["bets"]["2026cnsh_qm2"]["status"] == "lost"
    assert state["bets"]["2026cnsh_qm2"]["payout"] == 0
    assert "未猜中" in page.locator("#recent-results").inner_text() or "没猜中" in page.locator("#toast-root").inner_text()
    # scorecard shows two settled matches and a Brier number
    assert "已回放 2 / 74" in page.locator("#scorecard").inner_text()
    score_text = page.locator("#scorecard").inner_text()
    assert "0.201" in score_text and "0.199" in score_text, score_text

    # dark theme + reload: state and theme persist
    page.click("#theme-toggle")
    page.wait_for_function("() => document.documentElement.getAttribute('data-theme') === 'dark'")
    page.wait_for_timeout(150)
    page.screenshot(path=str(SHOTS / "frc-v2-04-dark.png"), full_page=True)
    page.reload(wait_until="networkidle")
    page.wait_for_selector("#account-card .balance-num")
    assert page.evaluate("document.documentElement.getAttribute('data-theme')") == "dark"
    assert balance(page) == format(bal_after_bet, ",")
    assert page.locator(".match-card .match-code").first.inner_text() == "Q3"
    print("reload persisted balance:", balance(page))

    # reset -> fresh replay, Q1 again, claim available
    page.once("dialog", lambda dialog: dialog.accept())
    page.click('[data-action="reset"]')
    page.wait_for_timeout(250)
    assert balance(page) == "500"
    assert page.locator(".match-card .match-code").first.inner_text() == "Q1"
    assert page.locator('#account-card [data-action="claim"]').is_enabled()
    state = page.evaluate("JSON.parse(localStorage.getItem('frcbet-demo-v2'))")
    assert state["cursor"] == 0 and state["bets"] == {}
    print("reset ->", balance(page))

    # mobile sanity: no horizontal overflow
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(200)
    overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    print("mobile horizontal overflow px:", overflow)
    assert overflow <= 1, overflow
    page.screenshot(path=str(SHOTS / "frc-v2-05-mobile.png"), full_page=False)

    print("console/page errors:", errors)
    assert not errors, errors
    print("FRC DEMO V2 UI CHECK PASSED")
    browser.close()
