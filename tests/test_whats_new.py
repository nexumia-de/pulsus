"""After an update: one toast on the first start and none on the second,
through the real application; the release notes in About; no toast for the
demo person. The toolkit tests which updates bring a toast. Needs a
display."""
import json
import os
import tempfile

import pytest

if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
    pytest.skip("needs a display", allow_module_level=True)

from phosh_toolkit import whats_new  # noqa: E402
from phosh_toolkit.settings import app_dir  # noqa: E402

from pulsus import APP_ID, VERSION, main  # noqa: E402
from pulsus.main import Gtk  # noqa: E402
from test_ui import iterate  # noqa: E402


def labels(widget):
    """The texts of the visible labels in `widget`."""
    found = []
    if isinstance(widget, Gtk.Label) and widget.get_mapped():
        found.append(widget.get_label())
    child = widget.get_first_child()
    while child is not None:
        found += labels(child)
        child = child.get_next_sibling()
    return found


@pytest.fixture
def start(app, monkeypatch):
    """Starts the app as a new process would: reads the kept version again
    and activates twice. Returns the number of toasts on screen."""
    def run():
        monkeypatch.setattr(app, "whats_new", whats_new.install(
            app, source=main.SOURCE_METAINFO))
        app.activate()
        iterate()
        app.activate()
        iterate()
        window = app.props.active_window
        toasts = [t for t in labels(window) if t.startswith("Updated to ")]
        window.destroy()
        iterate()
        return toasts
    return run


def test_one_toast_after_an_update_and_none_on_the_next_start(app, start):
    state = app_dir("data", APP_ID) / "whats-new.json"
    assert start() == []  # a fresh install
    kept = json.loads(state.read_text())
    assert kept["account"]["version"] == app.whats_new.releases[0].version
    kept["account"]["version"] = "0.0.1"
    state.write_text(json.dumps(kept))
    toasts = start()
    assert toasts == [f"Updated to {app.whats_new.releases[0].name}"]
    assert app.whats_new.shown()[-1].version == "0.1.0"  # every missed one
    assert start() == []


def test_menu_entry_works_and_about_has_the_newest_notes(app):
    assert app.lookup_action("whats-new").get_enabled()
    app.activate_action("about", None)
    iterate()
    assert app.about.get_release_notes_version() == VERSION
    assert app.about.get_release_notes()
    app.about.force_close()


def test_the_demo_person_has_app_data_of_its_own(monkeypatch, tmp_path):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    before = app_dir("data", APP_ID)
    main.demo_source()
    assert app_dir("data", APP_ID) != before
    assert not (app_dir("data", APP_ID) / "whats-new.json").exists()
