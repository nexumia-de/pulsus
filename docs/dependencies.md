---
type: Reference
title: Bundled dependencies
description: Pulsus bundles only phosh-toolkit's shared package; everything else comes from the GNOME runtime.
tags: [dependencies, licensing, flatpak]
generated: { by: claude-code/2.1.358, at: 2027-01-01T16:40:00Z }
---

# Rules

The shared rules are in
[../../phosh-toolkit/docs/licensing.md](../../phosh-toolkit/docs/licensing.md).
CI fails if a module of `de.nexumia.Pulsus.yml` is missing here or
installs no licence files.

# Modules

| Module | Version | Licence | Licence files |
|---|---|---|---|
| `phosh-toolkit` | tag `v0.33.0` (commit `6d8db82`) | GPL-3.0-or-later (own code, same author) | `LICENSE` → `/app/share/licenses/<app id>/phosh-toolkit/` |

Only `lib/phosh_toolkit/` is installed, by the toolkit's own
`scripts/install-lib.sh`, which knows the files of the package
([toolkit usage](../../phosh-toolkit/docs/toolkit-usage.md#3c-shared-python-package));
it exists from `v0.29.0` on, so never pin an older tag. Pulsus uses
`settings` (`JsonStore`, `app_dir`, with its `state_file`), `style`
(light/dark)
([shared code](../../phosh-toolkit/docs/shared-connection.md#used-by))
and, since `v0.8.1`, `feedback` (Report a Problem…, with its `http`,
`http_headers`, `redirects`, `keyring`, `tasks`, `collector`,
`feedback_dialog`, `feedback_report` and `feedback_github` modules;
[feedback](../../phosh-toolkit/docs/feedback.md)) and, since `v0.21.0`,
`whats_new` with `whats_new_dialog` and `release_notes`
([release notes in the app](release-channels.md#release-notes-in-the-app))
and, since `v0.22.0`, `closing` (closed pages and dialogs are freed,
[closed pages](../../phosh-toolkit/docs/closed-pages.md)) with `weakly`
from `widgets`: a widget that connects a child or a gesture of its own to
its own method does it through `weakly()`, or it is never freed.
Never pin `v0.22.0`: with the PyGObject of the GNOME 51 runtime (3.58.1) its
`weakly()` drops the tap on a chart and on Report a Problem's rows and buttons
([#80](https://github.com/nexumia-de/pulsus/issues/80)).
GPL-3.0-or-later code may be combined with Pulsus's AGPL-3.0-or-later
(section 13 of both licences).

# From the runtime (not bundled)

`org.gnome.Platform//51` provides Python 3 with `sqlite3`, PyGObject,
GTK 4 (its `Gsk` paths draw the charts, so no plotting library),
libadwaita, and for the feedback module libsoup 3 (`Soup`) and libsecret
(`Secret`).

# Not used

No code or assets from Amazfish (GPL-3.0) or Gadgetbridge (AGPL-3.0).

# Permissions

The Flatpak's `finish-args` are, besides display, GPU and the two
read-only Amazfish folders ([Amazfish's data](amazfish-data.md#flatpak)):

| Permission | Why |
|---|---|
| `--share=network` | **Report a Problem…** creates a GitHub issue through the REST API with the user's own token (libsoup); its save icon asks GitHub whose the typed token is (`GET /user`) before it keeps it. Nothing else uses it; no health data is ever sent. |

The token is kept by libsecret through the Secret portal, which needs no
D-Bus grant. There is deliberately no `--talk-name=org.freedesktop.secrets`:
it would let the app read every secret in the user's keyring (Ephyra and
Nauta keep theirs without it too). Where the portal is missing, the
toolkit keeps the token in memory until the app quits.

Without a token the dialog opens GitHub's issue form in the browser
instead, which needs no network permission. What is sent: the title and
text the user typed, the app version and the kind of device
([feedback](../../phosh-toolkit/docs/feedback.md#what-is-sent)). Tests
and screenshots set `PHOSH_TOOLKIT_TEST_KEYRING=memory`.

Today's old-data banner has no button that opens Amazfish (#26): its
desktop file (`ui/harbour-amazfish-ui.desktop` at `730b542`) declares no
URI scheme or MIME type, so the OpenURI portal cannot start it, and a
sandboxed app sees neither the host's applications nor their programs,
so `Gio.AppInfo` cannot either. Starting it would need
`--talk-name=org.freedesktop.Flatpak` (`flatpak-spawn --host`), which
lets the app run any command outside the sandbox; display only does not
need that.
