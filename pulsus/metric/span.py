"""Which days a metric page shows and how ‹ and › step through them
(#22). No widgets.

A page holds one date, `day`: the day of the Day view, or the day a
week, month or year ends with. The newest period ends today (shown
complete up to the day before, today as a lighter bar, #21); ‹ moves to
the period just before the complete days shown, so periods never
overlap, and › back again; a step that reaches the newest complete day
lands on today, the newest period."""
from datetime import datetime, timedelta

from pulsus import stats, text


def bounds(day, days, now=None, ends=timedelta(days=1)):
    """First and last day whose values the page uses."""
    if days == 1:
        return day, day
    last = stats.last_complete_day(day, now or datetime.now(), ends)
    return last - timedelta(days=days - 1), last


def step(day, days, forward, now=None, ends=timedelta(days=1)):
    """The `day` of the period after (`forward`) or before `day`'s."""
    now = now or datetime.now()
    today = now.date()
    if days == 1:
        return min(day + timedelta(days=1 if forward else -1), today)
    if not forward:
        return bounds(day, days, now, ends)[1] - timedelta(days=days)
    later = day + timedelta(days=days)
    newest = stats.last_complete_day(today, now, ends)
    return today if later >= newest else later


def anchor(day, days, now=None, ends=timedelta(days=1)):
    """`day` as the page draws it: today when the period of `days` days
    up to `day` holds the newest complete days (a week opened on
    yesterday), so the newest period is not also an earlier one."""
    now = now or datetime.now()
    today = now.date()
    day = min(day, today)
    if days > 1 and bounds(day, days, now, ends)[1] >= \
            stats.last_complete_day(today, now, ends):
        return today
    return day


def is_newest(day, now=None):
    return day >= (now or datetime.now()).date()


def has_earlier(day, days, first_day, now=None, ends=timedelta(days=1)):
    """Whether the period before can hold data: `first_day` is the
    first day Amazfish stored (None: unknown, so yes)."""
    return first_day is None or step(day, days, False, now, ends) >= first_day


def label(day, days, now=None, ends=timedelta(days=1)):
    """'Today', 'Fri 5 Dec' or '29 Nov – 5 Dec'."""
    now = now or datetime.now()
    if days == 1:
        return text.day(day, now.date())
    return text.period(*bounds(day, days, now, ends), now.date())
