"""Numbers behind the charts: personal normal range, rolling average,
trend against the weeks before, and axis ticks. No GTK.

The rules (docs/visualisation.md): compare with the user's own past,
not with population norms; say nothing until there is enough data; call
a small change "about the same".
"""
import math
from datetime import datetime, time, timedelta
from statistics import fmean, quantiles

# Days of data the normal range needs, and how far back it looks.
BASELINE_MIN_DAYS = 14
BASELINE_DAYS = 30
# Below this relative change a trend is "about the same".
SAME = 0.05


def percentile_range(values, low=10, high=90):
    """The range of the middle 80 % of `values` (10th to 90th
    percentile): the user's usual days, without the odd ones."""
    values = sorted(values)
    if len(values) < 2:
        return None
    q = quantiles(values, n=100, method="inclusive")
    return q[low - 1], q[high - 1]


def baseline(daily, before, days=BASELINE_DAYS, minimum=BASELINE_MIN_DAYS):
    """The user's normal range: the middle 80 % of the daily values in the
    `days` days before `before` (a date, not included). None while fewer
    than `minimum` days have a value."""
    values = [v for d, v in daily.items()
              if before - timedelta(days=days) <= d < before]
    if len(values) < minimum:
        return None
    return percentile_range(values)


def rolling_mean(daily, all_days, window=7):
    """date -> mean of the values in the `window` days up to that date,
    for every date in `all_days` that has at least half a window of
    values; a gap in the data stays a gap."""
    result = {}
    for d in all_days:
        values = [daily[d - timedelta(days=n)] for n in range(window)
                  if d - timedelta(days=n) in daily]
        if d in daily and len(values) * 2 >= window:
            result[d] = fmean(values)
    return result


def compare(recent, earlier):
    """Relative change of the mean of `recent` against `earlier`: a float
    (0.12 = 12 % more), or None if either has no values."""
    if not recent or not earlier:
        return None
    before = fmean(earlier)
    if before == 0:
        return None
    return fmean(recent) / before - 1


def last_complete_day(day, now=None, ends=timedelta(days=1)):
    """`day` once it is over at `now`, else the day before. A day is over
    `ends` after its midnight: a calendar day at the next midnight, a
    night (the morning's date) at noon. A day that has just begun holds
    only a part of its steps, so averages and trends stop the day before
    it (#21)."""
    now = now or datetime.now()
    over = datetime.combine(day, time()) + ends <= now
    return day if over else day - timedelta(days=1)


def split(daily, last, recent_days=7, earlier_days=28):
    """(recent, earlier): the values of the `recent_days` days up to
    `last` and of the `earlier_days` days before them. The one rule for
    the trend on every page and in the Summary."""
    recent = [v for d, v in daily.items()
              if last - timedelta(days=recent_days) < d <= last]
    earlier = [v for d, v in daily.items()
               if last - timedelta(days=recent_days + earlier_days) < d
               <= last - timedelta(days=recent_days)]
    return recent, earlier


def trend_sentence(daily, last, what, recent_days=7, earlier_days=28,
                   lead="Last 7 days"):
    """'Last 7 days: steps 9% higher than in the 4 weeks before.' or
    None. `last` is the last complete day (`last_complete_day`); an
    earlier period says so in `lead` ("7 days to 30 Nov", #22)."""
    recent, earlier = split(daily, last, recent_days, earlier_days)
    if len(earlier) < BASELINE_MIN_DAYS or len(recent) < 3:
        return None
    change = compare(recent, earlier)
    if change is None:
        return None
    period = f"the {earlier_days // 7} weeks before"
    if abs(change) < SAME:
        return f"{lead}: {what} about the same as in {period}."
    direction = "higher" if change > 0 else "lower"
    return f"{lead}: {what} {abs(change):.0%} {direction} than in {period}."


def nice_ticks(low, high, count=4, digits=None):
    """Round axis ticks covering [low, high]: (ticks, axis_low, axis_high).

    digits: the decimals the measure is shown with (0 for whole numbers
    like steps, bpm, %); no tick then has more, so a whole-number measure
    never gets 47.5 or 0.25 on its axis (#24)."""
    if high <= low:
        high = low + 1
    raw = (high - low) / count
    magnitude = 10 ** math.floor(math.log10(raw))
    smallest = 0 if digits is None else 10 ** -digits

    def fits(m):
        step = m * magnitude
        if step < raw or step < smallest * (1 - 1e-9):
            return False
        # 2.5 × 10^n has one more decimal than 10^n.
        return digits is None or m != 2.5 or magnitude * (1 + 1e-9) >= 10 * smallest

    step = next((m * magnitude for m in (1, 2, 2.5, 5, 10) if fits(m)), smallest)
    axis_low = math.floor(low / step + 1e-9) * step
    axis_high = math.ceil(high / step - 1e-9) * step
    n = round((axis_high - axis_low) / step)
    places = 10 if digits is None else digits + 1
    return [round(axis_low + i * step, places) for i in range(n + 1)], \
        round(axis_low, places), round(axis_high, places)
