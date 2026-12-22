"""FRC Events public-page reader for the live prediction game.

The Blue Alliance API v3 requires an account API key.  The public FIRST
Event Web pages are server-rendered and work without a key, so they are the
source this worker syncs.  They expose:

* the season event list (event code, week, dates, venue/team counts)
* Qualification Matches (start time, alliances, final scores)
* Playoff Results (start time, alliances, final scores)

All times on those pages are in the event's local time zone.  We only sync
events in China, whose local time zone is Asia/Shanghai.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from lxml import html as lxml_html

BASE_URL = "https://frc-events.firstinspires.org"
REQUEST_TIMEOUT = 30
USER_AGENT = "FRCBET-Live/3.0 (personal FRC prediction game; public FIRST Event Web pages)"

DEFAULT_TZ = "Asia/Shanghai"

_TIME_RE = re.compile(
    r"(?:[A-Za-z]{3,9}\s+)?(\d{1,2})/(\d{1,2})\s*-\s*(\d{1,2}):(\d{2})\s*(AM|PM)",
    re.IGNORECASE,
)
_DATE_RANGE_RE = re.compile(
    r"(\d+)\s+(\d{1,2})/(\d{1,2})\s+to\s+(?:(\d{1,2})/)?(\d{1,2})"
)
_PLAYOFF_ID_RE = re.compile(r"match(\d+)a$")


class SourceError(RuntimeError):
    """The upstream page was unreachable or didn't look like we expected."""


def clean(text: str | None) -> str:
    return " ".join((text or "").split())


