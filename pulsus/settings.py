"""Pulsus's own preferences on disk: style, the daily step goal, the
maximum heart rate for the zones and the range each metric page last
showed. Pulsus keeps no health data of its own; the snapshot of
Amazfish's database is a cache. No GTK."""
from dataclasses import dataclass, field

from phosh_toolkit.settings import JsonStore, app_dir

VERSION = 1
STEP_GOALS = (4000, 6000, 8000, 10000, 12000, 15000)
# What the preferences accept as a maximum heart rate.
MAX_HEART_RATE = (100, 230)


@dataclass
class Settings:
    style: str = "system"
    step_goal: int = 8000
    # For the heart-rate zones; 0: the highest reading Amazfish stored.
    max_heart_rate: int = 0
    # The range each metric page last showed: metric id -> "day", "week",
    # "month" or "year" (#22).
    ranges: dict = field(default_factory=dict)

    def __post_init__(self):
        # A hand-edited or broken value must not stop every metric page.
        if not isinstance(self.ranges, dict):
            self.ranges = {}


def config_dir():
    return app_dir("config", "pulsus")


def cache_dir():
    return app_dir("cache", "pulsus")


class Store(JsonStore):
    def __init__(self, path=None):
        super().__init__(path or config_dir() / "settings.json", Settings, VERSION)
