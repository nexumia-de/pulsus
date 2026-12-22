"""The page of one metric: range buttons, the headline number, a trend
sentence, the chart, the numbers behind it and how they are made, and a
bottom bar that steps to the period before or after (#22)."""
from datetime import date

from gi.repository import Adw, GLib, Gtk, Pango

from pulsus.charts import Chart
from pulsus.metric import span
from pulsus.metric.day import DAY_VIEWS, day_view
from pulsus.metric.period import period_view

# Ranges: id, label, number of days.
RANGES = (("day", "Day", 1), ("week", "Week", 7), ("month", "Month", 30),
          ("year", "Year", 364))
DAYS = {r: n for r, _, n in RANGES}
NOUNS = {r: label for r, label, _ in RANGES}
# Cards that show one day (or night) open their page on Day; the others
# show a level that only means something over days (#22).
OPENS_ON_DAY = {"sleep", "steps", "heart-rate"}


def first_range(metric, remembered=None):
    """The range a metric page opens with: the one it last showed, else
    what its card on Today shows."""
    if not isinstance(remembered, str):
        remembered = None
    range_id = remembered or ("day" if metric.id in OPENS_ON_DAY else "week")
    if range_id not in DAYS or range_id == "day" and metric.id not in DAY_VIEWS:
        return "week"
    return range_id


# Under every chart, on the phone and the desktop (#27).
HINT = "Tap or click the chart to see a value."


def _label(value, classes=(), **kw):
    kw.setdefault("xalign", 0)
    kw.setdefault("wrap", True)
    label = Gtk.Label(label=value, **kw)
    for c in classes:
        label.add_css_class(c)
    return label


def _icon_button(icon, tooltip):
    button = Gtk.Button(icon_name=icon, tooltip_text=tooltip)
    button.update_property([Gtk.AccessibleProperty.LABEL], [tooltip])
    return button


