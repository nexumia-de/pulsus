---
type: Playbook
title: Release channels
description: Pulsus (stable, from tags v<version>) and Pulsus (Nightly) (de.nexumia.Pulsus.Devel, from every push to main), changelog fragments, and store screenshots from the demo person.
tags: [release, nightly, flatpak, ci, changelog, screenshots]
generated: { by: claude-code/2.1.357, at: 2026-12-23T10:15:00Z }
---

# Channels

| Channel | App | App id | Fed by |
|---|---|---|---|
| Stable | Pulsus | `de.nexumia.Pulsus` | tags `v0.1.0`, … |
| Nightly | Pulsus (Nightly) | `de.nexumia.Pulsus.Devel` | every push to `main` |

Both come from `https://flatpak.nexumia.de/`: on 2026-11-22 its page
listed `de.nexumia.Pulsus` and `de.nexumia.Pulsus.Devel` for aarch64
and x86_64, so the tag `v0.1.0`, the secret `PUBLISH_TOKEN` and the
entry in phosh-apps' `apps.txt` are in place (#3). Left for the owner:
[owner checks](owner-checks.md#first-release-3). Mechanics: the toolkit's
[Flatpak workflow](../../phosh-toolkit/docs/flatpak-workflow.md#release-channels)
and [releases](../../phosh-toolkit/docs/releases.md).

# Nightly variant

`-Dprofile=development` gives the app id `de.nexumia.Pulsus.Devel`
and derives desktop file and metainfo from `data/` with `sed` in
`meson.build`; `-Dbuild_label` shows the commit in the About dialog.

# Release

Every pull request users notice adds a fragment to `changelog.d/`.
The release workflow collects them into a release pull request
(`release/v<version>`); merging it and pushing the tag publishes the
stable app. 0.1.0 was tagged as `v0.1.0`.

# Release notes in the app

The app reads them from its installed metainfo (toolkit `whats_new` and
`release_notes`; from the source tree the file in `data/`), at three
places:

- **Toast** "Updated to 0.5" with the button *What's New*, once, on the
  first start after an update that brought a feature
  ([rules](../../phosh-toolkit/docs/shared-connection.md#after-an-update-whats_new)).
  The last version is kept in `whats-new.json` in the app's data
  directory. The first version with this shows no toast: it knows no
  earlier version yet.
- **What's New** in the main menu (`app.whats-new`): the missed
  releases, else the last five.
- **About** dialog: the newest release.

Fragments are therefore one sentence of at most 120 characters; the
*Changelog* check fails longer ones. With `PULSUS_DEMO=1` the app's data
directory is a new temporary one, so screenshots never show the toast.

# Screenshots

`release.toml` lists them; CI takes each at 360×720 and 1000×700,
light and dark, from the built Flatpak with `PULSUS_DEMO=1`: the app
writes the made-up person of `pulsus/demo.py` (120 days up to now,
seeded, so always the same person) into a temporary directory and shows
it. Never real health data.

| Shot | Actions |
|---|---|
| `today` | – |
| `steps-month` | `app.show-metric('steps:month')` |
| `heart-rate` | `app.show-metric('heart-rate:week')` |
| `sleep` | `app.show-metric('sleep:day')` |
| `workout` | `app.show-latest-workout` |
| `summary` | `app.show-summary` |
