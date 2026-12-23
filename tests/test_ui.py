"""The pages through the real widgets with the demo database: Today, every
metric in every range, workouts, preferences, a new snapshot, and the
page shown without a database. Needs a display (CI runs pytest under
xvfb-run)."""
import os
import shutil

import pytest

if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
    pytest.skip("needs a display", allow_module_level=True)

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from pulsus import data, settings  # noqa: E402
from pulsus.data import location, source  # noqa: E402
from pulsus.metrics import METRICS  # noqa: E402


@pytest.fixture(scope="module")
def app():
    """One application for all tests: a second one with the same id can't
    register on the session bus."""
    from pulsus.main import Application
    application = Application()
    application.register(None)
    Adw.init()
    # A popped page leaves the stack at once, not after its animation.
    Gtk.Settings.get_default().set_property("gtk-enable-animations", False)
    yield application


def iterate(times=20):
    ctx = GLib.MainContext.default()
    for _ in range(times):
        while ctx.pending():
            ctx.iteration(False)


def visible(window):
    """The page on top, or the view shown if that is the home page."""
    page = window.nav.get_visible_page()
    if window.home is not None and page is window.home:
        return page.stack.get_visible_child()
    return page


def new_window(app, path):
    from pulsus.window import Window
    window = Window(app, source.Source(path, watch=False), settings.Store())
    window.present()
    iterate()
    return window


def test_today_metrics_and_workouts(app, demo_db, tmp_path):
    from pulsus.metric import RANGES, MetricPage
    from pulsus.preferences import PreferencesDialog
    from pulsus.today import TodayView
    from pulsus.workout.page import WorkoutPage
    from pulsus.workouts import WorkoutsView

    db = tmp_path / "amazfish.kexi"
    shutil.copy(demo_db, db)
    window = new_window(app, db)
    today = visible(window)
    assert isinstance(today, TodayView)
    for metric in METRICS:
        card = today.metric_cards[metric.id]
        assert card.get_parent().get_visible(), metric.id
        # Shortly after midnight the new day has no resting heart rate yet:
        # it needs 30 asleep minutes (tests/test_data.py, #69).
        measured = today.day in getattr(window.source.store, metric.daily)(today.day, today.day)
        assert measured or metric.id == "heart-rate", metric.id
        assert (card.value.get_label() not in ("", "–")) == measured, metric.id
    assert today.workout_card.get_parent().get_visible()
    assert not today.banner.get_revealed()
    assert not today.next.get_sensitive()

    # Every metric in every range it has.
    for metric in METRICS:
        today.metric_cards[metric.id].emit("clicked")
        iterate()
        page = visible(window)
        assert isinstance(page, MetricPage) and page.metric is metric
        for range_name, _, _ in RANGES:
            button = page.range_buttons.get(range_name)
            if button is None:
                continue
            button.set_active(True)
            iterate()
            assert page.headline.get_label() and page.headline.get_label() != "No Data", \
                (metric.id, range_name)
            assert page.chart.series is not None and page.chart.series.summary
            # The line is named (#24).
            assert ("Line: 7-day average" in page.hint.get_label()) == \
                page.chart.series.has_average(), (metric.id, range_name)
        window.nav.pop()
        iterate()

    # The day before.
    today.previous.emit("clicked")
    iterate()
    assert today.title.get_title() == "Yesterday"
    assert today.next.get_sensitive()
    today.next.emit("clicked")
    iterate()

    today.workout_card.emit("clicked")
    iterate()
    workouts = visible(window)
    assert isinstance(workouts, WorkoutsView)
    latest = window.source.store.workouts(limit=1)[0]
    window.show_workout(latest.id)
    iterate()
    page = visible(window)
    assert isinstance(page, WorkoutPage)
    # The copied database has no track files next to it: no route, but
    # the zones from the stored minutes.
    assert page.route is None and page.splits is None
    assert page.zones is not None
    window.nav.pop_to_page(window.home)

    # Summary: from the card, with streak, the week and records; a
    # record opens its workout.
    from pulsus.summary import SummaryView
    assert "streak" in today.summary_card.unit.get_label()
    today.summary_card.emit("clicked")
    iterate()
    summary = visible(window)
    assert isinstance(summary, SummaryView)
    titles = [g.get_title() for g in summary.groups]
    assert titles == ["Last 7 Days", "Step Goal Streak", "Records"]
    # Most Steps in a Day opens that day's steps; back is the Summary (#25).
    most = next(r for r in summary.records if r.metric == "steps")
    summary.record_rows[most.title].emit("activated")
    iterate()
    steps_day = visible(window)
    assert isinstance(steps_day, MetricPage)
    assert (steps_day.metric.id, steps_day.day, steps_day.range_id) == \
        ("steps", most.when, "day")
    assert window.nav.get_previous_page(steps_day) is window.home
    window.nav.pop()
    iterate()
    assert visible(window) is summary
    window.nav.pop_to_page(window.home)
    app.activate_action("show-summary")
    iterate()
    assert isinstance(visible(window), SummaryView)
    window.nav.pop_to_page(window.home)

    # About: the troubleshooting page says what the database holds.
    app.activate_action("about")
    iterate()
    assert "mi_band_activity:" in app.about.get_debug_info()
    app.about.close()

    # The step goal changes the card at once and is kept.
    dialog = PreferencesDialog(window)
    dialog.goal_row.set_selected(settings.STEP_GOALS.index(12000))
    iterate()
    assert "12,000" in today.metric_cards["steps"].context.get_label()
    assert settings.Store().load().step_goal == 12000
    window.destroy()


