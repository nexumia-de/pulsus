---
type: Playbook
title: Development environment
description: Hosts, host packages, and how to run, test, screenshot and build Pulsus, including the Flatpak against a read-only Amazfish folder.
tags: [development, environment, testing, flatpak]
generated: { by: claude-code/2.1.358, at: 2027-01-01T16:40:00Z }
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

# Tests in the shipped runtime

`scripts/check.sh` runs the tests on Ubuntu's GTK 4.14, libadwaita 1.5,
Python 3.12 and PyGObject 3.48; users get the GNOME 51 runtime with GTK
4.24, libadwaita 1.10, Python 3.14 and PyGObject 3.58. A fault can show
only there: a lost tap ([#80](https://github.com/nexumia-de/pulsus/issues/80))
passed on Ubuntu. So the Flatpak workflow also runs the tests inside the
bundle it just built, on x86_64 and aarch64 (`runtime-tests: require` in
`.github/workflows/flatpak.yml`); a failure fails *Flatpak OK*. By hand,
after [building and installing the Flatpak](#flatpak) from the same commit:

```sh
../phosh-toolkit/scripts/test-in-runtime.sh de.nexumia.Pulsus
```

Arguments after the app id go to pytest. Start it after `scripts/check.sh`,
not with it, while packages are still missing: both call apt. How it works
and what tests trip over there:
[tests in the shipped runtime](../../phosh-toolkit/docs/runtime-tests.md).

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
