"""Shared fixtures: private XDG directories and the demo database
(pulsus.demo), made once per test session."""
import os
import sys
from pathlib import Path

import pytest

# The shared package. PYTHONPATH names the commit the Flatpak manifest pins
# (CI, scripts/check.sh) and comes first; the sibling checkout is only
# the fallback.
sys.path.append(str(Path(__file__).resolve().parents[2] / "phosh-toolkit" / "lib"))
# "Report a Problem…" must never reach the real keyring: set for the whole
# session, also for the session-scoped Application that outlives a test.
os.environ["PHOSH_TOOLKIT_TEST_KEYRING"] = "memory"

from pulsus import demo  # noqa: E402


@pytest.fixture(autouse=True)
def xdg(tmp_path, monkeypatch):
    for name in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME"):
        monkeypatch.setenv(name, str(tmp_path / name.lower()))
    monkeypatch.delenv("PULSUS_DATABASE", raising=False)
    monkeypatch.delenv("PULSUS_DEMO", raising=False)


@pytest.fixture(scope="session")
def demo_db(tmp_path_factory):
    return demo.create(tmp_path_factory.mktemp("demo") / "amazfish.kexi")


@pytest.fixture(scope="session")
def app():
    """One application for all tests: a second one with the same id can't
    register on the session bus. Needs a display."""
    from pulsus.main import Adw, Application, Gtk
    application = Application()
    application.register(None)
    Adw.init()
    # A popped page leaves the stack at once, not after its animation.
    Gtk.Settings.get_default().set_property("gtk-enable-animations", False)
    return application