def test_today_just_after_midnight_has_no_resting_heart_rate_yet(app, tmp_path):
    """#69: the data ends at 00:00 today, whatever time the test runs."""
    from datetime import date, datetime, time
    from pulsus import demo
    midnight = datetime.combine(date.today(), time())
    window = new_window(app, demo.create(tmp_path / "amazfish.kexi", now=midnight, days=10))
    cards = window.today.metric_cards
    assert [m.id for m in METRICS if cards[m.id].value.get_label() == "–"] == ["heart-rate"]
    context = cards["heart-rate"].context.get_label()
    assert context.startswith("Latest ") and context.endswith(
        "Too few readings while asleep for a resting heart rate."), context
    window.destroy()


def test_design_polish(app, demo_db, tmp_path):
    """Range slots, card heights, the Summary icon and the sparklines'
    days (#27)."""
    from datetime import date, timedelta
    from pulsus.metric import RANGES
    from pulsus.metric.page import HINT
    db = tmp_path / "amazfish.kexi"
    shutil.copy(demo_db, db)
    window = new_window(app, db)
    today = visible(window)
    assert not today.cards.get_homogeneous()
    icon = today.summary_card.get_child().get_first_child().get_first_child()
    assert icon.get_icon_name() == "pulsus-summary-symbolic"
    steps = today.metric_cards["steps"]
    first = date.today() - timedelta(days=6)
    assert (steps.spark_first.get_label(), steps.spark_last.get_label()) == \
        (f"{first:%a}", "Today")
    assert steps.spark_days.get_visible()
    assert not today.workout_card.spark_days.get_visible()
    today.previous.emit("clicked")
    iterate()
    yesterday = date.today() - timedelta(days=1)
    assert steps.spark_last.get_label() == f"{yesterday:%a}"
    today.next.emit("clicked")
    iterate()

    # Four slots on every metric page; PAI's Day is there but off.
    for metric in METRICS:
        window.show_metric(metric.id, date.today())
        iterate()
        page = visible(window)
        ranges = page.range_buttons["week"].get_parent()
        assert ranges.has_css_class("pulsus-ranges")
        buttons = list(_children(ranges))
        assert [b.get_label() for b in buttons] == [r[1] for r in RANGES]
        if metric.id == "pai":
            assert "day" not in page.range_buttons
            assert not page.no_day.get_sensitive()
            assert page.no_day.get_tooltip_text() == "PAI has no day view"
        else:
            assert page.no_day is None
            assert all(b.get_sensitive() for b in buttons)
        assert page.hint.get_label().startswith(HINT)
        # The CSS gives every range button the 44 px touch target.
        assert all(b.measure(Gtk.Orientation.VERTICAL, -1)[0] >= 44 for b in buttons)
        window.nav.pop()
        iterate()
    window.destroy()