class MetricPage(Adw.NavigationPage):
    def __init__(self, window, metric, day, range_id=None):
        super().__init__(title=metric.title, tag=f"metric-{metric.id}")
        self.window = window
        self.metric = metric
        self.day = day
        # At the newest period the page follows the clock, as Today does.
        self.follow = span.is_newest(day)
        self.showed_newest = False
        self.range_id = first_range(metric, range_id)
        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(Adw.HeaderBar())
        toolbar.add_bottom_bar(self._period_bar())
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18,
                      margin_top=12, margin_bottom=24, margin_start=12, margin_end=12)
        clamp = Adw.Clamp(maximum_size=760, child=box)
        toolbar.set_content(Gtk.ScrolledWindow(
            child=clamp, hscrollbar_policy=Gtk.PolicyType.NEVER))
        self.set_child(toolbar)

        # Four slots on every page, 44 px high (#27): a metric without a
        # day view keeps Day, insensitive, so Week stays under the thumb.
        ranges = Gtk.Box(halign=Gtk.Align.CENTER, homogeneous=True)
        ranges.add_css_class("linked")
        ranges.add_css_class("pulsus-ranges")
        self.range_buttons = {}
        self.no_day = None
        group = None
        for range_name, label, _ in RANGES:
            button = Gtk.ToggleButton(label=label)
            ranges.append(button)
            if range_name == "day" and metric.id not in DAY_VIEWS:
                button.set_sensitive(False)
                button.set_tooltip_text(f"{metric.title} has no day view")
                self.no_day = button
                continue
            button.set_group(group)
            group = group or button
            button.connect("toggled", self._on_range, range_name)
            self.range_buttons[range_name] = button
        box.append(ranges)

        self.headline = _label("", ("title-1", "numeric"))
        self.caption = _label("", ("dimmed",))
        self.trend = _label("")
        heading = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        for widget in (self.headline, self.caption, self.trend):
            heading.append(widget)
        box.append(heading)

        self.chart = Chart(height=220)
        frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        frame.add_css_class("card")
        frame.add_css_class("pulsus-chart-card")
        frame.append(self.chart)
        self.hint = _label(HINT, ("caption", "dimmed"))
        frame.append(self.hint)
        box.append(frame)

        self.numbers = Adw.PreferencesGroup(title="Numbers")
        box.append(self.numbers)
        self._rows = []
        about = Adw.PreferencesGroup(title="How It Is Measured")
        about.add(_label(metric.explanation, margin_start=4, margin_end=4))
        box.append(about)

        self.range_buttons[self.range_id].set_active(True)
        self.refresh()

    def _period_bar(self):
        """‹  29 Nov – 5 Dec  ›: taps only, swipes stay with the
        navigation view (docs/visualisation.md, rule 8)."""
        self.previous = _icon_button("go-previous-symbolic", "Previous")
        self.previous.connect("clicked", self._on_step, False)
        self.next = _icon_button("go-next-symbolic", "Next")
        self.next.connect("clicked", self._on_step, True)
        self.period = Gtk.Label(ellipsize=Pango.EllipsizeMode.END)
        self.period.add_css_class("numeric")
        self.newest = Gtk.Button(child=self.period, hexpand=True)
        self.newest.add_css_class("flat")
        self.newest.connect("clicked", self._on_newest)
        bar = Gtk.Box(spacing=6)
        bar.add_css_class("toolbar")
        bar.add_css_class("pulsus-period-bar")
        for widget in (self.previous, self.newest, self.next):
            bar.append(widget)
        return Adw.Clamp(maximum_size=760, child=bar)

    def _on_range(self, button, range_name):
        if button.get_active() and range_name != self.range_id:
            self.range_id = range_name
            self.refresh(stay=False)
            settings = self.window.settings
            settings.ranges[self.metric.id] = range_name
            try:
                self.window.settings_store.save(settings)
            except OSError:
                # Only the range the page opens with next time is lost.
                pass

    def _shown_day(self):
        return span.anchor(self.day, DAYS[self.range_id], ends=self.metric.ends)

    def _on_step(self, button, forward):
        self.day = span.step(self._shown_day(), DAYS[self.range_id], forward,
                             ends=self.metric.ends)
        self.follow = span.is_newest(self.day)
        self.refresh(stay=False)

    def _on_newest(self, *_):
        self.day = date.today()
        self.follow = True
        self.refresh(stay=False)

    def _update_period_bar(self, store, day):
        days, ends = DAYS[self.range_id], self.metric.ends
        noun = NOUNS[self.range_id]
        newest = span.is_newest(day)
        self.period.set_label(span.label(day, days, ends=ends))
        self.next.set_sensitive(not newest)
        self.previous.set_sensitive(
            span.has_earlier(day, days, store.first_day(), ends=ends))
        # At the newest period the label only names the days: it takes
        # no taps but is not dimmed, as it is the bar's information.
        if newest and self.newest.has_focus():
            self.previous.grab_focus()
        self.newest.set_can_target(not newest)
        self.newest.set_focusable(not newest)
        what = "Today" if days == 1 else f"Newest {noun}"
        self.newest.set_tooltip_text(None if newest else f"Go to {what}")
        self.newest.update_property(
            [Gtk.AccessibleProperty.LABEL],
            [self.period.get_label() + ("" if newest else f". Go to {what}")])
        for button, where in ((self.previous, "Previous"), (self.next, "Next")):
            button.set_tooltip_text(f"{where} {noun}")
            button.update_property([Gtk.AccessibleProperty.LABEL], [f"{where} {noun}"])

    def refresh(self, stay=True):
        """`stay`: a page that showed the newest period still shows it
        after the clock moved on (midnight; a week opened on yesterday
        does not follow the clock otherwise). Steps and range changes
        pass False."""
        store = self.window.source.store
        if store is None:
            return
        today = date.today()
        self.day = today if self.follow else min(self.day, today)
        if stay and self.showed_newest and not span.is_newest(self._shown_day()):
            self.day = today
        day = self._shown_day()
        self.showed_newest = span.is_newest(day)
        self._update_period_bar(store, day)
        if self.range_id == "day":
            view = day_view(store, self.metric, day)
        else:
            view = period_view(store, self.metric, day, DAYS[self.range_id],
                               self.window.settings.step_goal)
        self.headline.set_label(view.headline)
        self.caption.set_label(view.caption)
        self.trend.set_label(view.trend)
        self.trend.set_visible(bool(view.trend))
        self.chart.set_series(view.series)
        self.hint.set_label(HINT + (
            " Line: 7-day average." if view.series.has_average() else ""))
        self.hint.set_visible(view.tappable)
        for row in self._rows:
            self.numbers.remove(row)
        self._rows = []
        for title, value in view.rows:
            row = Adw.ActionRow(title=GLib.markup_escape_text(title))
            row.add_suffix(_label(value, ("numeric",), xalign=1, wrap=False))
            self.numbers.add(row)
            self._rows.append(row)
        self.numbers.set_visible(bool(view.rows))
