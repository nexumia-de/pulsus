"""Chart axes that do not make small changes look dramatic (#24): a
minimum span per measure, whole-number ticks for whole-number measures,
x labels that never collide, one route label on a round course."""
from datetime import timedelta

import pytest

gi = pytest.importorskip("gi")
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from pulsus import stats  # noqa: E402
from pulsus.axes import label_stride, y_range  # noqa: E402
from pulsus.metric.period import period_view  # noqa: E402
from pulsus.metric.view import scale  # noqa: E402
from pulsus.metrics import BY_ID, METRICS  # noqa: E402
from pulsus.workout.route import labels  # noqa: E402
from tests.test_period import EVENING, TODAY, Store  # noqa: E402


def axis(values, metric, zero=False, count=4):
    s = scale(metric)
    return stats.nice_ticks(*y_range(values, zero, s["y_span"], s["y_top"]),
                            count, s["y_digits"])


def test_whole_number_measures_get_whole_ticks():
    for metric in METRICS:
        if metric.digits:
            continue
        for values in ([46, 47, 48], [97.2, 97.8], [0], [0.4, 0.6], [12000]):
            ticks, _, _ = axis(values, metric, zero=metric.style == "bars")
            assert all(t == int(t) for t in ticks), (metric.id, values, ticks)


def test_resting_heart_rate_of_46_to_48_is_not_a_big_swing():
    ticks, low, high = axis([46, 47, 48], BY_ID["heart-rate"])
    assert high - low >= 20 and low <= 46 and high >= 48
    assert ticks[1] - ticks[0] == 5          # 35, 40, ... not 47.5


def test_blood_oxygen_stays_at_or_below_100_percent():
    ticks, low, high = axis([97.2, 97.8], BY_ID["spo2"])
    assert high == 100 and high - low >= 10 and ticks == [90, 95, 100]
    ticks, low, high = axis([99, 100], BY_ID["spo2"])
    assert high == 100 and low <= 90


def test_skin_temperature_gets_two_degrees_and_one_decimal():
    ticks, low, high = axis([33.4, 33.6], BY_ID["temperature"])
    assert high - low >= 2 and low <= 33.4 and high >= 33.6
    assert all(round(t, 1) == t for t in ticks)


def test_a_day_without_steps_shows_0_to_1000():
    ticks, low, high = axis([0] * 24, BY_ID["steps"], zero=True)
    assert low == 0 and high == 1000 and all(t == int(t) for t in ticks)


def test_bars_start_at_zero_and_large_ranges_stay():
    _, low, high = axis([8000, 12000], BY_ID["steps"], zero=True)
    assert low == 0 and high >= 12000
    _, low, high = axis([30, 90], BY_ID["stress"])
    assert low <= 30 and high >= 90 and high - low < 100


def test_nice_ticks_without_digits_is_unchanged():
    assert stats.nice_ticks(47.5, 57.5)[0] == [47.5, 50, 52.5, 55, 57.5]
    assert stats.nice_ticks(47.5, 57.5, digits=0)[0] == [45, 50, 55, 60]
    assert stats.nice_ticks(0, 1, digits=0)[0] == [0, 1]


def test_the_period_view_carries_the_measures_axis():
    days = {TODAY - timedelta(days=n): 97.5 for n in range(1, 40)}
    view = period_view(Store(days, "daily_spo2"), BY_ID["spo2"], TODAY, 7, 8000,
                       now=EVENING)
    assert (view.series.y_span, view.series.y_top, view.series.y_digits) == (10, 100, 0)


def test_x_labels_skip_every_second_when_they_would_touch():
    assert label_stride([(0, 20), (40, 20), (80, 20)]) == 1
    # "Jun" and "Jul" 2 px apart: every second label only.
    assert label_stride([(0, 20), (22, 20), (44, 20), (66, 20)]) == 2
    assert label_stride([]) == 1


def test_round_course_has_one_label():
    assert labels((100, 100), (110, 105)) == [((100, 100), "Start and end", True)]
    apart = labels((100, 100), (200, 100))
    assert [text for _, text, _ in apart] == ["Start", "End"]


def test_data_filling_the_whole_scale_stays_within_it():
    # Stress readings of 5 to 95 on the Day view: 0-100, not 0-150.
    ticks, low, high = axis([5, 50, 95], BY_ID["stress"])
    assert (low, high) == (0, 100) and ticks == [0, 25, 50, 75, 100]
    _, low, high = axis([0, 100], BY_ID["spo2"], count=2)
    assert (low, high) == (0, 100)


def test_hint_names_the_line_only_when_it_has_points():
    # Three days in a week are too few for a 7-day average.
    days = {TODAY - timedelta(days=n): 40.0 for n in (1, 3, 5)}
    view = period_view(Store(days, "daily_hrv"), BY_ID["hrv"], TODAY, 7, 8000,
                       now=EVENING)
    assert view.series.average and not view.series.has_average()