@pytest.mark.parametrize("width, narrow", [(360, True), (1000, False)])
def test_workouts_and_summary_are_views_beside_today(app, demo_db, tmp_path, width, narrow):
    """#23: Today, Workouts and Summary are peer views, switched from a bar
    at the bottom on a phone and from the header when wide; not in the
    menu any more. The day arrows belong to Today only."""
    from pulsus.window import Window
    db = tmp_path / "amazfish.kexi"
    shutil.copy(demo_db, db)
    window = Window(app, source.Source(db, watch=False), settings.Store())
    window.set_default_size(width, 700)
    window.present()
    iterate()
    home = window.home
    assert home.bar.get_reveal() == narrow
    assert (home.header.get_title_widget() is home.switcher) == (not narrow)
    assert home.wide_day.get_visible() == (not narrow)
    assert home.day_controls.get_visible()
    menu = window.menu_model()
    actions = [menu.get_item_attribute_value(i, "action", None).get_string()
               for i in range(menu.get_n_items())]
    assert "app.show-workouts" not in actions and "app.show-summary" not in actions
    # Summary and Workouts are filled when first shown.
    assert not home.summary.groups and not home.workouts.groups
    home.show("workouts")
    iterate()
    assert home.workouts.groups and not home.day_controls.get_visible()
    assert home.get_title() == "Workouts"
    # A workout is pushed over the view; back returns to it.
    latest = window.source.store.workouts(limit=1)[0]
    window.show_workout(latest.id)
    iterate()
    window.nav.pop()
    iterate()
    assert visible(window) is home.workouts
    app.activate_action("show-summary")
    iterate()
    assert visible(window) is home.summary and home.summary.groups
    # The banner's button shows its day on Today, from any view.
    window.today.newest.last = window.source.store.last_sample()
    window.today.show_newest()
    iterate()
    assert visible(window) is window.today and home.day_controls.get_visible()
    window.destroy()


@pytest.mark.parametrize("width, columns, text", [(360, 1, 1), (600, 1, 1), (720, 2, 1),
                                                  (1000, 2, 1), (1000, 1, 1.5), (1100, 2, 1.5)])
def test_today_cards_fit_their_text_at_every_width(app, demo_db, tmp_path, request, width,
                                                   columns, text):
    """One column on a phone, two from a phone in landscape on, and no card
    taller than its content (#58: at 600–850 px a card kept the height of
    its text wrapped at its natural width). With large text the breakpoint
    moves with it (sp) and the columns stay equal although the cards'
    minimum widths differ."""
    from pulsus.window import Window
    db = tmp_path / "amazfish.kexi"
    shutil.copy(demo_db, db)
    gtk_settings = Gtk.Settings.get_default()
    dpi = gtk_settings.get_property("gtk-xft-dpi")
    request.addfinalizer(lambda: gtk_settings.set_property("gtk-xft-dpi", dpi))
    gtk_settings.set_property("gtk-xft-dpi", int(96 * 1024 * text))
    window = Window(app, source.Source(db, watch=False), settings.Store())
    window.set_default_size(width, 700)
    window.present()
    iterate()
    today = visible(window)
    rows = {}
    for child in _children(today.cards):
        if child.get_visible():
            top = child.compute_bounds(today.cards)[1].get_y()
            rows.setdefault(round(top), []).append(child)
    assert max(len(row) for row in rows.values()) == columns
    for row in rows.values():
        widths = {child.get_width() for child in row}
        assert max(widths) - min(widths) <= 1
        content = max(child.measure(Gtk.Orientation.VERTICAL, child.get_width())[1]
                      for child in row)
        assert row[0].get_height() == content, [c.get_child().title for c in row]
    window.destroy()


def _children(widget):
    child = widget.get_first_child()
    while child is not None:
        yield child
        child = child.get_next_sibling()


def test_workout_with_a_track_shows_route_zones_and_kilometres(app, tmp_path):
    from pulsus import demo
    from pulsus.preferences import PreferencesDialog
    from pulsus.workout.page import WorkoutPage
    window = new_window(app, demo.create(tmp_path / "amazfish.kexi", days=10))
    latest = window.source.store.workouts(limit=1)[0]
    window.show_workout(latest.id)
    iterate()
    page = visible(window)
    assert isinstance(page, WorkoutPage)
    assert page.route is not None and "Route of about" in page.route.summary
    assert page.splits is not None
    highest = window.source.store.highest_heart_rate()
    assert page.zones.get_description() == (
        f"Time in each zone, as a share of your maximum heart rate: {highest} bpm, "
        "estimated from your highest reading. You can set your own in Preferences.")
    window.nav.pop()

    # An own maximum heart rate replaces the estimate and is kept.
    dialog = PreferencesDialog(window)
    assert dialog.estimate_row.get_active() and not dialog.max_row.get_sensitive()
    dialog.estimate_row.set_active(False)
    dialog.max_row.set_value(190)
    iterate()
    assert settings.Store().load().max_heart_rate == 190
    window.show_workout(latest.id)
    iterate()
    assert visible(window).zones.get_description().endswith(
        "maximum heart rate: 190 bpm, set in Preferences.")
    dialog.estimate_row.set_active(True)
    iterate()
    assert settings.Store().load().max_heart_rate == 0
    window.destroy()


