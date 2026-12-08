"""A card of the Today page: a tappable card with icon and title, value
and unit, a context line, an optional progress bar and a sparkline with
its first and last day under it."""
from datetime import date, timedelta

from gi.repository import Gtk

from pulsus.charts import Chart

# A card's natural width: wider than any column, so that Today's flow box
# gives every column the same share of the width and measures each card's
# height at the width it really gets (#58). GtkFlowBox measures a line's
# height at the items' natural width and adds the rest only when it
# allocates; the number of columns comes from Today's breakpoint instead.
FILL_WIDTH = 10_000


def _label(value, classes=(), **kw):
    kw.setdefault("xalign", 0)
    label = Gtk.Label(label=value, **kw)
    for c in classes:
        label.add_css_class(c)
    return label


class _FillLayout(Gtk.BinLayout):
    """The button's own layout, asking for FILL_WIDTH as natural width."""

    def do_measure(self, widget, orientation, for_size):
        minimum, natural, minimum_baseline, natural_baseline = \
            Gtk.BinLayout.do_measure(self, widget, orientation, for_size)
        if orientation == Gtk.Orientation.HORIZONTAL:
            # Baselines are vertical only.
            return minimum, max(natural, FILL_WIDTH), -1, -1
        return minimum, natural, minimum_baseline, natural_baseline


class Card(Gtk.Button):
    """A tappable card: icon and title, value and unit, context, sparkline."""

    def __init__(self, title, icon):
        super().__init__(layout_manager=_FillLayout())
        self.add_css_class("card")
        self.add_css_class("pulsus-card")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        head = Gtk.Box(spacing=8)
        head.append(Gtk.Image(icon_name=icon, accessible_role=Gtk.AccessibleRole.PRESENTATION))
        head.append(_label(title, ("heading",), hexpand=True))
        head.append(Gtk.Image(icon_name="go-next-symbolic",
                              accessible_role=Gtk.AccessibleRole.PRESENTATION))
        box.append(head)
        value_box = Gtk.Box(spacing=6)
        self.value = _label("", ("title-1", "numeric"))
        self.unit = _label("", ("dimmed",), valign=Gtk.Align.BASELINE_FILL)
        value_box.append(self.value)
        value_box.append(self.unit)
        box.append(value_box)
        self.context = _label("", ("dimmed",), wrap=True, width_chars=20)
        box.append(self.context)
        self.progress = Gtk.ProgressBar(visible=False)
        box.append(self.progress)
        self.spark = Chart(height=44, compact=True)
        box.append(self.spark)
        # Which bar is which (#27): the first day on the left, the day
        # shown on the right, also when that day has no value yet.
        self.spark_days = Gtk.CenterBox(
            accessible_role=Gtk.AccessibleRole.PRESENTATION)
        self.spark_first = _label("", ("caption", "dimmed"))
        self.spark_last = _label("", ("caption", "dimmed"), xalign=1)
        self.spark_days.set_start_widget(self.spark_first)
        self.spark_days.set_end_widget(self.spark_last)
        box.append(self.spark_days)
        self.set_child(box)
        self.title = title

    def show_days(self, day, today=None):
        """Name the sparkline's ends: the first of its 7 days and the day
        shown ("Today" for today)."""
        today = today or date.today()
        self.spark_first.set_label(f"{day - timedelta(days=6):%a}")
        self.spark_last.set_label("Today" if day == today else f"{day:%a}")

    def show(self, value, unit, context, spark=None, accessible=""):
        self.value.set_label(value)
        self.unit.set_label(unit)
        self.context.set_label(context)
        self.context.set_visible(bool(context))
        self.spark.set_visible(spark is not None)
        self.spark_days.set_visible(spark is not None)
        if spark is not None:
            self.spark.set_series(spark)
        self.update_property([Gtk.AccessibleProperty.LABEL],
                             [f"{self.title}: {accessible or value + ' ' + unit}. {context}"])
