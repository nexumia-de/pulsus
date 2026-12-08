"""The week, month and year views leave out the day that has just begun
(#21): the numbers and the trend use complete days only, today stays in
the chart as a lighter bar with "so far"."""
from datetime import date, datetime, time, timedelta
from statistics import fmean

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from pulsus import insight, stats, text
from pulsus.metric.period import period_view
from pulsus.metric.view import with_unit
from pulsus.metrics import BY_ID

TODAY = date(2026, 12, 5)
EVENING = datetime.combine(TODAY, time(18, 30))
MORNING = datetime.combine(TODAY, time(8, 0))


class Store:
    """daily_steps, or the metric's own `daily` method with `method`."""

    def __init__(self, values, method="daily_steps"):
        self.values = values
        setattr(self, method, self._daily)

    def _daily(self, first, last):
        return {d: v for d, v in self.values.items() if first <= d <= last}


def steps_until(today, so_far):
    """10,000 steps on each of the last 40 days, `so_far` today."""
    steps = {today - timedelta(days=n): 10000 for n in range(1, 41)}
    steps[today] = so_far
    return steps


def rows(view):
    return dict(view.rows)


def test_last_complete_day():
    yesterday = TODAY - timedelta(days=1)
    assert stats.last_complete_day(TODAY, EVENING) == yesterday
    assert stats.last_complete_day(yesterday, MORNING) == yesterday
    # A night is over at noon of its morning.
    ends = BY_ID["sleep"].ends
    assert stats.last_complete_day(TODAY, MORNING, ends) == yesterday
    assert stats.last_complete_day(TODAY, EVENING, ends) == TODAY


def test_week_leaves_out_today_while_it_is_not_over():
    store = Store(steps_until(TODAY, 812))
    view = period_view(store, BY_ID["steps"], TODAY, 7, 8000, now=EVENING)
    assert view.headline == "10,000 steps"
    assert view.caption == "Average per day, 28 Nov – 4 Dec"
    assert "about the same" in view.trend
    assert rows(view)["Lowest"] == "10,000 steps"
    assert rows(view)["Days with data"] == "7 of 7"
    assert rows(view)["Goal reached"] == "7 of 7 days"
    # Today stays in the chart: an eighth, lighter slot that says so far.
    series = view.series
    assert len(series.points) == 8 and series.partial == 7
    assert series.points[7] == (7, 812)
    assert series.describe(7, 812) == "Today, so far: 812"
    assert series.describe(6, 10000).endswith(": 10,000")
    assert "Today so far: 812 steps." in series.summary


def test_a_past_day_is_complete():
    """With Today moved back to yesterday nothing is left out."""
    yesterday = TODAY - timedelta(days=1)
    store = Store(steps_until(TODAY, 812))
    view = period_view(store, BY_ID["steps"], yesterday, 7, 8000, now=EVENING)
    assert view.caption == "Average per day, 28 Nov – 4 Dec"
    assert view.series.partial is None and len(view.series.points) == 7


def test_trend_matches_the_summary():
    """One rule: the Steps page and Summary ▸ Last 7 Days agree."""
    steps = steps_until(TODAY, 812)
    for n in range(1, 8):
        steps[TODAY - timedelta(days=n)] = 12000
    view = period_view(Store(steps), BY_ID["steps"], TODAY, 7, 8000, now=EVENING)
    assert "20% higher" in view.trend
    line = insight.week(steps, {}, {}, [], TODAY - timedelta(days=1))[0]
    assert line.note == "A day on average, 20% more than in the 4 weeks before."


def test_month_and_year_leave_out_today():
    store = Store(steps_until(TODAY, 0))
    month = period_view(store, BY_ID["steps"], TODAY, 30, 8000, now=EVENING)
    assert month.headline == "10,000 steps"
    assert rows(month)["Days with data"] == "30 of 30"
    assert month.series.partial == 30
    year = period_view(store, BY_ID["steps"], TODAY, 364, 8000, now=EVENING)
    assert year.headline == "10,000 steps"
    assert year.series.partial is None


def test_only_today_has_data():
    store = Store({TODAY: 812})
    view = period_view(store, BY_ID["steps"], TODAY, 7, 8000, now=EVENING)
    assert view.headline == "No Data" and view.tappable
    assert view.series.points[-1] == (7, 812)


def test_last_night_counts_from_noon():
    """Sleep belongs to the morning's date: last night is "so far" in the
    morning and fully counted once it is over at noon."""
    nights = {TODAY - timedelta(days=n): 7.0 for n in range(1, 41)}
    nights[TODAY] = 9.5
    store = Store(nights, "daily_sleep")
    sleep = BY_ID["sleep"]
    morning = period_view(store, sleep, TODAY, 7, 8000, now=MORNING)
    assert morning.headline == with_unit(sleep, 7.0)
    assert morning.series.partial == 7
    assert morning.series.describe(7, 9.5) == f"Today, so far: {sleep.format(9.5)}"
    evening = period_view(store, sleep, TODAY, 7, 8000, now=EVENING)
    assert evening.headline == with_unit(sleep, fmean([7.0] * 6 + [9.5]))
    assert evening.caption.endswith("29 Nov – 5 Dec")
    assert evening.series.partial is None and len(evening.series.points) == 7
    assert evening.series.describe(6, 9.5) == f"Today: {sleep.format(9.5)}"
    # The Summary counts the same nights.
    line = insight.week({}, nights, {}, [], TODAY - timedelta(days=1), TODAY)[0]
    assert line.title == "Sleep" and line.value == text.duration_hours(fmean(
        [7.0] * 6 + [9.5]))


def test_normal_range_is_of_the_days_before_the_day_shown():
    """Rule 2: the 30 days before a past day, without the day itself."""
    yesterday = TODAY - timedelta(days=1)
    rates = {TODAY - timedelta(days=n): 100.0 - n for n in range(1, 41)}
    store = Store(rates, "daily_resting_heart_rate")
    view = period_view(store, BY_ID["heart-rate"], yesterday, 7, 8000, now=EVENING)
    before = [100.0 - n for n in range(2, 32)]
    assert view.series.band == stats.percentile_range(before)