def test_a_ride_shows_its_speed_in_km_h(app, tmp_path):
    """Numbers and the last part of a kilometre of a ride (#46)."""
    from pulsus import demo
    from pulsus.kinds import CYCLING
    window = new_window(app, demo.create(tmp_path / "amazfish.kexi", days=45))
    ride = next(w for w in window.source.store.workouts() if w.kind in CYCLING)
    assert ride.number("paceAvg")          # Amazfish stores a pace for rides too
    window.show_workout(ride.id)
    iterate()
    rows = {}
    widget = visible(window)
    stack = [widget]
    while stack:
        widget = stack.pop()
        if isinstance(widget, Adw.ActionRow):
            rows[widget.get_title()] = widget.get_subtitle()
        child = widget.get_first_child()
        while child is not None:
            stack.append(child)
            child = child.get_next_sibling()
    assert "Average speed" in rows and "Average pace" not in rows
    last = [t for t in rows if t.startswith("Last ")]
    assert last and all(rows[t] == "" or rows[t].endswith(" km/h") for t in last)
    window.destroy()


def test_new_snapshot_refreshes_the_pages(app, tmp_path):
    from pulsus import demo
    db = demo.create(tmp_path / "amazfish.kexi", days=20)
    window = new_window(app, db)
    window.show_metric("steps")
    iterate()
    old = window.source.store
    con = __import__("sqlite3").connect(db)
    con.execute("UPDATE mi_band_activity SET steps = steps + 1")
    con.commit()
    con.close()
    window.source.refresh()
    iterate()
    assert window.source.store is not old
    window.destroy()


def test_a_failed_snapshot_shows_a_banner_with_try_again(app, tmp_path, monkeypatch):
    """After a good snapshot, a failing one keeps the old data but says
    so instead of sending the user to Amazfish (#33)."""
    import errno
    import sqlite3
    import time
    from pathlib import Path
    from pulsus import demo
    from pulsus.data import location
    db = demo.create(tmp_path / "amazfish.kexi", days=20)
    window = new_window(app, db)
    old = window.source.store
    con = sqlite3.connect(db)   # Amazfish syncs
    con.execute("INSERT INTO mi_band_activity (timestamp, steps, heartrate, raw_kind) "
                "VALUES (?, 5, 70, 1)", (int(time.time()) + 600,))
    con.commit()
    con.close()
    cache = settings.cache_dir()

    def storage_full(_source, target):   # permissions would not stop root
        Path(target).write_bytes(b"half")
        raise OSError(errno.ENOSPC, "No space left on device")

    with monkeypatch.context() as full:
        full.setattr(location.shutil, "copyfile", storage_full)
        window.source.refresh()
        iterate()
        banner = window.today.banner
        assert window.source.store is old
        assert banner.get_revealed()
        assert banner.get_title().startswith(
            "Watch Health can't read Amazfish's newest data: ")
        assert "Open Amazfish" not in banner.get_title()
        assert banner.get_button_label() == "Try Again"
        assert "could read" in window.today.status.get_label()
        assert not list(cache.glob("*.tmp"))
        banner.emit("button-clicked")   # still failing
        iterate()
        assert banner.get_revealed()
    banner.emit("button-clicked")
    iterate()
    assert window.source.error is None
    assert window.source.store is not old
    assert not banner.get_revealed()
    assert not banner.get_button_label()
    assert "could read" not in window.today.status.get_label()
    window.destroy()


def _sync_now(window, db, at=None):
    """Amazfish stores a minute (from now, or `at`) and Watch Health takes
    a snapshot."""
    import sqlite3
    import time
    con = sqlite3.connect(db)
    con.execute("INSERT INTO mi_band_activity (timestamp, steps, heartrate, raw_kind) "
                "VALUES (?, 5, 70, 1)", (int(at.timestamp() if at else time.time()),))
    con.commit()
    con.close()
    window.source.refresh()
    iterate()


