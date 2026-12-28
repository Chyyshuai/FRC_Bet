#!/usr/bin/env python3
"""Private Space - a small personal Notion-like past paper tracker.

Flask + SQLite, served behind Caddy at /private/.
Single-user password gate; all data stays on the user's own server.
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
from datetime import date, datetime, timedelta, timezone
from functools import wraps

from flask import Flask, g, jsonify, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("PRIVATE_DATA_DIR") or os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "pastpapers.db")
SECRET_PATH = os.path.join(DATA_DIR, "secret_key")


def _env_flag(name: str, default: bool) -> bool:
    """Read a boolean env var; unset means the secure production default."""
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() not in {"0", "false", "no", "off", ""}

STATUSES = [
    {"key": "pending", "zh": "待完成", "en": "Pending", "label": "待完成 · Pending", "color": "gray"},
    {"key": "to_mark", "zh": "待批改", "en": "To be marked", "label": "待批改 · To be marked", "color": "amber"},
    {"key": "marking", "zh": "批改中", "en": "Marking", "label": "批改中 · Marking", "color": "blue"},
    {"key": "to_fix", "zh": "待修正", "en": "Under review", "label": "待修正 · Under review", "color": "red"},
    {"key": "fixed", "zh": "已修正", "en": "Corrected", "label": "已修正 · Corrected", "color": "violet"},
    {"key": "finished", "zh": "已完成", "en": "Done", "label": "已完成 · Done", "color": "green"},
]
STATUS_KEYS = {s["key"] for s in STATUSES}
ACCENTS = ["blue", "orange", "green", "violet", "rose", "teal", "yellow"]
SEED_UNITS = [("S1", "blue"), ("M1", "orange"), ("D1", "green"), ("FP3", "violet")]

MONTHS = [
    {"key": "01", "label": "01 · Jan"},
    {"key": "06", "label": "06 · Jun"},
    {"key": "10", "label": "10 · Oct"},
]
MONTH_KEYS = {m["key"] for m in MONTHS}
YEARS = list(range(2022, 2028))

PAPER_VARIANTS = [
    {"key": "global", "label": "全球卷 · Global", "en": "Global"},
    {"key": "regional_a", "label": "A卷（国内卷）", "en": "Regional A (China)"},
]
VARIANT_KEYS = {v["key"] for v in PAPER_VARIANTS}

PAPERS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS papers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    unit_id INTEGER NOT NULL REFERENCES units(id) ON DELETE CASCADE,
    year INTEGER,
    month TEXT NOT NULL DEFAULT '',
    variant TEXT NOT NULL DEFAULT 'global',
    score TEXT NOT NULL DEFAULT '',
    completed_on TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""

SCHEMA = """
CREATE TABLE IF NOT EXISTS units (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    accent TEXT NOT NULL DEFAULT 'blue',
    position INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
""" + PAPERS_TABLE_SQL + """
CREATE INDEX IF NOT EXISTS idx_papers_unit ON papers(unit_id);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS unit_goals (
    unit_id INTEGER PRIMARY KEY REFERENCES units(id) ON DELETE CASCADE,
    start_year INTEGER NOT NULL,
    end_year INTEGER NOT NULL,
    months TEXT NOT NULL DEFAULT '[]',
    variants TEXT NOT NULL DEFAULT '[]',
    target_count INTEGER,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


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
    con = sqlite3.connect(DB_PATH, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA busy_timeout = 5000")
    return con


def _rebuild_papers_without_status_check(con: sqlite3.Connection) -> None:
    """Old papers table has a CHECK constraint that would reject the new `pending` status.

    SQLite cannot drop a CHECK in place, so rebuild the table and copy every row
    (including ids and timestamps) inside one transaction.
    """
    table_sql = (
        con.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'papers'"
        ).fetchone()["sql"]
        or ""
    )
    if "CHECK" not in table_sql.upper():
        return
    con.commit()
    con.execute("PRAGMA foreign_keys = OFF")
    try:
        con.execute("BEGIN IMMEDIATE")
        con.execute("ALTER TABLE papers RENAME TO papers_legacy")
        con.execute("DROP INDEX IF EXISTS idx_papers_unit")
        con.execute(PAPERS_TABLE_SQL)
        con.execute(
            "INSERT INTO papers(id, unit_id, year, month, variant, score, completed_on, status, notes, created_at, updated_at) "
            "SELECT id, unit_id, year, COALESCE(month, ''), COALESCE(variant, 'global'), score, completed_on, status, notes, created_at, updated_at "
            "FROM papers_legacy"
        )
        con.execute("DROP TABLE papers_legacy")
        con.execute("CREATE INDEX IF NOT EXISTS idx_papers_unit ON papers(unit_id)")
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.execute("PRAGMA foreign_keys = ON")


def init_db() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    con = _connect()
    try:
        con.execute("PRAGMA journal_mode = WAL")
        con.executescript(SCHEMA)
        if con.execute("SELECT COUNT(*) AS c FROM units").fetchone()["c"] == 0:
            for i, (name, accent) in enumerate(SEED_UNITS):
                con.execute(
                    "INSERT INTO units(name, accent, position, created_at) VALUES (?, ?, ?, ?)",
                    (name, accent, i, now_iso()),
                )
        # Migration for the tracker created before month/variant existed.
        # (Older DBs may also still have an unused legacy `title` column; we simply stop selecting it.)
        paper_cols = {row["name"] for row in con.execute("PRAGMA table_info(papers)")}
        if "month" not in paper_cols:
            con.execute("ALTER TABLE papers ADD COLUMN month TEXT NOT NULL DEFAULT ''")
        if "variant" not in paper_cols:
            con.execute("ALTER TABLE papers ADD COLUMN variant TEXT NOT NULL DEFAULT 'global'")
        con.execute("INSERT OR IGNORE INTO settings(key, value) VALUES ('auth_version', '1')")
        con.commit()
        _rebuild_papers_without_status_check(con)
    finally:
        con.close()


def _get_setting(con: sqlite3.Connection, key: str, default=None):
    row = con.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def _set_setting(con: sqlite3.Connection, key: str, value: str) -> None:
    con.execute(
        "INSERT INTO settings(key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )


app = Flask(__name__)
app.config.update(
    SECRET_KEY=_load_secret_key(),
    SESSION_COOKIE_NAME="frc_private",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    # Production defaults assume HTTPS at https://<your-domain>/private/.
    # For plain-HTTP local development only: PRIVATE_COOKIE_SECURE=0, PRIVATE_COOKIE_PATH=/.
    SESSION_COOKIE_SECURE=_env_flag("PRIVATE_COOKIE_SECURE", True),
    SESSION_COOKIE_PATH=os.environ.get("PRIVATE_COOKIE_PATH", "/private"),
    PERMANENT_SESSION_LIFETIME=timedelta(days=30),
    MAX_CONTENT_LENGTH=128 * 1024,
)
app.json.ensure_ascii = False


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = _connect()
    return g.db


@app.teardown_appcontext
def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


class ApiError(ValueError):
    pass


def _text(value, field, max_len, required=False) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise ApiError(f"{field}格式不正确")
    value = value.strip()
    if required and not value:
        raise ApiError(f"{field}不能为空")
    if len(value) > max_len:
        raise ApiError(f"{field}太长（最多 {max_len} 个字符）")
    return value


def _year(value):
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ApiError("年份格式不正确")
    if isinstance(value, int):
        n = value
    elif isinstance(value, str):
        s = value.strip()
        if not s:
            return None
        if not re.fullmatch(r"\d{4}", s):
            raise ApiError("年份请填 4 位数字，例如 2024")
        n = int(s)
    else:
        raise ApiError("年份格式不正确")
    if n not in YEARS:
        raise ApiError("年份请从 2022–2027 中选择")
    return n


def _completed_on(value) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ApiError("完成日期格式不正确")
    s = value.strip()
    if not s:
        return ""
    try:
        return date.fromisoformat(s).isoformat()
    except ValueError:
        raise ApiError("完成日期需为 YYYY-MM-DD 格式") from None


def _unit_id(db: sqlite3.Connection, value) -> int:
    if isinstance(value, bool):
        raise ApiError("单元格式不正确")
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value.strip())
    if not isinstance(value, int):
        raise ApiError("请选择单元")
    if not db.execute("SELECT 1 FROM units WHERE id = ?", (value,)).fetchone():
        raise ApiError("单元不存在")
    return value


def clean_paper_fields(db: sqlite3.Connection, data, partial: bool) -> dict:
    if not isinstance(data, dict):
        raise ApiError("请求格式不正确")
    out = {}
    if not partial and "unit_id" not in data:
        raise ApiError("请选择单元")
    for key in ("unit_id", "year", "month", "variant", "score", "completed_on", "status", "notes"):
        if key not in data:
            continue
        val = data[key]
        if key == "unit_id":
            out[key] = _unit_id(db, val)
        elif key == "year":
            out[key] = _year(val)
        elif key == "month":
            if val is None:
                val = ""
            if not isinstance(val, str) or (val.strip() and val.strip() not in MONTH_KEYS):
                raise ApiError("月份只能是 01、06 或 10")
            out[key] = val.strip()
        elif key == "variant":
            if not isinstance(val, str) or val not in VARIANT_KEYS:
                raise ApiError("卷别不在允许的选项中")
            out[key] = val
        elif key == "score":
            out[key] = _text(val, "分数", 60)
        elif key == "completed_on":
            out[key] = _completed_on(val)
        elif key == "status":
            if not isinstance(val, str) or val not in STATUS_KEYS:
                raise ApiError("Status 不在允许的选项中")
            out[key] = val
        elif key == "notes":
            out[key] = _text(val, "备注", 10000)
    if not partial:
        for key, default in {
            "year": None,
            "month": "",
            "variant": "global",
            "score": "",
            "completed_on": "",
            "status": "pending",
            "notes": "",
        }.items():
            out.setdefault(key, default)
    elif not out:
        raise ApiError("没有可更新的内容")
    return out


def clean_goal_fields(data) -> dict:
    """Validate a per-unit goal: a year range, optional month/variant narrows,
    and an optional manual target count (None = use recorded papers in range)."""
    if not isinstance(data, dict):
        raise ApiError("请求格式不正确")
    start = _year(data.get("start_year"))
    end = _year(data.get("end_year"))
    if start is None or end is None:
        raise ApiError("请选择起始年份和结束年份")
    if start > end:
        raise ApiError("起始年份不能晚于结束年份")
    months = data.get("months", [])
    if not isinstance(months, list):
        raise ApiError("月份筛选格式不正确")
    for value in months:
        if not isinstance(value, str) or value not in MONTH_KEYS:
            raise ApiError("月份只能选择 01、06 或 10")
    months = [m["key"] for m in MONTHS if m["key"] in set(months)]
    variants = data.get("variants", [])
    if not isinstance(variants, list):
        raise ApiError("卷别筛选格式不正确")
    for value in variants:
        if not isinstance(value, str) or value not in VARIANT_KEYS:
            raise ApiError("卷别只能选择全球卷或 A卷")
    variants = [v["key"] for v in PAPER_VARIANTS if v["key"] in set(variants)]
    target = data.get("target_count")
    if target in (None, ""):
        target = None
    elif isinstance(target, bool):
        raise ApiError("目标份数格式不正确")
    elif isinstance(target, int):
        pass
    elif isinstance(target, str) and target.strip().isdigit():
        target = int(target.strip())
    else:
        raise ApiError("目标份数需为整数")
    if target is not None and not (1 <= target <= 999):
        raise ApiError("目标份数需在 1–999 之间")
    return {
        "start_year": start,
        "end_year": end,
        "months": months,
        "variants": variants,
        "target_count": target,
    }


def _goal_matches(goal: dict, paper: sqlite3.Row | dict) -> bool:
    year = paper["year"]
    if year is None or not (goal["start_year"] <= year <= goal["end_year"]):
        return False
    if goal["months"] and (paper["month"] or "") not in goal["months"]:
        return False
    if goal["variants"] and (paper["variant"] or "global") not in goal["variants"]:
        return False
    return True


def _goal_progress(db: sqlite3.Connection, unit_id: int, goal: dict) -> dict:
    papers = db.execute(
        "SELECT year, month, variant, status FROM papers WHERE unit_id = ?", (unit_id,)
    ).fetchall()
    matched = [p for p in papers if _goal_matches(goal, p)]
    finished = sum(1 for p in matched if p["status"] == "finished")
    target = goal["target_count"] if goal["target_count"] is not None else len(matched)
    percent = min(100, round(finished / target * 100)) if target else 0
    return {
        "finished": finished,
        "matched": len(matched),
        "target": target,
        "percent": percent,
    }


def fetch_goal(db: sqlite3.Connection, unit_id: int) -> dict | None:
    row = db.execute("SELECT * FROM unit_goals WHERE unit_id = ?", (unit_id,)).fetchone()
    if row is None:
        return None
    try:
        months = json.loads(row["months"] or "[]")
    except (ValueError, TypeError):
        months = []
    try:
        variants = json.loads(row["variants"] or "[]")
    except (ValueError, TypeError):
        variants = []
    goal = {
        "unit_id": unit_id,
        "start_year": row["start_year"],
        "end_year": row["end_year"],
        "months": [m for m in months if m in MONTH_KEYS],
        "variants": [v for v in variants if v in VARIANT_KEYS],
        "target_count": row["target_count"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }
    goal["progress"] = _goal_progress(db, unit_id, goal)
    return goal


def clean_study_plan_fields(db: sqlite3.Connection, data) -> dict:
    """Validate the small study-plan configuration stored in settings."""
    if not isinstance(data, dict):
        raise ApiError("请求格式不正确")
    exam_dates = data.get("exam_dates", {})
    if not isinstance(exam_dates, dict):
        raise ApiError("考试日期格式不正确")
    known_units = {str(r["id"]) for r in db.execute("SELECT id FROM units").fetchall()}
    cleaned_exams: dict[str, str] = {}
    for raw_id, raw_date in exam_dates.items():
        if str(raw_id) not in known_units:
            raise ApiError("考试日期里包含不存在的单元")
        if raw_date in (None, ""):
            continue
        if not isinstance(raw_date, str):
            raise ApiError("考试日期格式不正确")
        raw_date = raw_date.strip()
        try:
            parsed = date.fromisoformat(raw_date)
        except ValueError as exc:
            raise ApiError("考试日期格式不正确") from exc
        if not (2024 <= parsed.year <= 2035):
            raise ApiError("考试日期年份不在允许范围内")
        cleaned_exams[str(raw_id)] = parsed.isoformat()

    raw_minutes = data.get("weekday_minutes")
    if not isinstance(raw_minutes, dict) or set(raw_minutes.keys()) != {str(i) for i in range(1, 8)}:
        raise ApiError("周一至周日的可学习分钟需要完整填写")
    weekday_minutes = {}
    for i in range(1, 8):
        value = raw_minutes.get(str(i))
        if isinstance(value, bool):
            raise ApiError("可学习分钟格式不正确")
        if isinstance(value, str) and value.strip().isdigit():
            value = int(value.strip())
        if not isinstance(value, int):
            raise ApiError("可学习分钟格式不正确")
        if not (0 <= value <= 1440):
            raise ApiError("每日可学习分钟需在 0–1440 之间")
        weekday_minutes[str(i)] = value

    try:
        minutes_per_paper = int(data.get("minutes_per_paper", 90))
    except (TypeError, ValueError) as exc:
        raise ApiError("每份试卷时长格式不正确") from exc
    if not (10 <= minutes_per_paper <= 600):
        raise ApiError("每份试卷时长需在 10–600 分钟之间")
    start_year = _year(data.get("start_year", 2023))
    if start_year is None:
        raise ApiError("请选择起始年份")
    return {
        "exam_dates": cleaned_exams,
        "weekday_minutes": weekday_minutes,
        "minutes_per_paper": minutes_per_paper,
        "start_year": start_year,
    }


def fetch_study_plan(db: sqlite3.Connection) -> dict | None:
    raw = _get_setting(db, "study_plan")
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
    except (ValueError, TypeError):
        return None
    return parsed if isinstance(parsed, dict) else None


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------


def is_authed() -> bool:
    if session.get("auth") is not True:
        return False
    try:
        current = _get_setting(get_db(), "auth_version", "1")
    except sqlite3.Error:
        return False
    return hmac.compare_digest(str(session.get("ver", "")), str(current))


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not is_authed():
            return json_error("请先登录", 401)
        return fn(*args, **kwargs)

    return wrapper


def json_error(message: str, code: int = 400):
    body = jsonify(ok=False, error=message)
    body.status_code = code
    return body


_login_lock = threading.Lock()
_login_failures: dict[str, list[float]] = {}
LOGIN_MAX_FAILURES = 5
LOGIN_WINDOW_SECONDS = 300


def client_ip() -> str:
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.remote_addr or "unknown"


@app.before_request
def csrf_guard():
    if not request.path.startswith("/api/"):
        return None
    if request.method not in {"POST", "PATCH", "PUT", "DELETE"}:
        return None
    if request.path == "/api/login":
        return None
    if not is_authed():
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
    elif request.path == "/":
        resp.headers["Cache-Control"] = "no-cache"
    return resp


@app.errorhandler(413)
def payload_too_large(_e):
    if request.path.startswith("/api/"):
        return json_error("内容太长了", 413)
    return "Payload Too Large", 413


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/me")
def api_me():
    if is_authed():
        return jsonify(ok=True, authenticated=True, csrf=session.get("csrf", ""))
    return jsonify(ok=True, authenticated=False)


@app.post("/api/login")
def api_login():
    data = request.get_json(silent=True) or {}
    password = data.get("password") if isinstance(data, dict) else None
    if not isinstance(password, str) or not password:
        return json_error("请输入密码", 400)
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
    stored = _get_setting(get_db(), "password_hash")
    if not stored:
        return json_error("还没有设置访问密码，请先通过服务器初始化", 503)
    if not check_password_hash(stored, password):
        with _login_lock:
            _login_failures.setdefault(ip, []).append(now)
        return json_error("密码不对，请再试一次", 401)
    with _login_lock:
        _login_failures.pop(ip, None)
    session.clear()
    session.permanent = True
    session["auth"] = True
    session["ver"] = _get_setting(get_db(), "auth_version", "1")
    session["csrf"] = secrets.token_urlsafe(32)
    return jsonify(ok=True, authenticated=True, csrf=session["csrf"])


@app.post("/api/logout")
def api_logout():
    session.clear()
    return jsonify(ok=True)


@app.post("/api/password")
@login_required
def api_change_password():
    data = request.get_json(silent=True) or {}
    current = data.get("current_password")
    new = data.get("new_password")
    if not isinstance(new, str) or len(new) < 8:
        return json_error("新密码至少 8 位", 400)
    if len(new) > 200:
        return json_error("新密码太长了", 400)
    if not isinstance(current, str) or not check_password_hash(
        _get_setting(get_db(), "password_hash") or "", current
    ):
        return json_error("当前密码不对", 400)
    db = get_db()
    _set_setting(db, "password_hash", generate_password_hash(new))
    try:
        new_version = str(int(_get_setting(db, "auth_version", "1") or "1") + 1)
    except ValueError:
        new_version = "1"
    _set_setting(db, "auth_version", new_version)
    db.commit()
    session["ver"] = new_version
    session["csrf"] = secrets.token_urlsafe(32)
    return jsonify(ok=True, csrf=session["csrf"])


def fetch_paper(db: sqlite3.Connection, paper_id: int) -> dict | None:
    columns = (
        "SELECT p.id, p.unit_id, p.year, p.month, p.variant, p.score, p.completed_on, "
        "p.status, p.notes, p.created_at, p.updated_at, u.name AS unit_name, u.accent AS unit_accent "
        "FROM papers p JOIN units u ON u.id = p.unit_id "
    )
    row = db.execute(
        columns + "WHERE p.id = ?",
        (paper_id,),
    ).fetchone()
    return dict(row) if row else None


@app.get("/api/data")
@login_required
def api_data():
    db = get_db()
    units = []
    for r in db.execute(
        "SELECT id, name, accent, position FROM units ORDER BY position, id"
    ).fetchall():
        unit = dict(r)
        unit["goal"] = fetch_goal(db, unit["id"])
        units.append(unit)
    papers = [
        dict(r)
        for r in db.execute(
            "SELECT p.id, p.unit_id, p.year, p.month, p.variant, p.score, p.completed_on, "
            "p.status, p.notes, p.created_at, p.updated_at, u.name AS unit_name, u.accent AS unit_accent "
            "FROM papers p JOIN units u ON u.id = p.unit_id ORDER BY p.id"
        ).fetchall()
    ]
    return jsonify(
        ok=True,
        units=units,
        papers=papers,
        statuses=STATUSES,
        months=MONTHS,
        variants=PAPER_VARIANTS,
        years=YEARS,
        study_plan=fetch_study_plan(db),
    )


@app.post("/api/papers")
@login_required
def api_create_paper():
    db = get_db()
    data = request.get_json(silent=True)
    try:
        fields = clean_paper_fields(db, data if data is not None else {}, partial=False)
    except ApiError as exc:
        return json_error(str(exc), 400)
    stamp = now_iso()
    cur = db.execute(
        "INSERT INTO papers(unit_id, year, month, variant, score, completed_on, status, notes, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            fields["unit_id"],
            fields["year"],
            fields["month"],
            fields["variant"],
            fields["score"],
            fields["completed_on"],
            fields["status"],
            fields["notes"],
            stamp,
            stamp,
        ),
    )
    db.commit()
    return jsonify(ok=True, paper=fetch_paper(db, cur.lastrowid)), 201


@app.patch("/api/papers/<int:paper_id>")
@login_required
def api_update_paper(paper_id: int):
    db = get_db()
    if not fetch_paper(db, paper_id):
        return json_error("试卷不存在", 404)
    try:
        fields = clean_paper_fields(db, request.get_json(silent=True), partial=True)
    except ApiError as exc:
        return json_error(str(exc), 400)
    assignments = ", ".join(f"{key} = ?" for key in fields)
    params = list(fields.values()) + [now_iso(), paper_id]
    db.execute(f"UPDATE papers SET {assignments}, updated_at = ? WHERE id = ?", params)
    db.commit()
    return jsonify(ok=True, paper=fetch_paper(db, paper_id))


@app.delete("/api/papers/<int:paper_id>")
@login_required
def api_delete_paper(paper_id: int):
    db = get_db()
    if not fetch_paper(db, paper_id):
        return json_error("试卷不存在", 404)
    db.execute("DELETE FROM papers WHERE id = ?", (paper_id,))
    db.commit()
    return jsonify(ok=True, id=paper_id)


@app.post("/api/units")
@login_required
def api_create_unit():
    db = get_db()
    data = request.get_json(silent=True) or {}
    try:
        name = _text(data.get("name") if isinstance(data, dict) else None, "单元名", 24, required=True)
    except ApiError as exc:
        return json_error(str(exc), 400)
    if db.execute("SELECT 1 FROM units WHERE name = ? COLLATE NOCASE", (name,)).fetchone():
        return json_error("这个单元已经存在了", 409)
    position = db.execute(
        "SELECT COALESCE(MAX(position), -1) + 1 AS p FROM units"
    ).fetchone()["p"]
    accent = ACCENTS[position % len(ACCENTS)]
    cur = db.execute(
        "INSERT INTO units(name, accent, position, created_at) VALUES (?, ?, ?, ?)",
        (name, accent, position, now_iso()),
    )
    db.commit()
    unit = dict(
        db.execute(
            "SELECT id, name, accent, position FROM units WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
    )
    unit["goal"] = None
    return jsonify(ok=True, unit=unit), 201


@app.put("/api/units/<int:unit_id>/goal")
@login_required
def api_set_unit_goal(unit_id: int):
    db = get_db()
    if not db.execute("SELECT 1 FROM units WHERE id = ?", (unit_id,)).fetchone():
        return json_error("单元不存在", 404)
    try:
        fields = clean_goal_fields(request.get_json(silent=True))
    except ApiError as exc:
        return json_error(str(exc), 400)
    stamp = now_iso()
    db.execute(
        "INSERT INTO unit_goals(unit_id, start_year, end_year, months, variants, target_count, created_at, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
        "ON CONFLICT(unit_id) DO UPDATE SET start_year = excluded.start_year, end_year = excluded.end_year, "
        "months = excluded.months, variants = excluded.variants, target_count = excluded.target_count, "
        "updated_at = excluded.updated_at",
        (
            unit_id,
            fields["start_year"],
            fields["end_year"],
            json.dumps(fields["months"], ensure_ascii=False),
            json.dumps(fields["variants"], ensure_ascii=False),
            fields["target_count"],
            stamp,
            stamp,
        ),
    )
    db.commit()
    return jsonify(ok=True, goal=fetch_goal(db, unit_id))


@app.delete("/api/units/<int:unit_id>/goal")
@login_required
def api_delete_unit_goal(unit_id: int):
    db = get_db()
    if not db.execute("SELECT 1 FROM units WHERE id = ?", (unit_id,)).fetchone():
        return json_error("单元不存在", 404)
    db.execute("DELETE FROM unit_goals WHERE unit_id = ?", (unit_id,))
    db.commit()
    return jsonify(ok=True, goal=None)


@app.put("/api/study-plan")
@login_required
def api_set_study_plan():
    db = get_db()
    try:
        fields = clean_study_plan_fields(db, request.get_json(silent=True))
    except ApiError as exc:
        return json_error(str(exc), 400)
    _set_setting(db, "study_plan", json.dumps(fields, ensure_ascii=False))
    db.commit()
    return jsonify(ok=True, study_plan=fetch_study_plan(db))


# ---------------------------------------------------------------------------
# CLI helpers
# ---------------------------------------------------------------------------


def cli_set_password() -> int:
    password = sys.stdin.readline().rstrip("\r\n")
    if len(password) < 8:
        print("Password must be at least 8 characters", file=sys.stderr)
        return 1
    init_db()
    con = _connect()
    try:
        _set_setting(con, "password_hash", generate_password_hash(password))
        try:
            version = int(_get_setting(con, "auth_version", "1") or "1") + 1
        except ValueError:
            version = 1
        _set_setting(con, "auth_version", str(version))
        con.commit()
    finally:
        con.close()
    print("Password set. All existing sessions were invalidated.")
    return 0


init_db()


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "set-password":
        raise SystemExit(cli_set_password())
    if len(sys.argv) >= 2 and sys.argv[1] == "init":
        print(f"Database ready at {DB_PATH}")
        raise SystemExit(0)
    print("usage: python3 app.py set-password   (password on stdin)", file=sys.stderr)
    raise SystemExit(2)
