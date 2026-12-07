"""The estimated maximum heart rate, without single outliers. No GTK.

A wrist sensor gives a single wrong minute now and then; as the highest
reading it would set every workout's zones for good (#34). A minute
counts only when a reading within a minute before or after is at most
CONFIRM_BPM away; a workout's own maxHR only up to CONFIRM_BPM above the
counted minutes."""
from pulsus.data.values import CONFIRM_BPM, HR_MAX, HR_MIN

# The highest minute of at least ? whose neighbour in time (of the
# minutes from ? on) confirms it.
CONFIRMED = (
    "SELECT max(heartrate) FROM ("
    " SELECT timestamp, heartrate,"
    "  lag(timestamp) OVER w AS t0, lag(heartrate) OVER w AS h0,"
    "  lead(timestamp) OVER w AS t1, lead(heartrate) OVER w AS h1"
    " FROM mi_band_activity WHERE heartrate BETWEEN ? AND ?"
    " WINDOW w AS (ORDER BY timestamp)) "
    "WHERE heartrate >= ? AND ("
    " (timestamp - t0 BETWEEN 1 AND 60 AND abs(heartrate - h0) <= ?)"
    " OR (t1 - timestamp BETWEEN 1 AND 60 AND abs(heartrate - h1) <= ?))")
# How far each try reaches below the plain highest minute: a full window
# over a year of minutes takes a second, over the top few a tenth.
STEP = 50


def confirmed_minutes(db):
    """The highest minute reading with a close one next to it, or None."""
    (top,), = db.execute(
        "SELECT max(heartrate) FROM mi_band_activity WHERE heartrate BETWEEN ? AND ?",
        (HR_MIN, HR_MAX)).fetchall()
    if top is None:
        return None
    low = top
    while True:
        # Minutes from low + CONFIRM_BPM on have every possible
        # confirming neighbour among the minutes from low on.
        low = max(low - STEP, HR_MIN)
        judged = low + CONFIRM_BPM if low > HR_MIN else HR_MIN
        (found,), = db.execute(CONFIRMED, (
            low, HR_MAX, judged, CONFIRM_BPM, CONFIRM_BPM)).fetchall()
        if found is not None or low == HR_MIN:
            return found


def workout_maximums(db):
    """The workouts' own maxHR values in the valid range."""
    values = []
    for (value,) in db.execute("SELECT value FROM sports_meta WHERE key = 'maxHR'"):
        try:
            value = round(float(value))
        except (TypeError, ValueError, OverflowError):
            continue
        if HR_MIN <= value <= HR_MAX:
            values.append(value)
    return values


def highest(db, tables):
    """The estimated maximum heart rate, None without readings."""
    minutes = confirmed_minutes(db) if "mi_band_activity" in tables else None
    values = [minutes] if minutes else []
    if "sports_meta" in tables:
        values += [v for v in workout_maximums(db)
                   if not minutes or v <= minutes + CONFIRM_BPM]
    return max(values) if values else None
