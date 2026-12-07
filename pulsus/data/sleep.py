"""The night's main sleep from the minutes the watch marked as asleep
(docs/amazfish-data.md#sleep). No GTK."""
from datetime import datetime, time, timedelta

from pulsus.data.records import Sleep

# One night runs from noon to noon and belongs to the morning's date.
NIGHT_START = time(12, 0)
# Other sleeps join the night only from this evening hour on, so
# afternoon naps stay out.
EVENING = time(18, 0)
# Sleep minutes closer than this belong to the same sleep.
SLEEP_GAP = timedelta(minutes=60)
# Shorter sleeps (naps in the evening) are not the night's sleep.
SLEEP_MIN = timedelta(minutes=20)
# A longer wake-up still belongs to the night if the sleep after (or
# before) it is at most this far from the rest of the night.
NIGHT_GAP = timedelta(hours=3)


def window(night):
    """The minutes that belong to `night` (the morning's date): noon to
    noon."""
    start = datetime.combine(night - timedelta(days=1), NIGHT_START)
    return start, start + timedelta(days=1)


def _asleep(sleep):
    return sum((b - a for a, b in sleep), timedelta())


def _sleeps(moments):
    """Runs of asleep minutes, joined across wake-ups up to SLEEP_GAP:
    a list of sleeps, each a list of [start, end] runs."""
    minute = timedelta(minutes=1)
    segments = []
    for t in moments:
        if segments and t - segments[-1][1] <= minute:
            segments[-1][1] = t + minute
        else:
            segments.append([t, t + minute])
    sleeps = []
    for seg in segments:
        if sleeps and seg[0] - sleeps[-1][-1][1] <= SLEEP_GAP:
            sleeps[-1].append(seg)
        else:
            sleeps.append([seg])
    return sleeps


def main_sleep(night, moments):
    """The Sleep of `night` from the asleep minutes `moments` (datetimes,
    oldest first), or None.

    The night is the sleep with the most asleep time plus every other
    sleep of at least SLEEP_MIN that starts after EVENING and lies within
    NIGHT_GAP of the night, so one long wake-up does not cut the night in two."""
    sleeps = _sleeps(moments)
    if not sleeps:
        return None
    main = max(sleeps, key=_asleep)
    if _asleep(main) < SLEEP_MIN:
        return None
    evening = datetime.combine(night - timedelta(days=1), EVENING)
    start, end = main[0][0], main[-1][1]
    joined = True
    while joined:
        joined = False
        for s in sleeps:
            a, b = s[0][0], s[-1][1]
            if (start <= a and b <= end) or a < evening or _asleep(s) < SLEEP_MIN:
                continue
            if a - end <= NIGHT_GAP and start - b <= NIGHT_GAP:
                start, end = min(start, a), max(end, b)
                joined = True
    segments = [(a, b) for s in sleeps for a, b in s if start <= a and b <= end]
    return Sleep(night, start, end, sum((b - a for a, b in segments), timedelta()),
                 segments)
