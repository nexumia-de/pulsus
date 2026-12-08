"""The range and labels of a chart's axes, without GTK: an axis that does
not zoom into noise and x labels that never touch (#24)."""
from itertools import pairwise

# Least room between two x-axis labels; closer, only every second (or
# third, ...) label is written.
LABEL_GAP = 12


def label_stride(placed):
    """Write every n-th x label: the smallest n that leaves LABEL_GAP
    between neighbours. placed: (left, width) per label, left to right."""
    for stride in range(1, len(placed) + 1):
        kept = placed[::stride]
        if all(b[0] - (a[0] + a[1]) >= LABEL_GAP for a, b in pairwise(kept)):
            return stride
    return max(1, len(placed))


def y_range(values, zero, span=0, top=None):
    """The (low, high) the y axis must cover. Levels get a margin and at
    least `span`, centred on the data and kept within 0..`top`, so a
    change of 1 % does not fill the chart (#24); bars start at 0."""
    low = 0 if zero else min(values)
    high = max(values, default=0)
    if zero:
        return low, max(high, low + span)
    pad = (high - low) * 0.1 or 1
    low, high = low - pad, high + pad
    if high - low < span:
        middle = (low + high) / 2
        low, high = middle - span / 2, middle + span / 2
    ceiling = None if top is None else max(top, max(values))
    if ceiling is not None and high > ceiling:
        low, high = low - (high - ceiling), ceiling
    if low < 0:
        low, high = 0, high - low
    if ceiling is not None:
        # Data that already fills 0..top: the whole scale, not past it.
        high = min(high, ceiling)
    return low, high
