"""The view of a week, a month (one value per day) or a year (52 weekly
averages), with the trend sentence and the normal range. No widgets.

Numbers and the trend use complete days only: while the day shown is
not over (a night: until noon, `Metric.ends`), they stop the day before,
and its value so far is an extra, lighter bar at the end of the week and
month charts (#21)."""
from datetime import datetime, timedelta
from statistics import fmean

from pulsus import stats, text
from pulsus.charts import Series
from pulsus.metric.view import View, axis, daily_values, scale, with_unit


def goal_of(metric, step_goal):
    return step_goal if metric.id == "steps" else 100 if metric.id == "pai" else None


def _year_series(metric, daily, first, days, goal):
    weeks = []
    for w in range(days // 7):
        start = first + timedelta(days=7 * w)
        values = [daily[start + timedelta(days=n)] for n in range(7)
                  if start + timedelta(days=n) in daily]
        weeks.append((w, fmean(values) if values else None, start))
    starts = {w: s for w, _, s in weeks}
    return Series([(w, v) for w, v, _ in weeks],
                  "bars" if metric.style == "bars" else "line", 0, len(weeks) - 1,
                  y_format=lambda v: axis(metric, v),
                  describe=lambda x, y: f"Week of {text.short_day(starts[x])}: "
                                        f"{metric.format(y)}",
                  x_labels=[(w, f"{s:%b}") for w, _, s in weeks if s.day <= 7],
                  goal=goal, **scale(metric))


def _day_series(metric, daily, first, day, days, goal, so_far, today):
    """One slot per day for the `days` days from `first`, then today's
    value so far (`so_far`: (date, value) or None) in a lighter extra
    slot. The normal range is that of the days before `day`."""
    span = [first + timedelta(days=n) for n in range(days)]
    points = [(n, daily.get(d)) for n, d in enumerate(span)]
    partial = None
    if so_far is not None:
        partial = len(span)
        span.append(so_far[0])
        points.append((partial, so_far[1]))

    def describe(x, y):
        when = text.day(span[x], today) + (", so far" if x == partial else "")
        return f"{when}: {metric.format(y)}"

    series = Series(points, metric.style, 0, len(span) - 1,
                    y_format=lambda v: axis(metric, v), describe=describe,
                    x_labels=[(n, text.short_day(span[n]))
                              for n in range(0, len(span), 1 if days <= 7 else 7)],
                    goal=goal, partial=partial, **scale(metric))
    if metric.style == "dots":
        mean = stats.rolling_mean(daily, span)
        series.average = [(n, mean.get(d)) for n, d in enumerate(span)]
    if metric.baseline:
        series.band = stats.baseline(daily, day)
    return series


def period_view(store, metric, day, days, step_goal, now=None):
    """The `days` complete days up to `day` (up to the day before while
    `day` is not over at `now`); more than a month shows weeks."""
    now = now or datetime.now()
    today = now.date()
    goal = goal_of(metric, step_goal)
    last = stats.last_complete_day(day, now, metric.ends)
    first = last - timedelta(days=days - 1)
    since = min(first, last - timedelta(days=stats.BASELINE_DAYS + 7 * 4))
    daily = daily_values(store, metric, since, day)
    # Today's value so far stays out of every number.
    so_far = (day, daily.pop(day)) if last < day and day in daily else None
    year = days > 31
    if year:
        series = _year_series(metric, daily, first, days, goal)
    else:
        series = _day_series(metric, daily, first, day, days, goal, so_far, today)
    values = [v for x, v in series.points if v is not None and x != series.partial]
    slots = len(series.points) - (series.partial is not None)
    period = text.period(first, last, today)
    today_text = ""
    if series.partial is not None:
        today_text = f" Today so far: {with_unit(metric, so_far[1])}."
    if not values:
        series.summary = f"{metric.title}: no data for {period}.{today_text}"
        return View(series, "No Data",
                    f"Amazfish has stored no {metric.what} for {period}.",
                    tappable=series.partial is not None)
    average = fmean(values)
    if metric.id == "pai":
        what = "Average 7-day total"
    elif year and metric.style != "bars":
        what = "Average of the weekly averages"
    else:
        what = "Average per day"
    per = " a day" if metric.style == "bars" and metric.id != "pai" else ""
    series.summary = (f"{metric.title}, {period}: average {with_unit(metric, average)}"
                      f"{per}, lowest {metric.format(min(values))}, highest "
                      f"{metric.format(max(values))}.{today_text}")
    rows = [("Average", with_unit(metric, average)),
            ("Lowest", with_unit(metric, min(values))),
            ("Highest", with_unit(metric, max(values))),
            (f"{'Weeks' if year else 'Days'} with data", f"{len(values)} of {slots}")]
    if metric.id == "steps" and not year:
        reached = sum(1 for v in values if v >= step_goal)
        rows.append(("Goal reached", f"{reached} of {len(values)} days"))
    if metric.baseline:
        band = stats.baseline(daily, day)
        rows.append(("Your normal range",
                     f"{metric.format(band[0])}–{with_unit(metric, band[1])}"
                     if band else "after 14 days of data"))
    newest = last >= stats.last_complete_day(today, now, metric.ends)
    lead = "Last 7 days" if newest else f"7 days to {text.short_day(last)}"
    trend = "" if year else stats.trend_sentence(daily, last, metric.what,
                                                 lead=lead) or ""
    return View(series, with_unit(metric, average), f"{what}, {period}", trend, rows)
