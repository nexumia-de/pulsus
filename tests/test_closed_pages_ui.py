"""Closed pages and dialogs are freed (#78): each kind is opened over the
demo database, used, closed as the user does, and then nothing may hold
it. What this does not show: the memory of a phone. Needs a display."""
import gc
import os
import time
import weakref
from collections import Counter

import pytest

if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
    pytest.skip("needs a display", allow_module_level=True)

from pulsus import data, settings  # noqa: E402
from pulsus.data import location, source  # noqa: E402
from pulsus.main import GLib  # noqa: E402  (sets the versions of GTK and Adw)
from pulsus.metrics import METRICS  # noqa: E402
from phosh_toolkit import closing  # noqa: E402
from test_ui import iterate, new_window, visible  # noqa: E402

TIMES = 3


def run_until(done, seconds=5):
    end = time.monotonic() + seconds
    context = GLib.MainContext.default()
    while not done() and time.monotonic() < end:
        if not context.iteration(False):
            time.sleep(0.002)
    return done()


def wait(seconds):
    end = time.monotonic() + seconds
    run_until(lambda: time.monotonic() > end, seconds + 1)


def parts(widget):
    """Weak references to `widget` and those in it that hold Python data
    (a chart); the others have no Python object to watch."""
    found, widgets = [weakref.ref(widget)], [widget]
    for parent in widgets:      # grows
        if parent is not widget and vars(parent):
            found.append(weakref.ref(parent))
        child = parent.get_first_child()
        while child is not None:
            widgets.append(child)
            child = child.get_next_sibling()
    return found


def left(refs):
    """The types of what is still there after a while."""
    end = time.monotonic() + 3
    while any(r() for r in refs) and time.monotonic() < end:
        wait(0.05)
        gc.collect()
    return Counter(type(r()).__name__ for r in refs if r() is not None)


@pytest.fixture
def window(app, demo_db):
    win = new_window(app, demo_db)
    yield win
    win.destroy()
    iterate()


def workout(window):
    window.show_workout(window.source.store.workouts(limit=1)[0].id)


def metric(metric_id):
    def open_page(window):
        window.show_metric(metric_id)
        page = visible(window)
        for button in page.range_buttons.values():
            button.set_active(True)
        page.previous.emit("clicked")
    return open_page


@pytest.mark.parametrize(
    "open_page", [workout, *(metric(m.id) for m in METRICS)],
    ids=["workout", *(m.id for m in METRICS)])
def test_a_closed_page_is_freed(window, open_page, capfd):
    refs = []
    for _ in range(TIMES):
        open_page(window)
        iterate()
        page = visible(window)
        assert page is not window.today
        refs += parts(page)
        del page
        window.nav.pop()
        iterate()
    assert len(refs) > TIMES    # the pages and their charts
    assert not left(refs)
    # A new snapshot and new settings only reach the pages still there.
    window.source.emit("changed")
    window.save_settings()
    assert "Traceback" not in capfd.readouterr().err


def test_a_chart_still_answers_a_tap(window):
    """Its gesture holds it weakly, and the workout page keeps no
    reference to it: it must live as long as the page shows it."""
    from pulsus.charts import Chart
    workout(window)
    iterate()
    gc.collect()
    chart = next(r() for r in parts(visible(window)) if isinstance(r(), Chart))
    gesture = chart.observe_controllers().get_item(0)
    gesture.emit("pressed", 1, chart.get_width() / 2, 20)
    assert chart.selected is not None


@pytest.mark.parametrize("action", ["preferences", "whats-new", "report-problem",
                                    "about"])
def test_a_closed_dialog_is_freed(app, window, action, capfd):
    refs = []
    for _ in range(TIMES):
        app.activate_action(action, None)
        assert run_until(lambda: window.get_visible_dialog() is not None)
        dialog = window.get_visible_dialog()
        # libadwaita 1.5 forgets a close() that comes while it opens.
        wait(0.4)
        refs.append(weakref.ref(dialog))
        dialog.close()
        assert run_until(lambda: dialog.get_parent() is None)
        del dialog
    assert not left(refs)
    assert "Traceback" not in capfd.readouterr().err


def test_closing_the_preferences_changes_no_setting(app, window, capfd):
    """The rows go with the dialog; what they report then is not a choice."""
    window.settings.step_goal = settings.STEP_GOALS[2]
    window.settings.max_heart_rate = 187
    window.save_settings()
    before = vars(settings.Store().load()).copy()
    app.activate_action("preferences", None)
    wait(0.4)
    dialog = window.get_visible_dialog()
    refs = [weakref.ref(dialog)]
    dialog.close()
    run_until(lambda: closing.closed(dialog))
    assert closing.closed(dialog)
    del dialog
    assert not left(refs)
    assert vars(settings.Store().load()) == before
    assert "Traceback" not in capfd.readouterr().err


def test_the_page_without_a_database_is_freed(app, monkeypatch, tmp_path):
    """Look Again replaces it by Today, which pops nothing."""
    from pulsus import demo
    from pulsus.window import Window
    monkeypatch.setattr(location.Path, "home", lambda: tmp_path)
    window = Window(app, source.Source(None, watch=False), settings.Store())
    window.present()
    iterate()
    refs = [weakref.ref(visible(window))]
    demo.create(tmp_path / data.LOCATIONS[0], days=3)
    window._on_look_again()
    iterate()
    assert visible(window) is window.today
    assert not left(refs)
    window.destroy()