def fetch_text(url: str) -> str:
    """GET one public page as text with a small descriptive user agent."""
    req = Request(url, headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.8"})
    try:
        with urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
            raw = resp.read()
            charset = resp.headers.get_content_charset() or "utf-8"
            return raw.decode(charset, errors="replace")
    except Exception as exc:  # noqa: BLE001 - turn network errors into one readable error
        raise SourceError(f"GET {url} failed: {exc}") from exc


def fetch_event_list(season: int) -> list[dict]:
    url = f"{BASE_URL}/{season}/Events/EventList"
    return parse_event_list(fetch_text(url), season)


def is_china_event(location: str) -> bool:
    low = (location or "").lower()
    return "china" in low or "hong kong" in low or "macao" in low or "macau" in low


def _parse_event_dates(season: int, text: str) -> tuple[int, date, date]:
    m = _DATE_RANGE_RE.search(clean(text))
    if not m:
        raise ValueError(f"cannot parse event date range: {text!r}")
    week = int(m.group(1))
    start_month, start_day = int(m.group(2)), int(m.group(3))
    end_month = int(m.group(4) or start_month)
    end_day = int(m.group(5))
    start = date(season, start_month, start_day)
    end = date(season if end_month >= start_month else season + 1, end_month, end_day)
    if end < start:
        raise ValueError(f"event ends before it starts: {text!r}")
    return week, start, end


def parse_event_list(page: str, season: int) -> list[dict]:
    """Parse the official ``/<season>/Events/EventList`` page.

    Returns every event.  The caller decides which locations to keep.
    """
    doc = lxml_html.fromstring(page)
    tables = doc.xpath("//table")
    if not tables:
        raise SourceError("event list has no table")

    table = None
    for candidate in tables:
        head_text = clean(" ".join(candidate.xpath("./thead//th//text()")))
        if "Event Code" in head_text:
            table = candidate
            break
    if table is None:
        raise SourceError("event list table with 'Event Code' not found")

    events: list[dict] = []
    for tr in table.xpath("./tbody/tr"):
        cells = tr.xpath("./td")
        if len(cells) < 6:
            continue
        code = clean(cells[0].text_content()).upper()
        if not re.fullmatch(r"[A-Z0-9]{2,10}", code):
            continue
        name_links = cells[2].xpath(".//a")
        if not name_links:
            continue
        name = clean(name_links[0].text_content())
        href = name_links[0].get("href") or ""
        location = clean("".join(cells[2].xpath("./span//text()")))
        if not location:
            full = clean(cells[2].text_content())
            location = full[len(name):].strip()
        try:
            week, start, end = _parse_event_dates(season, cells[1].text_content())
        except ValueError:
            continue
        def _int(pos: int):
            try:
                return int(clean(cells[pos].text_content()))
            except (ValueError, IndexError):
                return None
        events.append(
            {
                "key": f"{season}{code.lower()}",
                "year": season,
                "code": code,
                "name": name,
                "location": location,
                "start_date": start.isoformat(),
                "end_date": end.isoformat(),
                "week": week,
                "registered": _int(4),
                "total_capacity": _int(3),
                "url": f"{BASE_URL}/{season}/{code}",
                "href": href,
                "is_china": is_china_event(location),
            }
        )
    return events


def parse_schedule_time(
    text: str,
    start_date: date,
    end_date: date,
    tz_name: str = DEFAULT_TZ,
) -> int | None:
    """Convert an official schedule cell like ``Sat 3/14 - 9:19 AM`` to a UTC epoch."""
    text = clean(text)
    if not text:
        return None
    m = _TIME_RE.search(text)
    if not m:
        raise ValueError(f"cannot parse match start time: {text!r}")
    month, day = int(m.group(1)), int(m.group(2))
    hour, minute = int(m.group(3)), int(m.group(4))
    hour %= 12
    if m.group(5).upper() == "PM":
        hour += 12
    tz = ZoneInfo(tz_name)
    candidates = []
    for year in {start_date.year - 1, start_date.year, start_date.year + 1}:
        try:
            dt = datetime(year, month, day, hour, minute, tzinfo=tz)
        except ValueError:
            continue
        # Allow a little padding for practice/setup/published changes.
        if start_date - timedelta(days=3) <= dt.date() <= end_date + timedelta(days=3):
            candidates.append(dt)
    if not candidates:
        raise ValueError(f"match time {text!r} is outside event dates {start_date}..{end_date}")
    if len(candidates) == 1:
        return int(candidates[0].astimezone(timezone.utc).timestamp())
    mid = datetime.combine(start_date, datetime.min.time(), tzinfo=tz) + (
        datetime.combine(end_date, datetime.max.time(), tzinfo=tz)
        - datetime.combine(start_date, datetime.min.time(), tzinfo=tz)
    ) / 2
    best = min(candidates, key=lambda d: abs((d - mid).total_seconds()))
    return int(best.astimezone(timezone.utc).timestamp())


def _cell_int(cell) -> int | None:
    txt = clean(cell.text_content())
    if re.fullmatch(r"\d+", txt):
        return int(txt)
    return None


def _winner(red: int | None, blue: int | None) -> str | None:
    if red is None or blue is None:
        return None
    if red == 0 and blue == 0:
        # Official pages can use 0–0 (or leave the cells blank) before a
        # match is played; don't treat that placeholder as a real tie.
        return None
    if red > blue:
        return "red"
    if blue > red:
        return "blue"
    return "tie"


def parse_qualifications(page: str, event_key: str, start_date: date, end_date: date,
                         tz_name: str = DEFAULT_TZ) -> list[dict]:
    """Parse the official Qualification Matches table."""
    doc = lxml_html.fromstring(page)
    out: dict[str, dict] = {}
    for tr in doc.xpath("//tr"):
        cells = tr.xpath("./td")
        if len(cells) < 10:
            continue
        first = clean(cells[0].text_content())
        m = re.match(r"Qualification\s+(\d+)$", first, re.IGNORECASE)
        if not m:
            continue
        n = int(m.group(1))
        red = [_cell_int(cells[i]) for i in (2, 3, 4)]
        blue = [_cell_int(cells[i]) for i in (5, 6, 7)]
        if any(x is None for x in red + blue):
            continue  # teams not published yet
        red_score, blue_score = _cell_int(cells[8]), _cell_int(cells[9])
        try:
            scheduled = parse_schedule_time(cells[1].text_content(), start_date, end_date, tz_name)
        except ValueError:
            scheduled = None
        key = f"{event_key}_q{n}"
        out[key] = {
            "key": key,
            "event_key": event_key,
            "stage": "qual",
            "match_number": n,
            "code": f"Q{n}",
            "label": f"Qualification {n}",
            "red": red,
            "blue": blue,
            "scheduled_time": scheduled,
            "red_score": red_score,
            "blue_score": blue_score,
            "winner": _winner(red_score, blue_score),
        }
    return list(out.values())


def parse_playoffs(page: str, event_key: str, start_date: date, end_date: date,
                   tz_name: str = DEFAULT_TZ) -> list[dict]:
    """Parse the official Playoff Results page.

    Each playoff match is two HTML rows: the first has the match label/time/
    scores plus an alliance placeholder, the second has the six team numbers.
    """
    doc = lxml_html.fromstring(page)
    out: dict[str, dict] = {}
    for tr in doc.xpath("//tr[@id]"):
        m = _PLAYOFF_ID_RE.fullmatch((tr.get("id") or "").strip())
        if not m:
            continue
        n = int(m.group(1))
        cells = tr.xpath("./td")
        if len(cells) < 4:
            continue
        nxt = tr.getnext()
        while nxt is not None and nxt.tag != "tr":
            nxt = nxt.getnext()
        team_cells = nxt.xpath("./td") if nxt is not None else []
        if len(team_cells) < 6:
            continue
        nums = [_cell_int(c) for c in team_cells[:6]]
        if any(x is None for x in nums):
            continue
        # First row: [match label, start, red placeholders..., red score, blue score]
        red_score = _cell_int(cells[-2]) if len(cells) >= 2 else None
        blue_score = _cell_int(cells[-1]) if len(cells) >= 2 else None
        try:
            scheduled = parse_schedule_time(cells[1].text_content(), start_date, end_date, tz_name)
        except ValueError:
            scheduled = None
        label = clean(cells[0].text_content())
        key = f"{event_key}_p{n}"
        out[key] = {
            "key": key,
            "event_key": event_key,
            "stage": "playoff",
            "match_number": n,
            "code": f"P{n}",
            "label": label,
            "red": nums[:3],
            "blue": nums[3:6],
            "scheduled_time": scheduled,
            "red_score": red_score,
            "blue_score": blue_score,
            "winner": _winner(red_score, blue_score),
        }
    return list(out.values())


def fetch_event_schedule(season: int, code: str, start_date: date, end_date: date,
                         tz_name: str = DEFAULT_TZ) -> list[dict]:
    """Fetch qualification + playoff pages for one event and return match dicts."""
    root = f"{BASE_URL}/{season}/{code}"
    event_key = f"{season}{code.lower()}"
    matches: list[dict] = []
    matches.extend(
        parse_qualifications(fetch_text(f"{root}/qualifications"), event_key,
                             start_date, end_date, tz_name)
    )
    try:
        playoff_page = fetch_text(f"{root}/playoffs")
    except SourceError:
        # Qualification results are still useful if the playoffs tab doesn't exist.
        playoff_page = ""
    if playoff_page:
        matches.extend(parse_playoffs(playoff_page, event_key, start_date, end_date, tz_name))
    return matches
