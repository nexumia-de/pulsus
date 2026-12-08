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
    return window.nav.get_visible_page()


def new_window(app, path):
    from pulsus.window import Window
    window = Window(app, source.Source(path, watch=False), settings.Store())
    window.present()
    iterate()
    return window


def test_today_metrics_and_workouts(app, demo_db, tmp_path):
    from pulsus.metric import RANGES, MetricPage
    from pulsus.preferences import PreferencesDialog
    from pulsus.today import TodayPage
    from pulsus.workout.page import WorkoutPage
    from pulsus.workouts import WorkoutsPage

    db = tmp_path / "amazfish.kexi"
    shutil.copy(demo_db, db)
    window = new_window(app, db)
    today = visible(window)
    assert isinstance(today, TodayPage)
    for metric in METRICS:
        card = today.metric_cards[metric.id]
        assert card.get_parent().get_visible(), metric.id
        assert card.value.get_label() not in ("", "–"), metric.id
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
    assert isinstance(workouts, WorkoutsPage)
    latest = window.source.store.workouts(limit=1)[0]
    window.show_workout(latest.id)
    iterate()
    page = visible(window)
    assert isinstance(page, WorkoutPage)
    # The copied database has no track files next to it: no route, but
    # the zones from the stored minutes.
    assert page.route is None and page.splits is None
    assert page.zones is not None
    window.nav.pop_to_page(today)

    # Summary: from the card, with streak, the week and records; a
    # record opens its workout.
    from pulsus.summary import SummaryPage
    assert "streak" in today.summary_card.unit.get_label()
    today.summary_card.emit("clicked")
    iterate()
    summary = visible(window)
    assert isinstance(summary, SummaryPage)
    titles = [g.get_title() for g in summary.groups]
    assert titles == ["Last 7 Days", "Step Goal Streak", "Records"]
    window.nav.pop_to_page(today)
    app.activate_action("show-summary")
    iterate()
    assert isinstance(visible(window), SummaryPage)
    window.nav.pop_to_page(today)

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
    assert f"{highest} bpm" in page.zones.get_description()
    assert "estimate" in page.zones.get_description()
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
    assert "190 bpm (set in Preferences)" in visible(window).zones.get_description()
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


def test_a_failed_snapshot_shows_a_banner_with_try_again(app, tmp_path):
    """After a good snapshot, a failing one keeps the old data but says
    so instead of sending the user to Amazfish (#33)."""
    import sqlite3
    import time
    from pulsus import demo
    db = demo.create(tmp_path / "amazfish.kexi", days=20)
    window = new_window(app, db)
    old = window.source.store
    con = sqlite3.connect(db)   # Amazfish syncs
    con.execute("INSERT INTO mi_band_activity (timestamp, steps, heartrate, raw_kind) "
                "VALUES (?, 5, 70, 1)", (int(time.time()) + 600,))
    con.commit()
    con.close()
    cache = settings.cache_dir()
    cache.chmod(0o500)          # stands in for full storage
    try:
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
    finally:
        cache.chmod(0o700)
    banner.emit("button-clicked")
    iterate()
    assert window.source.error is None
    assert window.source.store is not old
    assert not banner.get_revealed()
    assert not banner.get_button_label()
    assert "could read" not in window.today.status.get_label()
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


def test_metric_pages_step_through_earlier_periods(app, tmp_path):
    """‹ and › at the bottom of a metric page, the date label back to the
    newest period, the range each page opens with, and Today's linked
    ‹ | Today | › group (#22)."""
    from datetime import date, timedelta
    from pulsus import demo
    from pulsus.metric import span
    window = new_window(app, demo.create(tmp_path / "amazfish.kexi", days=40))
    today = window.today
    assert not today.to_today.get_sensitive()
    today.previous.emit("clicked")
    today.previous.emit("clicked")
    assert today.to_today.get_sensitive()
    assert today.title.get_subtitle() == f"{today.day:%A}"
    today.to_today.emit("clicked")
    assert today.title.get_title() == "Today" and not today.to_today.get_sensitive()

    # Sleep opens on the night Today shows.
    today.metric_cards["sleep"].emit("clicked")
    iterate()
    page = visible(window)
    assert page.range_id == "day" and page.day == date.today()
    assert page.period.get_label() == "Today"
    assert not page.next.get_sensitive() and not page.newest.get_sensitive()
    page.previous.emit("clicked")
    assert page.day == date.today() - timedelta(days=1)
    assert page.period.get_label() == "Yesterday" and page.next.get_sensitive()
    # Week from yesterday's night: before noon it holds the newest nights,
    # so there is no › to the same nights (tests/test_span.py).
    page.range_buttons["week"].set_active(True)
    iterate()
    newest = span.anchor(page.day, 7, ends=page.metric.ends) == date.today()
    assert page.next.get_sensitive() != newest
    assert page.newest.get_sensitive() != newest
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
    assert page.newest.get_sensitive() and page.next.get_sensitive()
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
    assert visible(window).get_tag() == "today"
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
    assert isinstance(page, workouts.WorkoutsPage)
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
    assert visible(window).get_tag() == "today"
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
