"""The first page: one card per metric for the chosen day, each with the
number, a short context line and the last seven days, opening its page
(docs/visualisation.md#today)."""
from datetime import date, datetime, timedelta
from statistics import fmean

from gi.repository import Adw, Gtk

from pulsus import insight, stats, text
from pulsus.card import Card
from pulsus.charts import Series
from pulsus.kinds import kind_name
from pulsus.metric.view import scale
from pulsus.metrics import METRICS
from pulsus.newest import Newest

# Two cards side by side as wide as one on a 360 px phone, so also a
# phone in landscape (720 px).
TWO_COLUMNS = "min-width: 700sp"


def spark_series(daily, day, style, metric):
    span = [day - timedelta(days=6 - n) for n in range(7)]
    return Series([(n, daily.get(d)) for n, d in enumerate(span)],
                  "bars" if style == "bars" else "dots", 0, 6, **scale(metric))


class TodayView(Adw.Bin):
    """Today's cards: the first view of the home page (pulsus/home.py),
    which puts the day controls, the title and the banner into its bars."""

    def __init__(self, window):
        super().__init__()
        self.window = window
        self.day = date.today()
        # Showing today follows the clock past midnight; a day picked
        # with ‹ stays (#32).
        self.follow = True
        # The newest day with data that the banner's button showed: a
        # sync moves Today on from it (#26).
        self.jumped = None
        self.refreshed_on = None
        self.title = Adw.WindowTitle(title="Today")
        # Linked in the home page's header, the arrows read as date
        # controls and not as Back (#22).
        self.previous = Gtk.Button(icon_name="go-previous-symbolic",
                                   tooltip_text="Previous Day")
        self.previous.update_property([Gtk.AccessibleProperty.LABEL], ["Previous Day"])
        self.previous.connect("clicked", lambda *_: self.show_day(self.day - timedelta(days=1)))
        self.next = Gtk.Button(icon_name="go-next-symbolic", tooltip_text="Next Day")
        self.next.update_property([Gtk.AccessibleProperty.LABEL], ["Next Day"])
        self.next.connect("clicked", lambda *_: self.show_day(self.day + timedelta(days=1)))
        # Back from an earlier day in one tap: a bottom bar in thumb
        # reach, as a third button would not fit the header at 360 px
        # (toolkit adaptive rules 5 and 10; #22).
        self.to_today = Gtk.Button(label="Go to Today", height_request=44)
        self.to_today.connect("clicked", lambda *_: self.show_day(date.today()))
        self.to_today_bar = Gtk.ActionBar(revealed=False)
        self.to_today_bar.set_center_widget(self.to_today)
        self.newest = Newest(window, self.show_newest)
        self.banner = self.newest.banner

        # One column on a phone, two side by side from TWO_COLUMNS (a
        # breakpoint, not the cards' natural width, decides: #58).
        self.cards = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,
                                 homogeneous=False, min_children_per_line=1,
                                 max_children_per_line=1,
                                 column_spacing=12, row_spacing=12,
                                 valign=Gtk.Align.START)
        self.cards.add_css_class("pulsus-cards")
        self.metric_cards = {}
        for metric in METRICS:
            card = Card(metric.title, metric.icon)
            card.connect("clicked", self._on_metric, metric)
            self.metric_cards[metric.id] = card
            self.cards.append(card)
        self.workout_card = Card("Workouts", "pulsus-workout-symbolic")
        self.workout_card.connect("clicked", lambda *_: window.show_workouts())
        self.cards.append(self.workout_card)
        self.summary_card = Card("Summary", "pulsus-summary-symbolic")
        self.summary_card.connect("clicked", lambda *_: window.show_summary())
        self.cards.append(self.summary_card)
        # Equal minimum widths, so the flow box gives both columns the same
        # width with large text too (cards' minimums differ there, #58).
        self._card_widths = Gtk.SizeGroup(mode=Gtk.SizeGroupMode.HORIZONTAL)
        for child in list(_children(self.cards)):
            child.set_focusable(False)
            self._card_widths.add_widget(child.get_child())

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18,
                      margin_top=12, margin_bottom=24, margin_start=12, margin_end=12)
        box.append(self.cards)
        self.status = self.newest.status
        box.append(self.status)
        clamp = Adw.Clamp(maximum_size=1100, child=box)
        # Breakpoints need a minimum size; the window's is 360×294.
        content = Adw.BreakpointBin(width_request=360, height_request=150,
                                    child=Gtk.ScrolledWindow(
                                        child=clamp,
                                        hscrollbar_policy=Gtk.PolicyType.NEVER))
        two = Adw.Breakpoint.new(Adw.BreakpointCondition.parse(TWO_COLUMNS))
        two.add_setters([self.cards, self.cards],
                        ["min-children-per-line", "max-children-per-line"], [2, 2])
        content.add_breakpoint(two)
        self.set_child(content)
        self.refresh()

    def show_day(self, day):
        self.day = min(day, date.today())
        self.follow = self.day == date.today()
        self.jumped = None
        self.refresh()

    def show_newest(self):
        """The banner's button: the newest day Amazfish has data for."""
        newest = self.newest.last.date()
        self.window.show_today()
        self.show_day(newest)
        self.jumped = self.day

    def date_changed(self):
        """True when the date has changed since the last refresh."""
        return self.refreshed_on != date.today()

    def _on_metric(self, card, metric):
        self.window.show_metric(metric.id, self.day)

    # --- filling the cards ---------------------------------------------

    def refresh(self):
        store = self.window.source.store
        if store is None:
            return
        today, now = date.today(), datetime.now()
        last = store.last_sample()
        if self.newest.arrived(last, now):
            self.newest.say_new_data()
            if self.jumped is not None and self.jumped == self.day:
                self.day = min(last.date(), today)
                self.follow = self.day == today
                self.jumped = None if self.follow else self.day
        if self.day > today or self.follow:
            self.day = today
        self.refreshed_on = today
        # The weekday is the subtitle, not also in the title (#22).
        title = text.day(self.day, today)
        if self.day < today - timedelta(days=1):
            title = text.short_day(self.day) + (
                f" {self.day.year}" if self.day.year != today.year else "")
        self.title.set_title(title)
        self.title.set_subtitle("" if self.day == today else f"{self.day:%A}")
        self.next.set_sensitive(self.day < today)
        self.to_today_bar.set_revealed(self.day < today)
        first = store.first_day()
        self.previous.set_sensitive(first is None or self.day > first)
        since = self.day - timedelta(days=stats.BASELINE_DAYS + 7)
        for metric in METRICS:
            card = self.metric_cards[metric.id]
            # Heart rate: also without any resting value (#31), the
            # card shows the latest reading.
            visible = store.has(metric.table) and bool(
                getattr(store, metric.daily)(since, today)
                or metric.id == "heart-rate"
                and store.daily_heart_rate_range(since, today))
            card.get_parent().set_visible(visible)
            if visible:
                card.show_days(self.day, today)
                getattr(self, "_fill_" + metric.id.replace("-", "_"),
                        self._fill_level)(store, metric, card)
        self._fill_workout(store)
        self._fill_summary(store)
        self.update_status()

    def update_status(self):
        """After a refresh, or when a snapshot failed or worked again."""
        self.newest.update(self.day, datetime.now())

    def _daily(self, store, metric):
        raw = getattr(store, metric.daily)(self.day - timedelta(days=35), self.day)
        return {d: metric.value(v) for d, v in raw.items()}

    def _fill_steps(self, store, metric, card):
        daily = self._daily(store, metric)
        goal = self.window.settings.step_goal
        steps = daily.get(self.day)
        card.progress.set_visible(steps is not None)
        if steps is None:
            card.show("–", "", "No steps stored for this day.",
                      spark_series(daily, self.day, "bars", metric), "no data")
            return
        card.progress.set_fraction(min(1.0, steps / goal))
        card.show(text.number(steps), "steps",
                  f"{steps / goal:.0%} of your goal of {text.number(goal)}.",
                  spark_series(daily, self.day, "bars", metric))

    def _fill_heart_rate(self, store, metric, card):
        daily = self._daily(store, metric)
        value = daily.get(self.day)
        latest = None
        if self.day == date.today():
            for minute in reversed(store.day_minutes(self.day)):
                if minute.heart_rate is not None:
                    latest = minute
                    break
        prefix = "" if latest is None else (
            f"Latest {latest.heart_rate} bpm at "
            f"{text.clock(datetime.fromtimestamp(latest.ts))}. ")
        if value is None:
            measured = self.day in store.daily_heart_rate_range(self.day, self.day)
            reason = ("Too few readings while asleep for a resting heart rate."
                      if measured else "No heart rate stored for this day.")
            card.show("–", "", prefix + reason,
                      spark_series(daily, self.day, "dots", metric), "no data")
            return
        context = prefix + self._normal(metric, daily, value)
        card.show(text.number(value), "bpm resting", context.strip(),
                  spark_series(daily, self.day, "dots", metric))

    def _fill_sleep(self, store, metric, card):
        sleep = store.sleeps(self.day - timedelta(days=35), self.day)
        daily = {d: s.asleep.total_seconds() / 3600 for d, s in sleep.items()}
        night = sleep.get(self.day)
        if night is None:
            card.show("–", "", "No sleep stored for last night.",
                      spark_series(daily, self.day, "bars", metric), "no data")
            return
        earlier = [v for d, v in daily.items() if d < self.day]
        context = f"{text.clock(night.start)}–{text.clock(night.end)}."
        if len(earlier) >= stats.BASELINE_MIN_DAYS:
            typical = fmean(earlier[-stats.BASELINE_DAYS:])
            context += f" Your average is {text.duration_hours(typical)}."
        card.show(text.duration(night.asleep), "asleep", context,
                  spark_series(daily, self.day, "bars", metric))

    def _fill_pai(self, store, metric, card):
        raw = store.daily_pai(self.day - timedelta(days=7), self.day)
        daily = {d: v[1] for d, v in raw.items()}
        if self.day not in raw:
            card.show("–", "", "No PAI stored for this day.",
                      spark_series(daily, self.day, "dots", metric), "no data")
            return
        earned, total = raw[self.day]
        card.progress.set_visible(True)
        card.progress.set_fraction(min(1.0, total / 100))
        card.show(text.number(total), "PAI",
                  f"Last 7 days, {text.number(earned)} earned on this day. "
                  "The watch suggests 100.", spark_series(daily, self.day, "dots", metric))

    def _fill_level(self, store, metric, card):
        daily = self._daily(store, metric)
        value = daily.get(self.day)
        if value is None:
            card.show("–", "", f"No {metric.what} stored for this day.",
                      spark_series(daily, self.day, "dots", metric), "no data")
            return
        card.show(metric.format(value), metric.unit or "average",
                  self._normal(metric, daily, value),
                  spark_series(daily, self.day, "dots", metric))

    def _normal(self, metric, daily, value):
        """Where the value sits in the user's normal range, as text."""
        if not metric.baseline:
            return ""
        band = stats.baseline(daily, self.day)
        if band is None:
            return "Your normal range shows after 14 days of data."
        low, high = band
        where = "within" if low <= value <= high else \
            "below" if value < low else "above"
        unit = f" {metric.unit}" if metric.unit else ""
        return (f"{where.capitalize()} your normal range of "
                f"{metric.format(low)}–{metric.format(high)}{unit}.")

    def _fill_workout(self, store):
        workouts = store.workouts(limit=1)
        self.workout_card.get_parent().set_visible(bool(workouts))
        if not workouts:
            return
        w = workouts[0]
        distance = w.number("distanceMeters")
        parts = [text.day(w.start.date()), text.clock(w.start)]
        if distance:
            parts.append(f"{distance / 1000:.2f} km")
        self.workout_card.show(text.duration(w.duration), kind_name(w),
                               " · ".join(parts))


    def _fill_summary(self, store):
        """The step-goal streak up to the day shown, and what the Summary
        page says about the last seven days' steps."""
        goal = self.window.settings.step_goal
        current = insight.current_streak(store.daily_steps, goal, self.day)
        # Complete days only: today has just begun or is still running.
        last = min(self.day, date.today() - timedelta(days=1))
        steps = store.daily_steps(last - timedelta(days=35), last)
        lines = insight.week(steps, {}, {}, [], last)
        note = (f"Last 7 days: {lines[0].value} steps a day{lines[0].tail}."
                if lines else "")
        self.summary_card.show(
            str(current), "day streak" if current == 1 else "days streak",
            f"At your goal of {text.number(goal)} steps. {note}".strip())


def _children(flowbox):
    child = flowbox.get_first_child()
    while child is not None:
        yield child
        child = child.get_next_sibling()
