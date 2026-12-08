"""The week, month and year views leave out the day that has just begun
(#21): the numbers and the trend use complete days only, today stays in
the chart as a lighter bar with "so far"."""
from datetime import date, timedelta

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from pulsus import insight, stats
from pulsus.metric.period import period_view
from pulsus.metrics import BY_ID

TODAY = date(2026, 12, 5)


class Store:
    def __init__(self, steps):
        self.steps = steps

    def daily_steps(self, first, last):
        return {d: v for d, v in self.steps.items() if first <= d <= last}


def steps_until(today, so_far):
    """10,000 steps on each of the last 40 days, `so_far` today."""
    steps = {today - timedelta(days=n): 10000 for n in range(1, 41)}
    steps[today] = so_far
    return steps


def rows(view):
    return dict(view.rows)


def test_last_complete_day():
    assert stats.last_complete_day(TODAY, TODAY) == TODAY - timedelta(days=1)
    yesterday = TODAY - timedelta(days=1)
    assert stats.last_complete_day(yesterday, TODAY) == yesterday


def test_week_leaves_out_today_while_it_is_not_over():
    store = Store(steps_until(TODAY, 812))
    view = period_view(store, BY_ID["steps"], TODAY, 7, 8000, today=TODAY)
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
    view = period_view(store, BY_ID["steps"], yesterday, 7, 8000, today=TODAY)
    assert view.caption == "Average per day, 28 Nov – 4 Dec"
    assert view.series.partial is None and len(view.series.points) == 7


def test_trend_matches_the_summary():
    """One rule: the Steps page and Summary ▸ Last 7 Days agree."""
    steps = steps_until(TODAY, 812)
    for n in range(1, 8):
        steps[TODAY - timedelta(days=n)] = 12000
    view = period_view(Store(steps), BY_ID["steps"], TODAY, 7, 8000, today=TODAY)
    assert "20% higher" in view.trend
    line = insight.week(steps, {}, {}, [], TODAY - timedelta(days=1))[0]
    assert line.note == "A day on average, 20% more than in the 4 weeks before."


def test_month_and_year_leave_out_today():
    store = Store(steps_until(TODAY, 0))
    month = period_view(store, BY_ID["steps"], TODAY, 30, 8000, today=TODAY)
    assert month.headline == "10,000 steps"
    assert rows(month)["Days with data"] == "30 of 30"
    assert month.series.partial == 30
    year = period_view(store, BY_ID["steps"], TODAY, 364, 8000, today=TODAY)
    assert year.headline == "10,000 steps"
    assert year.series.partial is None


def test_only_today_has_data():
    store = Store({TODAY: 812})
    view = period_view(store, BY_ID["steps"], TODAY, 7, 8000, today=TODAY)
    assert view.headline == "No Data" and view.tappable
    assert view.series.points[-1] == (7, 812)
