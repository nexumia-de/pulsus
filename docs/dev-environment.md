---
type: Playbook
title: Development environment
description: Hosts, host packages, and how to run, test, screenshot and build Pulsus, including the Flatpak against a read-only Amazfish folder.
tags: [development, environment, testing, flatpak]
generated: { by: claude-code/2.1.357, at: 2026-12-23T19:00:00Z }
---

# Hosts

Reached from the cloud environment on 2026-11-04: `github.com`
(Amazfish, the Flathub manifest), `codeberg.org` (Gadgetbridge),
`dl.flathub.org` and `flathub.org`. `pkgs.alpinelinux.org` answered
with a proxy `403` (it was only used to look for an Alpine Amazfish
package; not needed for development).

# Host packages (Ubuntu 24.04)

`scripts/check.sh` installs what the tests need; `bash
../phosh-toolkit/setup.sh` adds the screenshot and build tools.
`gir1.2-soup-3.0 gir1.2-secret-1 glib-networking` are for the toolkit's
feedback module (`glib-networking` gives libsoup HTTPS). The
cloud image's default `python3` has no `gi`; use `/usr/bin/python3.12`.
Pycairo is not installed and not needed (charts use `Gsk`).

# Check

```sh
scripts/check.sh
```

The test job's command, to run before every push: installs missing
packages, fetches phosh-toolkit at the commit the manifest pins into
`.phosh-toolkit/`, validates the metadata and runs the tests. Arguments
go to pytest (`scripts/check.sh tests/test_ui.py`). Shared description:
[check command](../../phosh-toolkit/docs/check-command.md).

The tests run through the pinned toolkit's `scripts/test-session.sh`: a
session bus, a virtual display and an empty `XDG_RUNTIME_DIR` of their
own. Do not call `dbus-run-session` alone inside a desktop or Phosh
session: a document portal started by the tests then works on the user's
own mount, and Flatpak apps can stop starting
([why](../../phosh-toolkit/docs/check-command.md#the-session-of-the-tests)).

Runs started together prepare `.phosh-toolkit/` one after the other;
once the packages are installed, they no longer use apt.

# Tests with the runtime's PyGObject

CI and the cloud image have Ubuntu's PyGObject 3.48; the GNOME 51 runtime
has 3.58.1. Since 3.56 a widget's Python object can go while the widget is
still shown, so a tap that is lost for this reason
([#80](https://github.com/nexumia-de/pulsus/issues/80)) passes CI. After a
new toolkit pin, or a change to how a widget connects its own handlers, run
the tests with the newer version too, after `scripts/check.sh` has fetched
the toolkit:

```sh
sudo apt-get install gcc pkg-config python3-dev python3-venv libgirepository-2.0-dev libcairo2-dev
/usr/bin/python3.12 -m venv /tmp/pygobject
/tmp/pygobject/bin/pip install PyGObject==3.58.1 pytest
PYTHONPATH=$PWD/.phosh-toolkit/lib PHOSH_TOOLKIT_TEST_KEYRING=memory .phosh-toolkit/scripts/test-session.sh /tmp/pygobject/bin/python -m pytest
```

`pip` needs `pypi.org` and `files.pythonhosted.org`. GTK and libadwaita
stay Ubuntu's (4.14 and 1.5), so this does not replace the Flatpak.

# Run, test, screenshot

```sh
export PYTHONPATH=$PWD/../phosh-toolkit/lib                    # shared package
export PHOSH_TOOLKIT_TEST_KEYRING=memory                       # tests, screenshots: never the real keyring
PULSUS_DEMO=1 /usr/bin/python3.12 -m pulsus                      # demo person
PULSUS_DATABASE=/path/to/amazfish.kexi /usr/bin/python3.12 -m pulsus
../phosh-toolkit/scripts/screenshot.sh -i de.nexumia.Pulsus -d 6 -e PULSUS_DEMO=1 -e PHOSH_TOOLKIT_TEST_KEYRING=memory -e PYTHONPATH=$PYTHONPATH -o shot.png -- /usr/bin/python3.12 -m pulsus
```

Other states: `-a "app.show-metric('sleep:day')"`,
`-a "app.show-metric('heart-rate:month')"`, `-a app.show-workouts`,
`-a app.show-latest-workout`, `-a app.show-summary`. `PULSUS_DEBUG=1` logs snapshots.

# Flatpak

```sh
flatpak-builder --user --install --force-clean --disable-rofiles-fuse build-dir de.nexumia.Pulsus.yml
```

`flatpak run` in the cloud container needs a system bus
(`mkdir -p /run/dbus && dbus-daemon --system --fork`), an
`XDG_RUNTIME_DIR` (`/run/user/0`) and `dbus-run-session`. Checked on
2026-11-04 with a demo database in each of Amazfish's two folders: the
sandbox sees the file, `touch` there fails with "Read-only file
system", and Pulsus shows the data.
