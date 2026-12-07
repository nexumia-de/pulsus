"""The watch's numbers on a workout page: a ride shows its speed, kinds
on foot their pace (#46)."""
from datetime import datetime, timedelta

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from pulsus.data.records import Workout  # noqa: E402
from pulsus.workouts import numbers  # noqa: E402

START = datetime(2026, 3, 20, 10, 0)
OUTDOOR_CYCLING, OUTDOOR_RUNNING = 0x040000b3, 0x040000b1


def workout(kind, **meta):
    return Workout(1, kind, "x", START, START + timedelta(hours=1), False,
                   {k: (v, "") for k, v in meta.items()})


def test_a_ride_shows_its_average_speed_not_the_pace():
    shown = dict(numbers(workout(OUTDOOR_CYCLING, distanceMeters="24000",
                                 paceAvg="2.50", averageSpeed="6.667")))
    assert shown["Average speed"] == "24.0 km/h"
    assert "Average pace" not in shown
    # The speed takes the pace's place, right after the distance.
    assert [t for t, _ in numbers(workout(OUTDOOR_CYCLING, distanceMeters="24000",
                                          paceAvg="2.50", averageHR="130"))] == [
        "Distance", "Average speed", "Average heart rate"]


def test_a_ride_without_average_speed_takes_it_from_the_pace():
    assert dict(numbers(workout(0x80, paceAvg="2.50")))["Average speed"] == "24.0 km/h"


def test_a_ride_without_a_speed_shows_neither():
    # Amazfish writes "inf" for a pace of 0.
    shown = dict(numbers(workout(OUTDOOR_CYCLING, paceAvg="0", averageSpeed="inf")))
    assert "Average speed" not in shown and "Average pace" not in shown


def test_kinds_on_foot_keep_the_pace():
    shown = dict(numbers(workout(OUTDOOR_RUNNING, paceAvg="5.50", averageSpeed="3.03")))
    assert shown["Average pace"] == "5:30 min/km"
    assert "Average speed" not in shown
