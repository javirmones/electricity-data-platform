from datetime import date, datetime, timezone

from ingestion.prices import parse
from monitoring.checks import hours_in_day, required_day, state_changes


def test_parse_keeps_only_known_series():
    point = {"datetime": "2026-12-19T00:00:00.000+01:00", "value": 161.16}
    payload = {"included": [
        {"id": "1001", "attributes": {"values": [point]}},
        {"id": "999", "attributes": {"values": [point]}},
    ]}
    rows = parse(payload)
    assert [(r[0], r[2]) for r in rows] == [("pvpc", 161.16)]


def test_daylight_saving_days():
    assert hours_in_day(date(2026, 3, 29)) == 23
    assert hours_in_day(date(2026, 10, 25)) == 25
    assert hours_in_day(date(2026, 12, 19)) == 24


def test_tomorrow_is_required_only_after_deadline():
    assert required_day(datetime(2026, 12, 19, 19, 0, tzinfo=timezone.utc)) == date(2026, 12, 19)
    assert required_day(datetime(2026, 12, 19, 21, 0, tzinfo=timezone.utc)) == date(2026, 12, 20)


def test_alerts_only_on_state_changes():
    failing = [("freshness:prices", False, "error")]
    assert state_changes({}, failing) == ["FAILING freshness:prices: error"]
    assert state_changes({"freshness:prices": False}, failing) == []
    ok = [("freshness:prices", True, "pass")]
    assert state_changes({"freshness:prices": False}, ok) == ["RECOVERED freshness:prices: pass"]