def test_old_data_banner_shows_the_newest_day_and_a_sync_moves_on(app, tmp_path, monkeypatch):
    """#26: data three days old. The banner names the newest day and
    shows it; a sync says so and moves Today back to today."""
    from datetime import date, datetime, timedelta
    from pulsus import demo, text
    db = demo.create(tmp_path / "amazfish.kexi", now=datetime.now() - timedelta(days=3),
                     days=20)
    window = new_window(app, db)
    toasts = []
    monkeypatch.setattr(window, "toast", toasts.append)
    today, banner = window.today, window.today.banner
    newest = window.source.store.last_sample().date()
    assert newest == date.today() - timedelta(days=3)
    assert banner.get_revealed()
    assert banner.get_title() == (f"Newest data from Amazfish: {text.day(newest)}. "
                                  "Open Amazfish to sync the watch.")
    assert banner.get_button_label() == f"Show {text.short_day(newest)}"
    banner.emit("button-clicked")
    iterate()
    assert today.day == newest
    assert today.metric_cards["steps"].value.get_label() != "–"
    assert banner.get_revealed()            # still old data
    assert not banner.get_button_label()    # already on that day
    window._on_changed()                    # a snapshot without new data
    assert today.day == newest and not toasts
    _sync_now(window, db)
    assert toasts == ["New data from Amazfish"]
    assert today.day == date.today()
    assert today.title.get_title() == "Today"
    assert not banner.get_revealed()
    _sync_now(window, db)                   # fresh data: no toast
    assert toasts == ["New data from Amazfish"]
    window.destroy()


def test_a_sync_keeps_a_day_picked_after_the_banner(app, tmp_path, monkeypatch):
    from datetime import datetime, timedelta
    from pulsus import demo
    db = demo.create(tmp_path / "amazfish.kexi", now=datetime.now() - timedelta(days=3),
                     days=20)
    window = new_window(app, db)
    toasts = []
    monkeypatch.setattr(window, "toast", toasts.append)
    window.today.banner.emit("button-clicked")
    window.today.previous.emit("clicked")
    picked = window.today.day
    assert window.today.banner.get_button_label()   # back to the newest day
    _sync_now(window, db)
    assert toasts == ["New data from Amazfish"]
    assert window.today.day == picked
    window.destroy()


def test_a_sync_in_parts_makes_one_toast(app, tmp_path, monkeypatch):
    """Amazfish writes a long sync in parts, each a snapshot: the first
    part (still old) and the rest make one toast, and Today follows."""
    from datetime import date, datetime, timedelta
    from pulsus import demo
    db = demo.create(tmp_path / "amazfish.kexi", now=datetime.now() - timedelta(days=3),
                     days=20)
    window = new_window(app, db)
    shown = []
    monkeypatch.setattr(window.toasts, "add_toast", shown.append)
    window.today.banner.emit("button-clicked")
    _sync_now(window, db, at=datetime.now() - timedelta(days=2))
    assert window.today.day == date.today() - timedelta(days=2)
    _sync_now(window, db)
    assert [toast.get_title() for toast in shown] == ["New data from Amazfish"]
    assert window.today.day == date.today()
    window.destroy()


def test_no_data_at_all_has_a_banner_without_a_button(app, tmp_path, monkeypatch):
    import sqlite3
    from pulsus import demo
    db = demo.create(tmp_path / "amazfish.kexi", days=20)
    con = sqlite3.connect(db)
    con.execute("DELETE FROM mi_band_activity")
    con.commit()
    con.close()
    window = new_window(app, db)
    toasts = []
    monkeypatch.setattr(window, "toast", toasts.append)
    banner = window.today.banner
    assert banner.get_revealed()
    assert banner.get_title().startswith("Amazfish has no data from the watch yet.")
    assert not banner.get_button_label()
    _sync_now(window, db)
    assert toasts == ["New data from Amazfish"]
    assert not banner.get_revealed()
    window.destroy()


def test_try_again_while_amazfish_writes(app, tmp_path, monkeypatch):
    """Try Again during one of Amazfish's commits waits for it instead of
    saying it failed; a copy that never gets a quiet moment shows the
    banner instead of staying silent (#33)."""
    import sqlite3
    from pulsus import demo
    from pulsus.data.source import TRIES
    db = demo.create(tmp_path / "amazfish.kexi", days=3)
    window = new_window(app, db)
    old = window.source.store
    toasts = []
    monkeypatch.setattr(window, "toast", toasts.append)
    writer = sqlite3.connect(db)
    writer.execute("BEGIN")
    writer.execute("INSERT INTO mi_band_activity (timestamp, steps) VALUES (1, 5)")
    window.try_again()
    assert toasts == ["Amazfish is saving data. Watch Health tries again in a moment."]
    for _ in range(TRIES - 1):
        GLib.source_remove(window.source._timeout)
        window.source._on_settled()
    iterate()
    assert not window.source.waiting
    assert window.source.store is old
    banner = window.today.banner
    assert banner.get_revealed()
    assert banner.get_title().endswith("Amazfish was saving data during every try")
    writer.commit()
    writer.close()
    window.try_again()
    iterate()
    assert len(toasts) == 1
    assert window.source.store is not old
    assert not banner.get_revealed()
    window.destroy()


