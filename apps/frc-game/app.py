#!/usr/bin/env python3
"""FRCBET Live — a small FRC match prediction game.

Flask + SQLite.  The web app serves the prediction UI and JSON API; the
scheduled worker commands (``sync`` / ``settle``) talk to the public FRC
Events website and settle predictions.  See README.md for deployment.
"""
from __future__ import annotations

import hmac
import json
import os
import re
import secrets
import sqlite3
import sys
import threading
import time
from datetime import date, datetime, time as dt_time, timedelta, timezone
from functools import wraps
from zoneinfo import ZoneInfo

from flask import Flask, g, jsonify, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("FRC_GAME_DATA_DIR") or os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "frcbet.db")
SECRET_PATH = os.path.join(DATA_DIR, "secret_key")

EVENT_TZ = ZoneInfo("Asia/Shanghai")
WINDOW_SECONDS = 2 * 60 * 60
DAILY_BONUS = 0  # kept as a named constant for documentation; the game is points-only
SCORE_CORRECT = 1

USERNAME_RE = re.compile(r"^[A-Za-z0-9_\-\u4e00-\u9fff]{3,24}$")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    key TEXT PRIMARY KEY,
    year INTEGER NOT NULL,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    location TEXT NOT NULL DEFAULT '',
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    week INTEGER,
    registered INTEGER,
    url TEXT NOT NULL DEFAULT '',
    updated_at INTEGER NOT NULL,
    finalized_at INTEGER
);
CREATE TABLE IF NOT EXISTS matches (
    key TEXT PRIMARY KEY,
    event_key TEXT NOT NULL REFERENCES events(key) ON DELETE CASCADE,
    stage TEXT NOT NULL,
    match_number INTEGER NOT NULL,
    code TEXT NOT NULL,
    label TEXT NOT NULL,
    red_1 INTEGER NOT NULL,
    red_2 INTEGER NOT NULL,
    red_3 INTEGER NOT NULL,
    blue_1 INTEGER NOT NULL,
    blue_2 INTEGER NOT NULL,
    blue_3 INTEGER NOT NULL,
    scheduled_time INTEGER,
    red_score INTEGER,
    blue_score INTEGER,
    winner TEXT,
    updated_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_matches_event ON matches(event_key);
CREATE INDEX IF NOT EXISTS idx_matches_time ON matches(scheduled_time);
CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    match_key TEXT NOT NULL REFERENCES matches(key) ON DELETE CASCADE,
    picked_side TEXT NOT NULL CHECK (picked_side IN ('red', 'blue')),
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'won', 'lost', 'void')),
    points INTEGER NOT NULL DEFAULT 0,
    settled_at INTEGER,
    UNIQUE (user_id, match_key)
);
CREATE INDEX IF NOT EXISTS idx_predictions_user ON predictions(user_id);
CREATE INDEX IF NOT EXISTS idx_predictions_match ON predictions(match_key);
CREATE TABLE IF NOT EXISTS settlements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    finished_at INTEGER NOT NULL,
    predictions_settled INTEGER NOT NULL DEFAULT 0,
    events_finalized INTEGER NOT NULL DEFAULT 0,
    note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS event_final_standings (
    event_key TEXT NOT NULL REFERENCES events(key) ON DELETE CASCADE,
    rank INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    username TEXT NOT NULL,
    points INTEGER NOT NULL,
    correct INTEGER NOT NULL,
    total INTEGER NOT NULL,
    accuracy REAL NOT NULL,
    finalized_at INTEGER NOT NULL,
    PRIMARY KEY (event_key, user_id)
);
CREATE TABLE IF NOT EXISTS sync_state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS teams (
    number INTEGER PRIMARY KEY,
    nickname TEXT NOT NULL DEFAULT '',
    name TEXT NOT NULL DEFAULT '',
    updated_at INTEGER NOT NULL
);
"""


def _env_flag(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() not in {"0", "false", "no", "off", ""}


def now_ts() -> int:
    """Current UTC epoch; ``FRC_GAME_NOW`` is a testing-only time override."""
    override = os.environ.get("FRC_GAME_NOW")
    if override:
        override = override.strip()
        if re.fullmatch(r"\d+", override):
            return int(override)
        return int(datetime.fromisoformat(override.replace("Z", "+00:00")).timestamp())
    return int(time.time())


def _local_date(ts: int) -> date:
    return datetime.fromtimestamp(ts, tz=EVENT_TZ).date()


def _event_start_ts(day: date) -> int:
    return int(datetime.combine(day, dt_time.min, tzinfo=EVENT_TZ).timestamp())


def _event_end_ts(day: date) -> int:
    return int(datetime.combine(day, dt_time(23, 59, 59), tzinfo=EVENT_TZ).timestamp())


def _load_secret_key() -> str:
    os.makedirs(DATA_DIR, exist_ok=True)
    try:
        with open(SECRET_PATH, "r", encoding="utf-8") as f:
            key = f.read().strip()
        if key:
            return key
    except FileNotFoundError:
        pass
    key = secrets.token_hex(32)
    fd = os.open(SECRET_PATH, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(key)
    return key


def _connect() -> sqlite3.Connection:
    os.makedirs(DATA_DIR, exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA busy_timeout = 5000")
    return con


def init_db() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.execute("PRAGMA journal_mode = WAL")
    con.executescript(SCHEMA)
    con.commit()
    con.close()


app = Flask(__name__)
app.config.update(
    SECRET_KEY=_load_secret_key(),
    SESSION_COOKIE_NAME="frcbet_session",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    # Production is served at https://<domain>/frc/ after TLS is available.
    # Before TLS, the systemd unit sets FRC_GAME_COOKIE_SECURE=0 for the
    # temporary HTTP-by-IP access path.  Local tests do the same.
    SESSION_COOKIE_SECURE=_env_flag("FRC_GAME_COOKIE_SECURE", True),
    SESSION_COOKIE_PATH=os.environ.get("FRC_GAME_COOKIE_PATH", "/frc"),
    PERMANENT_SESSION_LIFETIME=timedelta(days=30),
    MAX_CONTENT_LENGTH=64 * 1024,
)
app.json.ensure_ascii = False


def db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = _connect()
    return g.db


@app.teardown_appcontext
def close_db(_exc=None):
    con = g.pop("db", None)
    if con is not None:
        con.close()


# ---------------------------------------------------------------------------
# Authentication, CSRF and small helpers
# ---------------------------------------------------------------------------

_login_lock = threading.Lock()
_login_failures: dict[str, list[float]] = {}
LOGIN_MAX_FAILURES = 8
LOGIN_WINDOW_SECONDS = 300


def client_ip() -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.remote_addr or "unknown"


def json_error(message: str, code: int = 400):
    resp = jsonify(ok=False, error=message)
    resp.status_code = code
    return resp


def current_user():
    uid = session.get("uid")
    if not uid:
        return None
    row = db().execute("SELECT id, username, created_at FROM users WHERE id = ?", (uid,)).fetchone()
    if row is None:
        session.clear()
        return None
    return row


@app.before_request
def csrf_guard():
    if not request.path.startswith("/api/"):
        return None
    if request.method not in {"POST", "PATCH", "PUT", "DELETE"}:
        return None
    if request.path in {"/api/login", "/api/register"}:
        return None
    if current_user() is None:
        return json_error("请先登录", 401)
    sent = request.headers.get("X-CSRF-Token", "")
    wanted = str(session.get("csrf", ""))
    if not sent or not wanted or not hmac.compare_digest(sent, wanted):
        return json_error("安全校验失败，请刷新页面后重试", 403)
    return None


@app.after_request
def security_headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"
    )
    if request.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


def require_auth(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if current_user() is None:
            return json_error("请先登录", 401)
        return fn(*args, **kwargs)

    return wrapper


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/health")
def api_health():
    return jsonify(ok=True, app="frcbet-live")


@app.get("/api/me")
def api_me():
    user = current_user()
    if user is None:
        return jsonify(ok=True, authenticated=False)
    return jsonify(
        ok=True,
        authenticated=True,
        user={"id": user["id"], "username": user["username"]},
        csrf=session.get("csrf", ""),
    )


def _validate_username(value) -> str:
    if not isinstance(value, str):
        raise ValueError("用户名格式不正确")
    username = value.strip()
    if not USERNAME_RE.fullmatch(username):
        raise ValueError("用户名需为 3–24 位中文、字母、数字、下划线或短横线")
    return username


@app.post("/api/register")
def api_register():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return json_error("请求格式不正确")
    try:
        username = _validate_username(data.get("username"))
    except ValueError as exc:
        return json_error(str(exc))
    password = data.get("password")
    if not isinstance(password, str) or len(password) < 8:
        return json_error("密码至少 8 位")
    if len(password) > 200:
        return json_error("密码太长了")
    con = db()
    try:
        cur = con.execute(
            "INSERT INTO users(username, password_hash, created_at) VALUES (?, ?, ?)",
            (username, generate_password_hash(password), now_ts()),
        )
        con.commit()
    except sqlite3.IntegrityError:
        return json_error("这个用户名已经被注册了", 409)
    session.clear()
    session.permanent = True
    session["uid"] = cur.lastrowid
    session["csrf"] = secrets.token_urlsafe(32)
    return jsonify(
        ok=True,
        user={"id": cur.lastrowid, "username": username},
        csrf=session["csrf"],
    ), 201


@app.post("/api/login")
def api_login():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return json_error("请求格式不正确")
    username = data.get("username")
    password = data.get("password")
    if not isinstance(username, str) or not isinstance(password, str):
        return json_error("请输入用户名和密码")
    username = username.strip()
    ip = client_ip()
    now = time.time()
    with _login_lock:
        recent = [t for t in _login_failures.get(ip, []) if now - t < LOGIN_WINDOW_SECONDS]
        if recent:
            _login_failures[ip] = recent
        else:
            _login_failures.pop(ip, None)
        if len(recent) >= LOGIN_MAX_FAILURES:
            wait = int(LOGIN_WINDOW_SECONDS - (now - recent[0])) + 1
            return json_error(f"尝试次数过多，请 {wait} 秒后再试", 429)
    row = db().execute(
        "SELECT id, username, password_hash FROM users WHERE username = ? COLLATE NOCASE",
        (username,),
    ).fetchone()
    if row is None or not check_password_hash(row["password_hash"], password):
        with _login_lock:
            _login_failures.setdefault(ip, []).append(now)
        return json_error("用户名或密码不对", 401)
    with _login_lock:
        _login_failures.pop(ip, None)
    session.clear()
    session.permanent = True
    session["uid"] = row["id"]
    session["csrf"] = secrets.token_urlsafe(32)
    return jsonify(
        ok=True,
        user={"id": row["id"], "username": row["username"]},
        csrf=session["csrf"],
    )


@app.post("/api/logout")
def api_logout():
    session.clear()
    return jsonify(ok=True)


# ---------------------------------------------------------------------------
# Data access / leaderboard
# ---------------------------------------------------------------------------


def _event_phase(ev: sqlite3.Row, now: int) -> str:
    if ev["finalized_at"] is not None:
        return "final"
    start = _event_start_ts(date.fromisoformat(ev["start_date"]))
    end = _event_end_ts(date.fromisoformat(ev["end_date"]))
    if now < start:
        return "upcoming"
    if now <= end:
        return "live"
    return "ended"


def _event_dict(ev: sqlite3.Row, now: int, match_stats: dict | None = None) -> dict:
    stats = (match_stats or {}).get(ev["key"], {})
    return {
        "key": ev["key"],
        "year": ev["year"],
        "code": ev["code"],
        "name": ev["name"],
        "location": ev["location"],
        "start_date": ev["start_date"],
        "end_date": ev["end_date"],
        "week": ev["week"],
        "registered": ev["registered"],
        "url": ev["url"],
        "tba_url": f"https://www.thebluealliance.com/event/{ev['key']}",
        "phase": _event_phase(ev, now),
        "finalized": ev["finalized_at"] is not None,
        "finalized_at": ev["finalized_at"],
        "total_matches": stats.get("total", 0),
        "completed_matches": stats.get("completed", 0),
        "next_match_time": stats.get("next_time"),
    }


def _match_dict(row: sqlite3.Row) -> dict:
    """Turn a joined match row into JSON for the browser."""
    return {
        "key": row["key"],
        "event_key": row["event_key"],
        "event_code": row["event_code"],
        "event_name": row["event_name"],
        "stage": row["stage"],
        "match_number": row["match_number"],
        "code": row["code"],
        "label": row["label"],
        "red": [row["red_1"], row["red_2"], row["red_3"]],
        "blue": [row["blue_1"], row["blue_2"], row["blue_3"]],
        "scheduled_time": row["scheduled_time"],
        "red_score": row["red_score"],
        "blue_score": row["blue_score"],
        "winner": row["winner"],
        "picked_side": row["picked_side"] if "picked_side" in row.keys() else None,
        "prediction_status": row["prediction_status"] if "prediction_status" in row.keys() else None,
        "prediction_points": row["prediction_points"] if "prediction_points" in row.keys() else None,
    }


MATCH_SELECT = """
SELECT m.*, e.code AS event_code, e.name AS event_name,
       p.picked_side AS picked_side,
       p.status AS prediction_status,
       p.points AS prediction_points
