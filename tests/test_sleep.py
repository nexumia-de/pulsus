"""The night's main sleep from asleep minutes (pulsus.data.sleep): long
wake-ups stay in the night, naps stay out."""
from datetime import date, datetime, timedelta

from pulsus.data import sleep

NIGHT = date(2026, 12, 2)


def at(day, hour, minute=0):
    return datetime(2026, 12, day, hour, minute)


def minutes(a, b):
    while a < b:
        yield a
        a += timedelta(minutes=1)


def test_long_wake_up_keeps_the_rest_of_the_night():
    moments = [*minutes(at(1, 23), at(2, 2, 30)), *minutes(at(2, 3, 45), at(2, 7))]
    s = sleep.main_sleep(NIGHT, moments)
    assert (s.start, s.end) == (at(1, 23), at(2, 7))
    assert s.asleep == timedelta(hours=6, minutes=45)
    assert s.awake == timedelta(hours=1, minutes=15)
    assert len(s.segments) == 2


def test_night_in_three_parts():
    moments = [*minutes(at(1, 22), at(2, 1)), *minutes(at(2, 2, 30), at(2, 4)),
               *minutes(at(2, 5, 30), at(2, 7))]
    s = sleep.main_sleep(NIGHT, moments)
    assert (s.start, s.end) == (at(1, 22), at(2, 7))
    assert s.asleep == timedelta(hours=6)


def test_afternoon_nap_stays_out():
    # 16:00–17:00 nap, 23:00 night: the nap starts before 18:00.
    moments = [*minutes(at(1, 16), at(1, 17)), *minutes(at(1, 19, 30), at(1, 19, 35)),
               *minutes(at(1, 23), at(2, 7))]
    s = sleep.main_sleep(NIGHT, moments)
    assert (s.start, s.end) == (at(1, 23), at(2, 7))
    assert s.asleep == timedelta(hours=8)


def test_nap_close_to_the_night_but_before_evening_stays_out():
    moments = [*minutes(at(1, 17, 30), at(1, 18, 30)), *minutes(at(1, 20), at(2, 4))]
    s = sleep.main_sleep(NIGHT, moments)
    assert s.start == at(1, 20)


def test_sleep_more_than_three_hours_away_stays_out():
    moments = [*minutes(at(1, 23), at(2, 5)), *minutes(at(2, 8, 1), at(2, 9))]
    s = sleep.main_sleep(NIGHT, moments)
    assert (s.start, s.end) == (at(1, 23), at(2, 5))


def test_short_sleep_does_not_join_but_counts_inside_the_night():
    # A 10-minute doze alone does not pull the night out, but one inside
    # the joined night is asleep time.
    moments = [*minutes(at(1, 23), at(2, 2)), *minutes(at(2, 3, 5), at(2, 3, 15)),
               *minutes(at(2, 4, 20), at(2, 7)), *minutes(at(2, 9), at(2, 9, 10))]
    s = sleep.main_sleep(NIGHT, moments)
    assert (s.start, s.end) == (at(1, 23), at(2, 7))
    assert s.asleep == timedelta(hours=3, minutes=10) + timedelta(hours=2, minutes=40)


def test_no_night_from_a_short_doze():
    assert sleep.main_sleep(NIGHT, list(minutes(at(2, 3), at(2, 3, 15)))) is None
    assert sleep.main_sleep(NIGHT, []) is None


def test_night_in_two_parts_wins_against_a_longer_nap():
    # Each half is shorter than the nap, together they are longer.
    morning = [*minutes(at(2, 0), at(2, 2)), *minutes(at(2, 3, 30), at(2, 5)),
               *minutes(at(2, 8, 30), at(2, 11))]
    s = sleep.main_sleep(NIGHT, morning)
    assert (s.start, s.end) == (at(2, 0), at(2, 5))
    assert s.asleep == timedelta(hours=3, minutes=30)
    afternoon = [*minutes(at(1, 13), at(1, 16)), *minutes(at(1, 23), at(2, 1, 45)),
                 *minutes(at(2, 3), at(2, 5, 30))]
    s = sleep.main_sleep(NIGHT, afternoon)
    assert (s.start, s.end) == (at(1, 23), at(2, 5, 30))


def test_afternoon_sleep_does_not_pull_in_the_evening():
    # A long sleep before 18:00 can be the night on its own, but it does
    # not chain through an evening doze into the night.
    moments = [*minutes(at(1, 15), at(1, 17)), *minutes(at(1, 18, 30), at(1, 19)),
               *minutes(at(1, 21, 30), at(2, 1))]
    s = sleep.main_sleep(NIGHT, moments)
    assert (s.start, s.end) == (at(1, 18, 30), at(2, 1))