def _pass_midnight(monkeypatch):
    """Moves date.today() one day on in every module that asks it."""
    import sys
    from datetime import date, timedelta
    real = date.today()

    class Tomorrow(date):
        @classmethod
        def today(cls):
            return real + timedelta(days=1)

    for name, module in list(sys.modules.items()):
        if name.startswith("pulsus") and getattr(module, "date", None) is date:
            monkeypatch.setattr(module, "date", Tomorrow)
    return real


def test_today_moves_on_after_midnight(app, tmp_path, monkeypatch):
    """#32: a page showing today follows the clock, on a new snapshot and
    when the window comes back to the front; a picked day stays."""
    from datetime import timedelta
    from pulsus import demo
    window = new_window(app, demo.create(tmp_path / "amazfish.kexi", days=20))
    assert window.today.title.get_title() == "Today"
    real = _pass_midnight(monkeypatch)
    store = window.source.store
    monkeypatch.setattr(window, "is_active", lambda: True)
    window._on_active()
    iterate()
    assert window.source.store is store  # no new snapshot needed
    assert window.today.day == real + timedelta(days=1)
    assert window.today.title.get_title() == "Today"
    window._on_changed()
    assert window.today.title.get_title() == "Today"
    window.show_metric("steps")
    iterate()
    assert visible(window).day == real + timedelta(days=1)
    window.destroy()


def test_today_moves_on_while_the_window_stays_in_front(app, tmp_path, monkeypatch):
    """#32: no sync and no focus change; the minute clock moves Today on."""
    from datetime import timedelta
    from pulsus import demo
    window = new_window(app, demo.create(tmp_path / "amazfish.kexi", days=20))
    real = _pass_midnight(monkeypatch)
    window._on_clock()
    assert window.today.day == real + timedelta(days=1)
    assert window.today.title.get_title() == "Today"
    window.destroy()


def test_a_picked_day_stays_after_midnight(app, tmp_path, monkeypatch):
    from datetime import date, timedelta
    from pulsus import demo
    window = new_window(app, demo.create(tmp_path / "amazfish.kexi", days=20))
    picked = date.today() - timedelta(days=2)
    window.today.show_day(picked)
    _pass_midnight(monkeypatch)
    window._on_changed()
    assert window.today.day == picked
    window.today.next.emit("clicked")
    window.today.next.emit("clicked")
    window.today.next.emit("clicked")
    assert window.today.title.get_title() == "Today"
    window._on_changed()
    assert window.today.title.get_title() == "Today"
    window.destroy()


def test_the_newest_week_stays_newest_after_midnight(app, tmp_path, monkeypatch):
    """A Week opened on yesterday is the newest week (span.anchor); after
    midnight it moves on with the clock instead of becoming an earlier
    week (#22, #32)."""
    import sys
    from datetime import date, datetime, timedelta
    from pulsus import demo
    window = new_window(app, demo.create(tmp_path / "amazfish.kexi", days=40))
    yesterday = date.today() - timedelta(days=1)
    window.show_metric("steps", yesterday, "week")
    iterate()
    page = visible(window)
    assert not page.follow and not page.next.get_sensitive()
    label = page.period.get_label()
    real = _pass_midnight(monkeypatch)
    later = datetime.now() + timedelta(days=1)

    class Later(datetime):
        @classmethod
        def now(cls, tz=None):
            return later

    for name, module in list(sys.modules.items()):
        if name.startswith("pulsus") and getattr(module, "datetime", None) is datetime:
            monkeypatch.setattr(module, "datetime", Later)
    window._on_clock()
    assert page.day == real + timedelta(days=1)
    assert not page.next.get_sensitive() and page.period.get_label() != label
    window.destroy()