FROM matches m
JOIN events e ON e.key = m.event_key
LEFT JOIN predictions p ON p.match_key = m.key AND p.user_id = ?
"""


def _match_stats(con: sqlite3.Connection) -> dict:
    out: dict[str, dict] = {}
    for row in con.execute(
        "SELECT event_key, COUNT(*) AS total, "
        "SUM(CASE WHEN winner IS NOT NULL THEN 1 ELSE 0 END) AS completed "
        "FROM matches GROUP BY event_key"
    ):
        out[row["event_key"]] = {"total": row["total"], "completed": row["completed"] or 0, "next_time": None}
    now = now_ts()
    for row in con.execute(
        "SELECT event_key, MIN(scheduled_time) AS next_time FROM matches "
        "WHERE winner IS NULL AND scheduled_time IS NOT NULL AND scheduled_time > ? "
        "GROUP BY event_key",
        (now,),
    ):
        if row["event_key"] in out:
            out[row["event_key"]]["next_time"] = row["next_time"]
    return out


def _events_payload(con: sqlite3.Connection, now: int) -> list[dict]:
    stats = _match_stats(con)
    return [
        _event_dict(ev, now, stats)
        for ev in con.execute("SELECT * FROM events ORDER BY start_date ASC, key ASC").fetchall()
    ]


def _teams_payload(con: sqlite3.Connection) -> dict:
    """Team names from TBA, keyed by team number as a string for the browser."""
    return {
        str(row["number"]): {"nickname": row["nickname"], "name": row["name"]}
        for row in con.execute("SELECT number, nickname, name FROM teams ORDER BY number")
    }


def _leaderboard_from_predictions(con: sqlite3.Connection, event_key: str | None) -> list[dict]:
    """Compute the live board from already-settled (non-void) predictions.

    Points: one per correct pick.  Ties: accuracy, then correct count, then
    earlier registration, then user id (deterministic).
    """
    sql = (
        "SELECT u.id AS user_id, u.username AS username, u.created_at AS created_at, p.points AS points, "
        "p.status AS status "
        "FROM predictions p JOIN users u ON u.id = p.user_id "
        "JOIN matches m ON m.key = p.match_key "
        "WHERE p.status IN ('won', 'lost')"
    )
    params: list = []
    if event_key:
        sql += " AND m.event_key = ?"
        params.append(event_key)
    tally: dict[int, dict] = {}
    for row in con.execute(sql, params):
        rec = tally.setdefault(
            int(row["user_id"]),
            {
                "user_id": int(row["user_id"]),
                "username": row["username"],
                "points": 0,
                "correct": 0,
                "total": 0,
                "_created_at": int(row["created_at"]),
            },
        )
        rec["points"] += int(row["points"] or 0)
        rec["total"] += 1
        if row["status"] == "won":
            rec["correct"] += 1
    rows = []
    for rec in tally.values():
        if rec["total"] <= 0:
            continue
        rec["accuracy"] = rec["correct"] / rec["total"]
        rows.append(rec)
    rows.sort(
        key=lambda r: (
            -r["points"],
            -r["accuracy"],
            -r["correct"],
            r["_created_at"],
            r["user_id"],
        )
    )
    for i, rec in enumerate(rows, 1):
        rec["rank"] = i
        rec.pop("_created_at", None)
    return rows


def _leaderboard(con: sqlite3.Connection, event_key: str | None, event_row=None) -> dict:
    """Return the selected board; finalized event boards come from snapshots."""
    if event_key:
        if event_row is None:
            event_row = con.execute("SELECT * FROM events WHERE key = ?", (event_key,)).fetchone()
        if event_row is None:
            raise ValueError("找不到这场赛事")
        if event_row["finalized_at"] is not None:
            rows = [
                {
                    "rank": r["rank"],
                    "user_id": r["user_id"],
                    "username": r["username"],
                    "points": r["points"],
                    "correct": r["correct"],
                    "total": r["total"],
                    "accuracy": r["accuracy"],
                }
                for r in con.execute(
                    "SELECT * FROM event_final_standings WHERE event_key = ? ORDER BY rank ASC",
                    (event_key,),
                )
            ]
            return {
                "scope": event_key,
                "kind": "event",
                "event_key": event_key,
                "title": f"{event_row['code']} · {event_row['name']}",
                "is_final": True,
                "finalized_at": event_row["finalized_at"],
                "rows": rows,
            }
        rows = _leaderboard_from_predictions(con, event_key)
        return {
            "scope": event_key,
            "kind": "event",
            "event_key": event_key,
            "title": f"{event_row['code']} · {event_row['name']}",
            "is_final": False,
            "finalized_at": None,
            "rows": rows,
        }
    return {
        "scope": "all",
        "kind": "overall",
        "event_key": None,
        "title": "总榜 · 全部赛事",
        "is_final": False,
        "finalized_at": None,
        "rows": _leaderboard_from_predictions(con, None),
    }


def _user_stats(con: sqlite3.Connection, uid: int) -> dict:
    row = con.execute(
        "SELECT COALESCE(SUM(p.points), 0) AS points, "
        "SUM(CASE WHEN p.status = 'won' THEN 1 ELSE 0 END) AS correct, "
        "SUM(CASE WHEN p.status IN ('won', 'lost') THEN 1 ELSE 0 END) AS total, "
        "SUM(CASE WHEN p.status = 'pending' THEN 1 ELSE 0 END) AS pending "
        "FROM predictions p WHERE p.user_id = ?",
        (uid,),
    ).fetchone()
    points = int(row["points"] or 0)
    correct = int(row["correct"] or 0)
    total = int(row["total"] or 0)
    board = _leaderboard_from_predictions(con, None)
    rank = next((r["rank"] for r in board if r["user_id"] == uid), None)
    return {
        "points": points,
        "correct": correct,
        "total": total,
        "pending": int(row["pending"] or 0),
        "accuracy": (correct / total) if total else None,
        "rank": rank,
    }


def build_state(event_scope: str | None = None) -> dict:
    now = now_ts()
    con = db()
    user = current_user()
    uid = int(user["id"]) if user is not None else 0
    events = _events_payload(con, now)

    window_end = now + WINDOW_SECONDS
    wrows = con.execute(
        MATCH_SELECT
        + " WHERE m.winner IS NULL AND m.scheduled_time IS NOT NULL AND m.scheduled_time > ? AND m.scheduled_time <= ?"
        " ORDER BY m.scheduled_time ASC, m.key ASC",
        (uid, now, window_end),
    ).fetchall()
    window_matches = [_match_dict(r) for r in wrows]

    next_row = con.execute(
        MATCH_SELECT
        + " WHERE m.winner IS NULL AND m.scheduled_time IS NOT NULL AND m.scheduled_time > ?"
        " ORDER BY m.scheduled_time ASC, m.key ASC LIMIT 1",
        (uid, window_end),
    ).fetchone()

    recent_rows = con.execute(
        MATCH_SELECT
        + " WHERE m.winner IS NOT NULL ORDER BY COALESCE(m.scheduled_time, 0) DESC, m.key DESC LIMIT 8",
        (uid,),
    ).fetchall()
    recent = [_match_dict(r) for r in recent_rows]

    event_row = None
    if event_scope:
        event_row = con.execute("SELECT * FROM events WHERE key = ?", (event_scope,)).fetchone()
        if event_row is None:
            event_scope = None
    board = _leaderboard(con, event_scope, event_row)

    last_settlement_row = con.execute(
        "SELECT * FROM settlements ORDER BY id DESC LIMIT 1"
    ).fetchone()
    last_settlement = None
    if last_settlement_row is not None:
        last_settlement = {
            "finished_at": last_settlement_row["finished_at"],
            "predictions_settled": last_settlement_row["predictions_settled"],
            "events_finalized": last_settlement_row["events_finalized"],
        }

    # Pick a sensible event for "下一场" even before the schedule has matches.
    next_event = None
    for ev in events:
        if ev["phase"] in ("live", "upcoming"):
            next_event = ev
            break
    if next_event is None:
        for ev in events:
            if ev["phase"] == "ended":
                next_event = ev
                break

    return {
        "ok": True,
        "now": now,
        "window_seconds": WINDOW_SECONDS,
        "window_start": now,
        "window_end": window_end,
        "user": (
            {"id": user["id"], "username": user["username"], "csrf": session.get("csrf", "")}
            if user is not None
            else None
        ),
        "events": events,
        "teams": _teams_payload(con),
        "next_event": next_event,
        "window_matches": window_matches,
        "next_match": _match_dict(next_row) if next_row is not None else None,
        "recent": recent,
        "leaderboard": board,
        "my_stats": _user_stats(con, uid) if user is not None else None,
        "last_settlement": last_settlement,
    }


@app.get("/api/state")
def api_state():
    scope = (request.args.get("event") or "").strip() or None
    return jsonify(build_state(scope))


@app.get("/api/leaderboard")
def api_leaderboard():
    scope = (request.args.get("event") or "").strip() or None
    con = db()
    ev = None
    if scope:
        ev = con.execute("SELECT * FROM events WHERE key = ?", (scope,)).fetchone()
        if ev is None:
            return json_error("找不到这场赛事", 404)
    return jsonify(ok=True, leaderboard=_leaderboard(con, scope, ev))


@app.post("/api/predictions")
@require_auth
def api_predict():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return json_error("请求格式不正确")
    match_key = data.get("match_key")
    side = data.get("side")
    if not isinstance(match_key, str) or side not in ("red", "blue"):
        return json_error("预测内容不正确")
    now = now_ts()
    con = db()
    match = con.execute(
        "SELECT m.*, e.code AS event_code FROM matches m JOIN events e ON e.key = m.event_key "
        "WHERE m.key = ?",
        (match_key,),
    ).fetchone()
    if match is None:
        return json_error("找不到这场比赛", 404)
    if match["scheduled_time"] is None:
        return json_error("这场比赛的官方开赛时间还没有公布", 409)
    if match["scheduled_time"] <= now:
        return json_error("这场比赛已经开赛，预测已锁定", 409)
    if match["scheduled_time"] > now + WINDOW_SECONDS:
        return json_error("这场比赛还没有进入开赛前 2 小时的预测窗口", 409)
    if match["winner"] is not None:
        return json_error("这场比赛已经结算", 409)
    uid = current_user()["id"]
    existing = con.execute(
        "SELECT id, status FROM predictions WHERE user_id = ? AND match_key = ?",
        (uid, match_key),
    ).fetchone()
    if existing is not None and existing["status"] != "pending":
        return json_error("这场比赛已经结算，不能再改了", 409)
    if existing is None:
        con.execute(
            "INSERT INTO predictions(user_id, match_key, picked_side, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (uid, match_key, side, now, now),
        )
    else:
        con.execute(
            "UPDATE predictions SET picked_side = ?, updated_at = ? WHERE id = ?",
            (side, now, existing["id"]),
        )
    con.commit()
    return jsonify(ok=True, match_key=match_key, side=side)


# ---------------------------------------------------------------------------
# Sync + settlement worker commands (hourly systemd timers call these)
# ---------------------------------------------------------------------------


def _upsert_event(con: sqlite3.Connection, ev: dict, now: int) -> None:
    con.execute(
        "INSERT INTO events(key, year, code, name, location, start_date, end_date, week, registered, url, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
        "ON CONFLICT(key) DO UPDATE SET year=excluded.year, code=excluded.code, name=excluded.name, "
        "location=excluded.location, start_date=excluded.start_date, end_date=excluded.end_date, "
        "week=excluded.week, registered=excluded.registered, url=excluded.url, updated_at=excluded.updated_at",
        (
            ev["key"], ev["year"], ev["code"], ev["name"], ev["location"],
            ev["start_date"], ev["end_date"], ev["week"], ev["registered"], ev["url"], now,
        ),
    )


def _upsert_match(con: sqlite3.Connection, m: dict, now: int) -> None:
    con.execute(
        "INSERT INTO matches(key, event_key, stage, match_number, code, label, "
        "red_1, red_2, red_3, blue_1, blue_2, blue_3, scheduled_time, red_score, blue_score, winner, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
        "ON CONFLICT(key) DO UPDATE SET event_key=excluded.event_key, stage=excluded.stage, "
        "match_number=excluded.match_number, code=excluded.code, label=excluded.label, "
        "red_1=excluded.red_1, red_2=excluded.red_2, red_3=excluded.red_3, "
        "blue_1=excluded.blue_1, blue_2=excluded.blue_2, blue_3=excluded.blue_3, "
        "scheduled_time=COALESCE(excluded.scheduled_time, matches.scheduled_time), "
        "red_score=COALESCE(excluded.red_score, matches.red_score), "
        "blue_score=COALESCE(excluded.blue_score, matches.blue_score), "
        "winner=COALESCE(excluded.winner, matches.winner), updated_at=excluded.updated_at",
        (
            m["key"], m["event_key"], m["stage"], m["match_number"], m["code"], m["label"],
            m["red"][0], m["red"][1], m["red"][2], m["blue"][0], m["blue"][1], m["blue"][2],
            m["scheduled_time"], m["red_score"], m["blue_score"], m["winner"], now,
        ),
    )


def _upsert_team(con: sqlite3.Connection, team: dict, now: int) -> None:
    con.execute(
        "INSERT INTO teams(number, nickname, name, updated_at) VALUES (?, ?, ?, ?) "
        "ON CONFLICT(number) DO UPDATE SET nickname=excluded.nickname, name=excluded.name, "
        "updated_at=excluded.updated_at",
        (team["number"], team.get("nickname") or "", team.get("name") or "", now),
    )


def _sync_state_get(con: sqlite3.Connection, key: str) -> float | None:
    row = con.execute("SELECT value FROM sync_state WHERE key = ?", (key,)).fetchone()
    if row is None:
        return None
    try:
        return float(row["value"])
    except ValueError:
        return None


def _sync_state_set(con: sqlite3.Connection, key: str, value: str) -> None:
    con.execute(
        "INSERT INTO sync_state(key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )


def sync_now(con: sqlite3.Connection, now: int, force_events: bool = False) -> dict:
    """Fetch event metadata and (near an event) match schedules/results.

    TBA API v3 is the preferred source for matches (UTC timestamps + official
    results) and team names when ``TBA_API_KEY`` is configured.  The FIRST
    Event Web HTML reader remains the fallback when no key is present.
    """
    import frc_sync
    import frc_tba

    summary: dict = {"events_synced": 0, "events_added": 0, "schedules": {}, "teams": {}, "errors": []}
    api_key = (os.environ.get("TBA_API_KEY") or "").strip()
    today = _local_date(now)
    seasons = sorted({today.year, today.year + 1})
    events_to_sync: list[sqlite3.Row] = []

    for season in seasons:
        cache_key = f"events_synced:{season}"
        last = _sync_state_get(con, cache_key)
        if not force_events and last is not None and now - last < 6 * 3600:
            pass
        else:
            try:
                rows = [e for e in frc_sync.fetch_event_list(season) if e["is_china"]]
                # Keep events that are upcoming or recently ended; the DB can
                # still hold older events that were synced when they happened.
                for ev in rows:
                    end = date.fromisoformat(ev["end_date"])
                    if end < today - timedelta(days=2):
                        continue
                    _upsert_event(con, ev, now)
                    summary["events_synced"] += 1
                _sync_state_set(con, cache_key, str(now))
                con.commit()
            except Exception as exc:  # network/site errors shouldn't crash the timer
                con.rollback()
                summary["errors"].append(f"events {season}: {exc}")

    # Team names are useful for the match cards even before the schedule is
    # released.  Refresh about once a day per upcoming event (cheap + stable).
    if api_key:
        for ev in con.execute(
            "SELECT * FROM events WHERE end_date >= ? ORDER BY start_date ASC",
            ((today - timedelta(days=3)).isoformat(),),
        ).fetchall():
            last_teams = _sync_state_get(con, f"tba_teams_synced:{ev['key']}")
            if not force_events and last_teams is not None and now - last_teams < 24 * 3600:
                continue
            try:
                raw_teams = frc_tba.fetch_event_teams(ev["key"], api_key)
                count = 0
                for raw in raw_teams:
                    team = frc_tba.map_tba_team(raw)
                    if team is not None:
                        _upsert_team(con, team, now)
                        count += 1
                _sync_state_set(con, f"tba_teams_synced:{ev['key']}", str(now))
                con.commit()
                summary["teams"] = summary.get("teams", {})
                summary["teams"][ev["key"]] = count
            except Exception as exc:
                con.rollback()
                summary["errors"].append(f"tba teams {ev['key']}: {exc}")

    # Schedule pages are only needed near the event.  We refresh a few days
    # before start, while it is running, and until it is finalized.
    rows = con.execute(
        "SELECT * FROM events WHERE finalized_at IS NULL AND start_date <= ? AND end_date >= ? "
        "ORDER BY start_date ASC",
        ((today + timedelta(days=5)).isoformat(), (today - timedelta(days=3)).isoformat()),
    ).fetchall()
    events_to_sync = list(rows)
    for ev in events_to_sync:
        try:
            if api_key:
                raw_matches = frc_tba.fetch_event_matches(ev["key"], api_key)
                matches = frc_tba.map_tba_matches(raw_matches, ev["key"])
                source = "tba"
            else:
                matches = frc_sync.fetch_event_schedule(
                    ev["year"], ev["code"], date.fromisoformat(ev["start_date"]),
                    date.fromisoformat(ev["end_date"]), "Asia/Shanghai",
                )
                source = "first"
            for m in matches:
                _upsert_match(con, m, now)
            _sync_state_set(con, f"schedule_synced:{ev['key']}", str(now))
            con.commit()
            summary["schedules"][ev["key"]] = {"source": source, "matches": len(matches)}
        except Exception as exc:
            con.rollback()
            summary["errors"].append(f"schedule {ev['key']}: {exc}")

    return summary


def _finalize_due_events(con: sqlite3.Connection, now: int) -> int:
    """Freeze final event boards after the event's last day when all results are in."""
    finalized = 0
    for ev in con.execute("SELECT * FROM events WHERE finalized_at IS NULL ORDER BY start_date").fetchall():
        end_ts = _event_end_ts(date.fromisoformat(ev["end_date"]))
        if now <= end_ts:
            continue
        row = con.execute(
            "SELECT COUNT(*) AS n, SUM(CASE WHEN winner IS NULL THEN 1 ELSE 0 END) AS unfinished "
            "FROM matches WHERE event_key = ?",
            (ev["key"],),
        ).fetchone()
        if not row["n"] or (row["unfinished"] or 0) > 0:
            continue
        rows = _leaderboard_from_predictions(con, ev["key"])
        con.execute("DELETE FROM event_final_standings WHERE event_key = ?", (ev["key"],))
        for r in rows:
            con.execute(
                "INSERT INTO event_final_standings(event_key, rank, user_id, username, points, correct, total, accuracy, finalized_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (ev["key"], r["rank"], r["user_id"], r["username"], r["points"], r["correct"], r["total"], r["accuracy"], now),
            )
        con.execute("UPDATE events SET finalized_at = ? WHERE key = ?", (now, ev["key"]))
        finalized += 1
    return finalized


