"""Stepping a metric page to the period before or after (#22): periods
never overlap, › lands on today's period, and the labels."""
from datetime import date, datetime, time, timedelta

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from pulsus import stats, text
from pulsus.metric import span
from pulsus.metric.page import first_range
from pulsus.metric.period import period_view
from pulsus.metrics import BY_ID
from pulsus.data.sleep import NIGHT_ENDS

TODAY = date(2026, 12, 5)
EVENING = datetime.combine(TODAY, time(18, 30))
MORNING = datetime.combine(TODAY, time(8, 0))
WEEK = 7


def test_a_day_steps_one_day_and_stops_at_today():
    assert span.step(TODAY, 1, False, EVENING) == TODAY - timedelta(days=1)
    assert span.step(TODAY - timedelta(days=1), 1, True, EVENING) == TODAY
    assert span.step(TODAY, 1, True, EVENING) == TODAY
    assert span.label(TODAY - timedelta(days=1), 1, EVENING) == "Yesterday"


def test_weeks_follow_each_other_without_overlap():
    first, last = span.bounds(TODAY, WEEK, EVENING)
    assert (first, last) == (date(2026, 11, 28), date(2026, 12, 4))
    earlier = span.step(TODAY, WEEK, False, EVENING)
    assert span.bounds(earlier, WEEK, EVENING) == (date(2026, 11, 21), date(2026, 11, 27))
    assert span.label(earlier, WEEK, EVENING) == "21 Nov – 27 Nov"
    two = span.step(earlier, WEEK, False, EVENING)
    assert span.bounds(two, WEEK, EVENING)[1] == date(2026, 11, 20)
    # Forward retraces the same weeks and ends on today's period.
    assert span.step(two, WEEK, True, EVENING) == earlier
    assert span.step(earlier, WEEK, True, EVENING) == TODAY
    assert span.is_newest(TODAY, EVENING) and not span.is_newest(earlier, EVENING)


def test_a_week_up_to_yesterday_is_the_newest_week():
    """Opened on yesterday (from Today, or Day then Week) a week holds the
    newest complete days: it is drawn as today's, so › does not show
    the same days again."""
    yesterday = TODAY - timedelta(days=1)
    assert span.anchor(yesterday, WEEK, EVENING) == TODAY
    assert span.anchor(yesterday, 1, EVENING) == yesterday
    two_back = TODAY - timedelta(days=2)
    assert span.anchor(two_back, WEEK, EVENING) == two_back
    # A night is complete at noon: before it, yesterday's week is newest.
    ends = BY_ID["sleep"].ends
    assert span.anchor(yesterday, WEEK, MORNING, ends) == TODAY
    assert span.anchor(yesterday, WEEK, EVENING, ends) == yesterday


def test_a_night_is_complete_at_noon():
    ends = BY_ID["sleep"].ends
    assert ends == NIGHT_ENDS
    # Before noon the newest week ends with last night's predecessor.
    assert span.bounds(TODAY, WEEK, MORNING, ends)[1] == date(2026, 12, 4)
    assert span.bounds(TODAY, WEEK, EVENING, ends)[1] == TODAY
    earlier = span.step(TODAY, WEEK, False, EVENING, ends)
    assert earlier == date(2026, 11, 28)
    assert span.step(earlier, WEEK, True, EVENING, ends) == TODAY


def test_the_first_day_with_data_ends_the_way_back():
    first_day = date(2026, 11, 25)
    assert span.has_earlier(TODAY, WEEK, first_day, EVENING)
    earlier = span.step(TODAY, WEEK, False, EVENING)
    assert not span.has_earlier(earlier, WEEK, first_day, EVENING)
    assert span.has_earlier(TODAY, WEEK, None, EVENING)
    assert not span.has_earlier(first_day, 1, first_day, EVENING)


def test_periods_name_the_year_when_it_is_not_this_year():
    assert text.period(date(2026, 11, 29), date(2026, 12, 5), TODAY) == "29 Nov – 5 Dec"
    assert text.period(date(2025, 12, 1), date(2025, 12, 7), TODAY) == "1 Dec – 7 Dec 2025"
    assert text.period(date(2025, 12, 29), date(2026, 1, 4), TODAY) == \
        "29 Dec 2025 – 4 Jan 2026"


def test_cards_of_one_day_open_their_page_on_day():
    assert first_range(BY_ID["sleep"]) == "day"
    assert first_range(BY_ID["steps"]) == "day"
    assert first_range(BY_ID["heart-rate"]) == "day"
    assert first_range(BY_ID["pai"]) == "week"
    assert first_range(BY_ID["sleep"], "month") == "month"
    # A remembered range the page does not have.
    assert first_range(BY_ID["pai"], "day") == "week"
    assert first_range(BY_ID["steps"], "decade") == "week"


class Store:
    def __init__(self, values):
        self.values = values

    def daily_steps(self, first, last):
        return {d: v for d, v in self.values.items() if first <= d <= last}


def test_an_earlier_week_names_its_days_in_the_trend():
    values = {TODAY - timedelta(days=n): 8000.0 for n in range(80)}
    metric = BY_ID["steps"]
    newest = period_view(Store(values), metric, TODAY, WEEK, 8000, EVENING)
    assert newest.trend.startswith("Last 7 days:")
    earlier = span.step(TODAY, WEEK, False, EVENING)
    view = period_view(Store(values), metric, earlier, WEEK, 8000, EVENING)
    assert view.trend.startswith("7 days to 27 Nov:")
    assert view.caption == "Average per day, 21 Nov – 27 Nov"
    assert stats.trend_sentence({}, TODAY, "steps") is None


def test_settings_of_the_released_version_still_open(tmp_path):
    """settings.json as v0.3.3 wrote it (no ranges) and a broken ranges
    value open; a saved range comes back (#22)."""
    import json
    from pulsus.settings import Store
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"version": 1, "account": {
        "style": "dark", "step_goal": 12000, "max_heart_rate": 181}}))
    loaded = Store(path).load()
    assert (loaded.style, loaded.step_goal, loaded.max_heart_rate) == ("dark", 12000, 181)
    assert loaded.ranges == {}
    loaded.ranges["sleep"] = "month"
    Store(path).save(loaded)
    again = Store(path).load()
    assert again.ranges == {"sleep": "month"} and again.step_goal == 12000
    for broken in (None, [], "week", {"sleep": ["day"]}):
        path.write_text(json.dumps({"version": 1, "account": {"ranges": broken}}))
        ranges = Store(path).load().ranges
        assert isinstance(ranges, dict)
        assert first_range(BY_ID["sleep"], ranges.get("sleep")) in ("day", "week")