def test_metric_pages_step_through_earlier_periods(app, tmp_path):
    """‹ and › at the bottom of a metric page, the date label back to the
    newest period, the range each page opens with, and Today's "Go to
    Today" bar (#22)."""
    from datetime import date, timedelta
    from pulsus import demo, text
    from pulsus.metric import span
    window = new_window(app, demo.create(tmp_path / "amazfish.kexi", days=40))
    today = window.today
    assert not today.to_today_bar.get_revealed()
    assert today.previous.get_parent().has_css_class("linked")
    today.previous.emit("clicked")
    today.previous.emit("clicked")
    assert today.to_today_bar.get_revealed()
    assert today.title.get_title() == text.short_day(today.day)
    assert today.title.get_subtitle() == f"{today.day:%A}"
    # Only on the Today view.
    window.home.show("summary")
    assert not today.to_today_bar.get_visible()
    window.home.show("today")
    assert today.to_today_bar.get_visible()
    today.to_today.emit("clicked")
    assert today.title.get_title() == "Today" and not today.to_today_bar.get_revealed()

    # Sleep opens on the night Today shows.
    today.metric_cards["sleep"].emit("clicked")
    iterate()
    page = visible(window)
    assert page.range_id == "day" and page.day == date.today()
    assert page.period.get_label() == "Today"
    assert not page.next.get_sensitive() and not page.newest.get_can_target()
    page.previous.emit("clicked")
    assert page.day == date.today() - timedelta(days=1)
    assert page.period.get_label() == "Yesterday" and page.next.get_sensitive()
    # Week from yesterday's night: before noon it holds the newest nights,
    # so there is no › to the same nights (tests/test_span.py).
    page.range_buttons["week"].set_active(True)
    iterate()
    newest = span.anchor(page.day, 7, ends=page.metric.ends) == date.today()
    assert page.next.get_sensitive() != newest
    assert page.newest.get_can_target() != newest
    page.range_buttons["day"].set_active(True)
    iterate()
    assert page.period.get_label() == "Yesterday"
    page.newest.emit("clicked")
    assert page.day == date.today()

    # A week back and forth; the label names the days the numbers use.
    page.range_buttons["week"].set_active(True)
    iterate()
    label = page.period.get_label()
    page.previous.emit("clicked")
    iterate()
    assert page.period.get_label() != label
    assert page.period.get_label() in page.caption.get_label()
    assert page.newest.get_can_target() and page.next.get_sensitive()
    page.next.emit("clicked")
    iterate()
    assert page.day == date.today() and page.period.get_label() == label
    # The way back ends at the first day with data (emit() also runs an
    # insensitive button, so the loop stops itself).
    steps = 0
    while page.previous.get_sensitive() and steps < 10:
        page.previous.emit("clicked")
        steps += 1
    first = window.source.store.first_day()
    assert 3 <= steps < 10 and page.day >= first
    assert span.step(page.day, 7, False) < first
    window.nav.pop()
    iterate()

    # The range is remembered per metric.
    assert settings.Store().load().ranges == {"sleep": "week"}
    window.show_metric("sleep")
    iterate()
    assert visible(window).range_id == "week"
    window.show_metric("stress")
    iterate()
    assert visible(window).range_id == "week"
    window.show_metric("steps")
    iterate()
    assert visible(window).range_id == "day"
    window.destroy()


def test_today_without_sleep_has_no_resting_heart_rate(app, tmp_path):
    """Worn only while awake: "–", not the lowest awake pulse (#31). The
    card stays, with the latest reading, also when no day of the last
    weeks has a resting value (a watch never worn at night)."""
    import sqlite3
    from pulsus import demo
    from pulsus.data.values import KIND_SLEEP
    db = demo.create(tmp_path / "amazfish.kexi", days=3)
    con = sqlite3.connect(db)
    con.execute("UPDATE mi_band_activity SET raw_kind = 80 WHERE raw_kind = ?",
                (KIND_SLEEP,))
    con.commit()
    con.close()
    window = new_window(app, db)
    card = visible(window).metric_cards["heart-rate"]
    assert card.get_parent().get_visible()
    assert card.value.get_label() == "–"
    assert card.context.get_label().startswith("Latest ")
    assert "Too few readings while asleep" in card.context.get_label()
    window.destroy()


def test_first_snapshot_waits_while_amazfish_writes(app, tmp_path):
    """Started during one of Amazfish's commits: no copy of the half
    written file; the retry shows Today (#29)."""
    import sqlite3
    from pulsus import demo
    db = demo.create(tmp_path / "amazfish.kexi", days=3)
    writer = sqlite3.connect(db)
    writer.execute("BEGIN")
    writer.execute("INSERT INTO mi_band_activity (timestamp, steps) VALUES (1, 5)")
    window = new_window(app, db)
    assert visible(window).get_tag() == "missing"
    assert "Amazfish is saving data" in window.source.error
    assert window.source._timeout
    writer.commit()
    writer.close()
    GLib.source_remove(window.source._timeout)
    window.source._on_settled()
    iterate()
    assert visible(window) is window.today
    window.destroy()