def settle_now(con: sqlite3.Connection, now: int) -> dict:
    """Settle all predictions whose official result is known, then freeze due events."""
    pending = con.execute(
        "SELECT p.id AS id, p.picked_side AS picked_side, m.winner AS winner "
        "FROM predictions p JOIN matches m ON m.key = p.match_key "
        "WHERE p.status = 'pending' AND m.winner IS NOT NULL"
    ).fetchall()
    now_s = int(now)
    for p in pending:
        if p["winner"] == "tie":
            status, points = "void", 0
        else:
            won = p["picked_side"] == p["winner"]
            status, points = ("won", SCORE_CORRECT) if won else ("lost", 0)
        con.execute(
            "UPDATE predictions SET status = ?, points = ?, settled_at = ? WHERE id = ?",
            (status, points, now_s, p["id"]),
        )
    finalized = _finalize_due_events(con, now_s)
    con.execute(
        "INSERT INTO settlements(finished_at, predictions_settled, events_finalized, note) VALUES (?, ?, ?, ?)",
        (now_s, len(pending), finalized, "hourly settle"),
    )
    con.commit()
    return {"predictions_settled": len(pending), "events_finalized": finalized}


def _cli_error(exc: BaseException) -> int:
    print(f"ERROR: {exc}", file=sys.stderr)
    return 1


def cli_main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] not in {"sync", "settle", "sync-and-settle"}:
        print("usage: python app.py sync | settle | sync-and-settle", file=sys.stderr)
        return 2
    command = argv[1]
    con = _connect()
    try:
        now = now_ts()
        result: dict = {}
        if command in {"sync", "sync-and-settle"}:
            result["sync"] = sync_now(con, now, force_events="--force-events" in argv[2:])
        if command in {"settle", "sync-and-settle"}:
            result["settle"] = settle_now(con, now)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        errors = result.get("sync", {}).get("errors", [])
        return 1 if errors else 0
    except Exception as exc:  # noqa: BLE001
        return _cli_error(exc)
    finally:
        con.close()


init_db()


if __name__ == "__main__":
    raise SystemExit(cli_main(sys.argv))
