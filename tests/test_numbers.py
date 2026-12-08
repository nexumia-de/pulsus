"""The written-out numbers say what they mean (#25): no doubled unit,
no busiest hour without steps, no comparison with weeks that are not
there, counts that say they are counts."""
from datetime import date, datetime, time, timedelta

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from test_insight import workout

from pulsus import insight
from pulsus.data.records import Minute
from pulsus.metric.day import day_view
from pulsus.metric.period import period_view
from pulsus.metric.view import with_unit
from pulsus.metrics import BY_ID

TODAY = date(2026, 12, 5)
EVENING = datetime.combine(TODAY, time(18, 30))


def back(n):
    return TODAY - timedelta(days=n)


class Store:
    def __init__(self, sleep=None, minutes=()):
        self.sleep, self.minutes = sleep or {}, list(minutes)

    def daily_sleep(self, first, last):
        return {d: v for d, v in self.sleep.items() if first <= d <= last}

    def day_minutes(self, day):
        return self.minutes


def test_sleep_duration_has_no_second_unit():
    sleep = BY_ID["sleep"]
    assert with_unit(sleep, 8 + 16 / 60) == "8 h 16 min"
    assert with_unit(BY_ID["steps"], 7512) == "7,512 steps"
    store = Store({back(n): timedelta(hours=7, minutes=n % 50) for n in range(1, 400)})
    for days in (7, 30, 364):
        view = period_view(store, sleep, TODAY, days, 8000, now=EVENING)
        for text in (view.headline, view.series.summary, *(v for _, v in view.rows)):
            assert "min h" not in text and "h h" not in text, text


def test_a_day_without_steps_has_no_busiest_hour():
    start = datetime.combine(TODAY, time(0, 0))
    minutes = [Minute(int((start + timedelta(minutes=m)).timestamp()), 0, 60, 0)
               for m in range(120)]
    view = day_view(Store(minutes=minutes), BY_ID["steps"], TODAY)
    assert dict(view.rows) == {"Total": "0", "Busiest hour": "–"}
    minutes[90].steps = 40
    view = day_view(Store(minutes=minutes), BY_ID["steps"], TODAY)
    assert dict(view.rows)["Busiest hour"] == "01:00–02:00"


def test_workouts_are_not_compared_before_14_earlier_days():
    """4 days of history: no "4 weeks before", the same as steps."""
    steps = {back(n): 9000 for n in range(4)}
    workouts = [workout(1, back(1), 60), workout(2, back(2), 30),
                workout(3, back(3), 16)]
    lines = {line.title: line for line in insight.week(steps, {}, {}, workouts, TODAY)}
    assert lines["Steps"].note == "A day on average over 4 days."
    assert lines["Workouts"].value == "3 workouts, 1 h 46 min"
    assert lines["Workouts"].note == "Over 4 days."
    # 20 earlier days: compared, per week of those days.
    steps = {back(n): 9000 for n in range(27)}
    workouts += [workout(4, back(20), 30), workout(5, back(15), 30)]
    lines = {line.title: line for line in insight.week(steps, {}, {}, workouts, TODAY)}
    assert lines["Workouts"].note == "0.7 a week in the 4 weeks before."
    one = insight.week({}, {}, {}, [workout(1, TODAY, 40)], TODAY)
    assert one[0].value == "1 workout, 40 min" and one[0].note == "Over 1 day."


def test_today_card_sentence_reads_as_one():
    steps = {back(n): 10000 for n in range(35)}
    line = insight.week(steps, {}, {}, [], TODAY)[0]
    assert f"Last 7 days: {line.value} steps a day{line.tail}." == \
        "Last 7 days: 10,000 steps a day, about the same as in the 4 weeks before."
    line = insight.week({back(n): 10000 for n in range(3)}, {}, {}, [], TODAY)[0]
    assert line.tail == " over 3 days"


def test_most_steps_record_opens_that_day():
    record = insight.records({back(3): 15321, back(2): 9000}, [])[0]
    assert (record.metric, record.when, record.workout_id) == ("steps", back(3), None)