def test_missing_page_follows_the_retries(app, tmp_path):
    """#43: the page shown while the first snapshot waits stops promising
    a retry once the tries are used up."""
    import sqlite3
    from pulsus import demo
    from pulsus.data.source import TRIES
    db = demo.create(tmp_path / "amazfish.kexi", days=3)
    writer = sqlite3.connect(db)
    writer.execute("BEGIN")
    writer.execute("INSERT INTO mi_band_activity (timestamp, steps) VALUES (1, 5)")
    window = new_window(app, db)
    assert "tries again in a moment" in window._status.get_description()
    for _ in range(TRIES - 1):
        GLib.source_remove(window.source._timeout)
        window.source._on_settled()
    iterate()
    assert not window.source.waiting
    text = window._status.get_description()
    assert "tries again" not in text
    assert "Amazfish was saving data during every try" in text
    writer.rollback()
    writer.close()
    window.destroy()


def test_look_again_stops_the_old_source(app, tmp_path, monkeypatch):
    """#43: Look Again replaces the Source; the old one keeps no monitor,
    no retry and no handler on the window."""
    import sqlite3
    from pulsus import demo
    db = demo.create(tmp_path / "amazfish.kexi", days=3)
    writer = sqlite3.connect(db)
    writer.execute("BEGIN")
    writer.execute("INSERT INTO mi_band_activity (timestamp, steps) VALUES (1, 5)")
    from pulsus.window import Window
    old = source.Source(db)
    assert old._monitors and old._timeout
    window = Window(app, old, settings.Store())
    window.present()
    iterate()
    monkeypatch.setattr(app, "source", old)
    monkeypatch.setattr(data, "find_database", lambda: db)
    window._on_look_again()
    iterate()
    assert window.source is not old and app.source is window.source
    assert not old._monitors and not old._timeout
    shown = []
    monkeypatch.setattr(window, "_show_root", lambda: shown.append(True))
    old.emit("changed")
    old.error = "gone"
    assert not shown and "gone" not in window._status.get_description()
    writer.rollback()
    writer.close()
    window.source.stop()
    window.destroy()


def test_no_workouts_says_how_amazfish_downloads_them(app, tmp_path):
    from pulsus import demo, workouts
    db = demo.create(tmp_path / "amazfish.kexi", days=3)
    con = __import__("sqlite3").connect(db)
    con.execute("DELETE FROM sports_data")
    con.commit()
    con.close()
    window = new_window(app, db)
    assert not visible(window).workout_card.get_parent().get_visible()
    window.show_workouts()
    iterate()
    page = visible(window)
    assert isinstance(page, workouts.WorkoutsView)
    status = page.groups[0].get_first_child()
    found = []

    def walk(widget):
        if isinstance(widget, Adw.StatusPage):
            found.append(widget)
        child = widget.get_first_child()
        while child is not None:
            walk(child)
            child = child.get_next_sibling()
    walk(status)
    assert found and "Download Next Activity" in found[0].get_description()
    window.destroy()


def test_without_a_database(app, monkeypatch, tmp_path):
    monkeypatch.setattr(location.Path, "home", lambda: tmp_path)
    from pulsus.window import Window
    window = Window(app, source.Source(None, watch=False), settings.Store())
    window.present()
    iterate()
    assert visible(window).get_tag() == "missing"
    # Amazfish synced meanwhile: Look Again finds it.
    from pulsus import demo
    demo.create(tmp_path / data.LOCATIONS[0], days=3)
    window._on_look_again()
    iterate()
    assert visible(window) is window.today
    window.destroy()


def test_report_a_problem_is_in_the_menu_and_about_has_the_filled_form(
        app, demo_db):
    from phosh_toolkit import feedback
    from pulsus import REPO, VERSION, VERSION_LABEL
    assert app.lookup_action("report-problem") is not None
    window = new_window(app, demo_db)
    menu = window.menu_model()
    entries = [(menu.get_item_attribute_value(i, "label", None).get_string(),
                menu.get_item_attribute_value(i, "action", None).get_string())
               for i in range(menu.get_n_items())]
    labels = [label for label, _ in entries]
    assert ("Report a Problem…", "app.report-problem") in entries
    assert labels.index("Report a Problem…") + 1 == len(labels) - 1  # before About
    app.activate_action("about", None)
    iterate()
    expected = feedback.issue_url(REPO, VERSION_LABEL)
    assert app.about.get_issue_url() == expected
    assert expected.startswith("https://github.com/nexumia-de/pulsus/issues/new")
    assert "template=bug.yml" in expected and f"version={VERSION}" in expected
    app.about.force_close()
    window.destroy()
