"""Parser tests for the official FRC Events pages used by the sync worker."""
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / ".tools"))
sys.path.insert(0, str(ROOT / "apps" / "frc-game"))

import frc_sync  # noqa: E402

EVENT_LIST = """
<table>
  <thead><tr><th>Event Code</th><th>Week</th><th>Name</th><th>Total</th><th>Registered</th><th>Remaining</th></tr></thead>
  <tbody>
    <tr>
      <td>CNGU1</td><td>2 3/11 to 3/14</td>
      <td><a href="/2027/CNGU1">Guangzhou Regional</a><span><br>Guangzhou, GD China</span></td>
      <td>35</td><td>34</td><td>1</td>
    </tr>
    <tr>
      <td>NBCA</td><td>1 3/3 to 3/6</td>
      <td><a href="/2027/NBCA">Some US Event</a><span><br>Somewhere, CA USA</span></td>
      <td>40</td><td>38</td><td>2</td>
    </tr>
  </tbody>
</table>
"""

QUAL_PAGE = """
<table>
  <tbody>
    <tr><td>Qualification 1</td><td>Sat 3/14 - 9:07 AM</td>
      <td>6941</td><td>11485</td><td>6986</td><td>6399</td><td>10711</td><td>9597</td>
      <td>204</td><td>232</td></tr>
    <tr><td>Qualification 2</td><td>Sat 3/14 - 9:19 AM</td>
      <td>11328</td><td>10016</td><td>7594</td><td>9635</td><td>6433</td><td>6766</td>
      <td></td><td></td></tr>
  </tbody>
</table>
"""

PLAYOFF_PAGE = """
<table>
  <tbody>
    <tr id="match1a">
      <td rowspan="2">Match 1 (R1)</td><td rowspan="2">Sun 3/15 - 1:52 PM</td>
      <td colspan="3">Alliance 1</td><td colspan="3">Alliance 8</td>
      <td rowspan="2">571</td><td rowspan="2">32</td>
    </tr>
    <tr>
      <td>10526</td><td>6941</td><td>8214</td><td>10479</td><td>6433</td><td>6940</td>
    </tr>
    <tr id="match9a">
      <td rowspan="2">Match 9 (R3)</td><td rowspan="2"></td>
      <td colspan="3">Alliance 4</td><td colspan="3">Alliance 7</td>
      <td rowspan="2"></td><td rowspan="2"></td>
    </tr>
    <tr><td>6766</td><td>11328</td><td>6907</td><td>6706</td><td>11118</td><td>8011</td></tr>
  </tbody>
</table>
"""

events = frc_sync.parse_event_list(EVENT_LIST, 2027)
assert [(e["key"], e["code"], e["name"], e["start_date"], e["end_date"], e["week"], e["registered"])
        for e in events] == [
    ("2027cngu1", "CNGU1", "Guangzhou Regional", "2027-03-11", "2027-03-14", 2, 34),
    ("2027nbca", "NBCA", "Some US Event", "2027-03-03", "2027-03-06", 1, 38),
], events
assert events[0]["location"] == "Guangzhou, GD China"
assert events[0]["is_china"] and not events[1]["is_china"]
print("event list parsed, China:", [e["code"] for e in events if e["is_china"]])

quals = frc_sync.parse_qualifications(QUAL_PAGE, "2026cnsh", date(2026, 3, 12), date(2026, 3, 15))
assert len(quals) == 2, quals
q1, q2 = quals
assert q1["key"] == "2026cnsh_q1" and q1["code"] == "Q1"
assert q1["red"] == [6941, 11485, 6986] and q1["blue"] == [6399, 10711, 9597]
assert q1["red_score"] == 204 and q1["blue_score"] == 232 and q1["winner"] == "blue"
assert q1["scheduled_time"] == int(datetime(2026, 3, 14, 1, 7, tzinfo=timezone.utc).timestamp()), q1
assert q2["red_score"] is None and q2["winner"] is None
assert q2["scheduled_time"] == int(datetime(2026, 3, 14, 1, 19, tzinfo=timezone.utc).timestamp())
print("qualifications parsed, Q1 UTC:", datetime.fromtimestamp(q1["scheduled_time"], timezone.utc).isoformat())

playoffs = frc_sync.parse_playoffs(PLAYOFF_PAGE, "2026cnsh", date(2026, 3, 12), date(2026, 3, 15))
assert len(playoffs) == 2, playoffs
p1, p2 = playoffs
assert p1["key"] == "2026cnsh_p1" and p1["code"] == "P1" and p1["label"] == "Match 1 (R1)"
assert p1["red"] == [10526, 6941, 8214] and p1["blue"] == [10479, 6433, 6940]
assert p1["red_score"] == 571 and p1["blue_score"] == 32 and p1["winner"] == "red"
assert p1["scheduled_time"] == int(datetime(2026, 3, 15, 5, 52, tzinfo=timezone.utc).timestamp())
assert p2["key"] == "2026cnsh_p9" and p2["label"] == "Match 9 (R3)"
assert p2["scheduled_time"] is None and p2["red_score"] is None and p2["winner"] is None
print("playoffs parsed:", [(x["code"], x["winner"], x["scheduled_time"]) for x in playoffs])

assert frc_sync.parse_schedule_time("Sun 3/15 - 1:52 PM", date(2026, 3, 12), date(2026, 3, 15)) == p1["scheduled_time"]
assert frc_sync._winner(10, 10) == "tie"
assert frc_sync._winner(None, 10) is None
assert frc_sync._winner(0, 0) is None
print("FRC SYNC TESTS PASSED")
