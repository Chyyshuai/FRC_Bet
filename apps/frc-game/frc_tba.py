"""Small The Blue Alliance API v3 reader for FRCBET Live.

Official TBA matches give us:
* unix timestamps in UTC (``time`` = scheduled start),
* alliance team keys and scores,
* ``winning_alliance`` once a result is official,
* event team lists with team nicknames/names.

The Read API key comes from the server-only ``TBA_API_KEY`` environment
variable and must never be committed or put in the public repository.
"""
from __future__ import annotations

import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

TBA_BASE = "https://www.thebluealliance.com/api/v3"
REQUEST_TIMEOUT = 30
USER_AGENT = "FRCBET-Live/3.0 (personal FRC prediction game; TBA API v3 reader)"


class TbaError(RuntimeError):
    """TBA API was unreachable, rejected the key, or returned malformed data."""


def get_json(path: str, api_key: str) -> object:
    if not api_key:
        raise TbaError("TBA_API_KEY is not configured")
    url = f"{TBA_BASE}/{path.lstrip('/')}"
    req = Request(url, headers={
        "X-TBA-Auth-Key": api_key,
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
    })
    try:
        with urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw)
    except HTTPError as exc:
        detail = ""
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:200]
        except Exception:
            pass
        raise TbaError(f"TBA API {path} returned HTTP {exc.code}: {detail}") from exc
    except (URLError, TimeoutError, ValueError) as exc:
        raise TbaError(f"TBA API {path} failed: {exc}") from exc


def fetch_event_matches(event_key: str, api_key: str) -> list[dict]:
    data = get_json(f"event/{quote(event_key, safe='')}/matches", api_key)
    if not isinstance(data, list):
        raise TbaError("TBA matches response is not a list")
    return data


def fetch_event_teams(event_key: str, api_key: str) -> list[dict]:
    data = get_json(f"event/{quote(event_key, safe='')}/teams/simple", api_key)
    if not isinstance(data, list):
        raise TbaError("TBA teams response is not a list")
    return data


def _team_number(team_key: str | None) -> int | None:
    if not isinstance(team_key, str):
        return None
    m = re.fullmatch(r"frc(\d+)", team_key.strip())
    return int(m.group(1)) if m else None


def _score(value) -> int | None:
    # TBA uses -1 for a not-yet-played alliance score.
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return None


def _alliance_teams(raw_match: dict, side: str) -> list[int] | None:
    try:
        keys = raw_match["alliances"][side]["team_keys"]
    except (KeyError, TypeError):
        return None
    nums = [_team_number(k) for k in keys]
    if len(nums) != 3 or any(n is None for n in nums):
        return None
    return nums


def map_tba_match(raw: dict, event_key: str) -> dict | None:
    """Map one TBA match object to the internal match dict.

    Returns None for a malformed/incomplete match row (for example a future
    playoff row with TBD alliances) instead of losing the remaining rows.
    """
    if not isinstance(raw, dict):
        return None
    key = raw.get("key")
    comp = raw.get("comp_level")
    set_no = raw.get("set_number")
    match_no = raw.get("match_number")
    if not isinstance(key, str) or not isinstance(comp, str):
        return None
    if not isinstance(set_no, int) or not isinstance(match_no, int):
        return None
    red = _alliance_teams(raw, "red")
    blue = _alliance_teams(raw, "blue")
    if red is None or blue is None:
        return None
    if comp == "qm":
        inner_number = match_no
        code = f"Q{match_no}"
        label = f"Qualification {match_no}"
        stage = "qual"
    elif comp == "sf":
        inner_number = set_no
        code = f"P{set_no}"
        label = f"Match {set_no}"
        stage = "playoff"
    elif comp == "f":
        inner_number = match_no
        code = f"F{match_no}"
        label = f"Final {match_no}"
        stage = "playoff"
    else:
        inner_number = match_no
        code = f"{comp.upper()}{set_no}M{match_no}"
        label = f"{comp.upper()} {set_no} · Match {match_no}"
        stage = "playoff"

    try:
        red_score_raw = raw.get("alliances", {}).get("red", {}).get("score")
        blue_score_raw = raw.get("alliances", {}).get("blue", {}).get("score")
    except AttributeError:
        red_score_raw = blue_score_raw = None
    red_score, blue_score = _score(red_score_raw), _score(blue_score_raw)
    declared = raw.get("winning_alliance")
    winner: str | None
    if declared in ("red", "blue"):
        winner = declared
    elif red_score is not None and blue_score is not None and red_score == blue_score:
        winner = "tie"
    else:
        winner = None
    scheduled = raw.get("time")
    if not isinstance(scheduled, int) or isinstance(scheduled, bool) or scheduled <= 0:
        scheduled = None
    return {
        "key": key,
        "event_key": event_key,
        "stage": stage,
        "match_number": inner_number,
        "code": code,
        "label": label,
        "red": red,
        "blue": blue,
        "scheduled_time": scheduled,
        "red_score": red_score,
        "blue_score": blue_score,
        "winner": winner,
    }


def map_tba_matches(raw_matches: list[dict], event_key: str) -> list[dict]:
    out = []
    for raw in raw_matches:
        mapped = map_tba_match(raw, event_key)
        if mapped is not None:
            out.append(mapped)
    return out


def map_tba_team(raw: dict) -> dict | None:
    if not isinstance(raw, dict) or not isinstance(raw.get("team_number"), int):
        return None
    return {
        "number": raw["team_number"],
        "nickname": raw.get("nickname") or "",
        "name": raw.get("name") or "",
    }
