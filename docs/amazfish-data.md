---
type: Reference
title: Amazfish's data as Pulsus reads it
description: Where Amazfish keeps its SQLite database, which tables and columns Pulsus reads and what their values mean for the Amazfit Balance, how Pulsus reads without writing, and what the stored data lacks.
tags: [amazfish, database, sqlite, zepp-os, amazfit-balance, sleep, heart-rate]
resource: ../pulsus/data/
generated: { by: claude-code/2.1.318, at: 2026-11-04T19:30:00Z }
sources:
  - id: af-schema
    resource: https://github.com/piggz/harbour-amazfish/blob/730b54257d72da8b24df6aa77a99490a01cec49c/daemon/src/deviceinterface.cpp
    title: Amazfish daemon/src/deviceinterface.cpp (createTables, database file name)
  - id: af-app
    resource: https://github.com/piggz/harbour-amazfish/blob/730b54257d72da8b24df6aa77a99490a01cec49c/daemon/src/harbour-amazfish-daemon.cpp
    title: Amazfish daemon main (organisation and application name)
  - id: af-zepp
    resource: https://github.com/piggz/harbour-amazfish/blob/730b54257d72da8b24df6aa77a99490a01cec49c/daemon/src/devices/huami/zepposdevice.cpp
    title: Amazfish ZeppOSDevice::supportedDataTypes
  - id: af-fetch
    resource: https://github.com/piggz/harbour-amazfish/blob/730b54257d72da8b24df6aa77a99490a01cec49c/daemon/src/operations/huami/activityfetchoperation.cpp
    title: Amazfish ActivityFetchOperation::saveSamples (one row per minute)
  - id: kdb-sqlite
    resource: https://invent.kde.org/libraries/kdb/-/blob/fb63b2b59571497b6ca877b5ca57663ea8d8ce1a/src/drivers/sqlite/SqliteConnection.cpp
    title: KDb SqliteConnection::drv_useDatabase (sqlite3_open_v2 and PRAGMA secure_delete; no busy timeout, no journal mode)
  - id: af-ui
    resource: https://github.com/piggz/harbour-amazfish/blob/730b54257d72da8b24df6aa77a99490a01cec49c/ui/src/datasource.cpp
    title: Amazfish ui/src/datasource.cpp (heartrate < 255, its sleep calculation)
  - id: af-summary
    resource: https://github.com/piggz/harbour-amazfish/blob/730b54257d72da8b24df6aa77a99490a01cec49c/daemon/src/devices/huami/zeppos/zepposactivitysummaryparser.cpp
    title: Amazfish ZeppOsActivitySummaryParser (workout meta keys and units)
  - id: af-fetcher
    resource: https://github.com/piggz/harbour-amazfish/blob/730b54257d72da8b24df6aa77a99490a01cec49c/daemon/src/devices/huami/huamifetcher.cpp
    title: Amazfish HuamiFetcher::startFetchData (which request fetches what)
  - id: af-sync
    resource: https://github.com/piggz/harbour-amazfish/blob/730b54257d72da8b24df6aa77a99490a01cec49c/daemon/src/deviceinterface.cpp
    title: Amazfish DeviceInterface (hourly sync fetches TYPE_ACTIVITY only)
  - id: af-sports-page
    resource: https://github.com/piggz/harbour-amazfish/blob/730b54257d72da8b24df6aa77a99490a01cec49c/ui/qml/pages/SportsSummaryPage.qml
    title: Amazfish SportsSummaryPage.qml ("Download Next Activity" fetches TYPE_GPS_TRACK)
  - id: af-detail
    resource: https://github.com/piggz/harbour-amazfish/blob/730b54257d72da8b24df6aa77a99490a01cec49c/daemon/src/operations/huami/sportsdetailoperation.cpp
    title: Amazfish SportsDetailOperation (GPX and TCX files, the path stored in sports_data.gpx)
  - id: af-gpx
    resource: https://github.com/piggz/harbour-amazfish/blob/730b54257d72da8b24df6aa77a99490a01cec49c/daemon/src/devices/abstractactivitydetailparser.cpp
    title: Amazfish AbstractActivityDetailParser::toText (the GPX it writes)
  - id: af-kind
    resource: https://github.com/piggz/harbour-amazfish/blob/730b54257d72da8b24df6aa77a99490a01cec49c/lib/src/activitykind.h
    title: Amazfish lib/src/activitykind.h (workout kinds)
  - id: af-kind-zepp
    resource: https://github.com/piggz/harbour-amazfish/blob/730b54257d72da8b24df6aa77a99490a01cec49c/lib/src/activitykind.cpp
    title: Amazfish lib/src/activitykind.cpp (m_zepposTypes, toString: the kind and name of a Zepp OS workout)
  - id: gb-kind
    resource: https://codeberg.org/Freeyourgadget/Gadgetbridge/src/commit/351b0389e660b9e001da2573dcf4395fba4513d5/app/src/main/java/nodomain/freeyourgadget/gadgetbridge/devices/huami/HuamiExtendedSampleProvider.java
    title: Gadgetbridge HuamiExtendedSampleProvider (raw kinds 115, 118, 120 of Zepp OS watches)
  - id: gb-fetch
    resource: https://codeberg.org/Freeyourgadget/Gadgetbridge/src/commit/351b0389e660b9e001da2573dcf4395fba4513d5/app/src/main/java/nodomain/freeyourgadget/gadgetbridge/service/devices/huami/operations/fetch
    title: Gadgetbridge Huami fetch operations (sleep sessions, resting heart rate)
  - id: fh
    resource: https://github.com/flathub/uk.co.piggz.amazfish
    title: Amazfish on Flathub (uk.co.piggz.amazfish)
---

# Source

Read from Amazfish's source at commit `730b542` (2026-11-04) and, for
the meaning of Zepp OS values, Gadgetbridge at `351b038` (2026-11-04),
both cloned with git. Facts only: Pulsus contains no code of either
(GPL-3.0, AGPL-3.0). **Not yet checked against the owner's database**:
the checklist is in [owner checks](owner-checks.md#real-data-on-the-phone-1).

# Where the database is

Amazfish writes one SQLite file through KDb, `amazfish.kexi`, in
`QStandardPaths::AppDataLocation`[^af-schema]; organisation and
application name are both `harbour-amazfish`[^af-app]. So:

| Amazfish installed as | Path |
|---|---|
| System package (postmarketOS, Alpine, distributions) | `~/.local/share/harbour-amazfish/harbour-amazfish/amazfish.kexi` |
| Flathub, `uk.co.piggz.amazfish`[^fh] | `~/.var/app/uk.co.piggz.amazfish/data/harbour-amazfish/harbour-amazfish/amazfish.kexi` |

Pulsus tries them in this order (`data.find_database`);
`PULSUS_DATABASE=<file>` overrides the search.

## Flatpak

The manifest grants read-only access to exactly these two folders
(`--filesystem=~/.local/share/harbour-amazfish:ro` and
`--filesystem=~/.var/app/uk.co.piggz.amazfish/data/harbour-amazfish:ro`).
Inside the sandbox the home directory is the real one, so the same paths
work. Pulsus has no D-Bus names; the network is for "Report a Problem…"
only ([permissions](dependencies.md#permissions)).

## Reading safely

Pulsus never opens Amazfish's file for writing, and never holds an
SQLite lock on it: it copies the file's bytes into
`~/.cache/pulsus/amazfish-snapshot.sqlite` and reads only the copy
(`data.snapshot`).

Why no lock: KDb opens SQLite with the default rollback journal and no
busy timeout, so while any reader holds a SHARED lock (as SQLite's
backup API does for the whole copy) Amazfish's COMMIT fails at once
with "database is locked"[^kdb-sqlite]. Amazfish ignores the result of
`tg.commit()`, moves its sync point on and never fetches those minutes
again[^af-fetch] (#29). Copying in steps does not help: Python's
`backup(pages=…)` runs the steps back to back.

How the copy stays consistent without a lock: a writer creates
`amazfish.kexi-journal` before it changes the file and raises the
header's change counter before it deletes the journal. So the copy is
kept only if no journal with content exists before and after the copy,
and the file's modification time, size and first 100 bytes are the same
before and after. Otherwise `data.Busy`: the copy is thrown away, the old
snapshot stays, and `data/source.py` tries again after 3 s, five times;
a later change in the folder starts again. Each kept copy must pass
`PRAGMA quick_check` (0.09 s for a year of demo data on the cloud host).
A database in WAL mode (header byte 18 is 2; KDb does not use it) is
still copied with the backup API from a `mode=ro` connection: there
readers never block writers, and the newest commits may be only in the
`-wal` file. A journal in `PERSIST` mode would look like a write that
never ends; KDb uses the default `DELETE`. Tests in `tests/test_data.py`
commit from a writer set up like KDb while snapshots run.

A file monitor on the folder takes a new snapshot 3 s after Amazfish
stopped writing, and again when the window comes back to the front
(`data/source.py`). If the very first snapshot meets a write, the window
shows its "no data" page with a note that Amazfish is saving data, and
Today once the retry succeeds. The note follows `Source.error`: once the
five tries are used up it says "Amazfish was saving data during every
try" and no longer promises a retry. Look Again replaces the `Source`
and stops the old one first (`Source.stop`: handlers, file monitor and
retry timer), so two never copy into the same snapshot (#43). Older Amazfish versions lack some tables;
every query checks first.

When a snapshot fails for another reason (full storage, an unreadable
cache, a damaged copy), the old snapshot stays and `Source.error` holds
the reason (an `OSError` without its path, so it fits a phone's
banner); its `notify::error` shows Today's banner "Watch Health can't
read Amazfish's newest data: …" with **Try Again**, which takes a
snapshot at once. That banner replaces the 24-hour "open Amazfish to
sync" banner, because syncing the watch does not help then, and the line
at the bottom says "Newest data Watch Health could read from Amazfish".
A good snapshot clears it (#33). The banner also shows when Amazfish
was writing during all five tries while an old snapshot exists. Try
Again gives the copy its five tries again; when Amazfish is writing at
that moment, a toast says that Watch Health tries again in a moment.
A failed copy never leaves its `.tmp` file behind, also when the final
rename fails.

## Checking on the phone

About ▸ Troubleshooting shows a text made by `data/report.py`: the
database path, the rows of every table Pulsus reads with first and last
day, the twelve most frequent `raw_kind` values with their minutes, how
many heart-rate minutes are valid, 255 or 0, and the number of workouts.
Counts and dates only, no readings; it is made on demand and stored
nowhere. It answers "did Amazfish download this at all" without a shell
on the phone.

# What the Balance delivers

`ZeppOSDevice::supportedDataTypes` lists activity, GPS tracks, heart
rate, PAI, SpO₂, stress, HRV and temperature[^af-zepp]. **No sleep
sessions, no resting or maximum heart rate, no breathing rate**: the
watch has them, Gadgetbridge fetches them[^gb-fetch], Amazfish does not
([decision](decisions/amazfish-gaps.md): the owner reports it to
Amazfish; no fork).

# Tables

All timestamps are Unix seconds (`*_timestamp`); the `*_dt` text
columns are not used.

| Table | Columns Pulsus reads | Meaning |
|---|---|---|
| `mi_band_activity` | `timestamp`, `steps`, `heartrate`, `raw_kind` | One row per minute[^af-fetch]: steps in that minute, heart rate, what the watch thought you did |
| `stress` | `stress_timestamp`, `stress_value`, `stress_type` | 0–100; type 1 automatic, 2 measured by hand |
| `hrv` | `hrv_timestamp`, `hrv_value` | ms |
| `spo2` | `spo2_timestamp`, `spo2_value` | % |
| `temperature` | `temperature_timestamp`, `temperature_value` | °C (skin) |
| `pai` | `pai_date`, `pai_today`, `pai_total` | PAI earned that day and of the last 7 days |
| `sports_data` | `id`, `kind`, `name`, `start_timestamp`, `end_timestamp`, `gpx` | Workouts; `kind` is Amazfish's `ActivityKind`[^af-kind]; a Zepp OS watch's runs and rides come as `OutdoorRunning` (0x040000b1) and `OutdoorCycling` (0x040000b3), not `Running`/`Cycling`[^af-kind-zepp]; `name` like `OutdoorRunning-20261104-0730`, `gpx` the path of the track file ([GPS track](#gps-track)) |
| `sports_meta` | `sport_id`, `key`, `value`, `unit` | Workout numbers: `distanceMeters`, `workoutDuration` (s), `averageHR`, `maxHR`, `caloriesBurnt`, `paceAvg` (min/km), `averageSpeed` (m/s, written with `paceAvg` for every kind, rides included: 1000 / (60 × `paceAvg`); `inf` when the pace is 0), `steps`, …[^af-summary] |

Not read yet: `spo2sleep`, `info_log` (battery).

## Workouts

Amazfish fetches a workout only for a `TYPE_GPS_TRACK`
request[^af-fetcher]. Its hourly automatic sync and its "Download Data"
menu item ask for `TYPE_ACTIVITY` only[^af-sync]; the one place that
asks for workouts is the **Sports** page ("Sports Activities") with the
action **Download Next Activity**, which fetches one workout, the next
after the last one fetched, per tap[^af-sports-page]. So `sports_data`
stays empty until the user does that, however often the watch syncs.
This is the likely reason for "no workouts" with real data (#8, reported
2026-11-06); the row count is in About ▸ Troubleshooting. Pulsus's empty
Workouts page says how to download them. Pulsus's query matches the
table as Amazfish creates it (`start_timestamp` and `end_timestamp` are
unsigned integers in Unix seconds, written with the row[^af-schema]).

## GPS track

The column `sports_data.gpx` does not hold the track. After a workout's
detail is fetched, Amazfish writes `<name>.gpx` and `<name>.tcx` into
its data folder, next to the database (or into `~/Laufhelden` if that
folder exists, a Sailfish app), and stores the **path of the `.tcx`
file** in the column[^af-detail]. Amazfish's own UI falls back to the
column's text if no such file exists, so old rows may hold GPX text.

The GPX has one `<trkpt lat lon>` per valid GPS sample with `<ele>`,
`<time>` (ISO 8601 with offset) and a Garmin `TrackPointExtension` with
heart rate, cadence, speed and temperature[^af-gpx].

Pulsus (`data/track.py`) takes the file name from the column, swaps the
ending for `.gpx` and reads that file **only in the database's folder**,
which is the folder the Flatpak may read; a path elsewhere
(`~/Laufhelden`) gives no track. Text starting with `<` is read as GPX.
It uses the coordinates and times: the route, its length and the time
per kilometre. The heart rate of a workout keeps coming from the minute
rows, so workouts with and without GPS show the same numbers.

## Heart rate

`heartrate` 255 means "not measured" (Amazfish's own charts keep
`heartrate < 255`[^af-ui]); Pulsus also drops 0. Missing minutes stay
gaps in the charts. Amazfish stores no resting heart rate, so Pulsus
**estimates** it: the average of the day's 30 lowest one-minute readings
(`data/values.py`). A day gets the estimate only when it has at least
30 readings from asleep minutes (`raw_kind` 120, [sleep](#sleep)), so
the 30 lowest are resting ones; a day worn only for a workout, from the
evening on or with no sleep recorded has no resting heart rate: "–" on
Today, a gap in the chart, left out of averages and the normal range
(#31). Today's value appears once the night has 30 such minutes, so
not in the first minutes after midnight. These are mostly sleeping
minutes, so the estimate runs a few beats below the watch's own resting
value; it is labelled as an estimate.

The **maximum heart rate** behind the workouts' zones is an estimate
too, unless the user sets one in Preferences: the highest one-minute
reading that a reading within a minute before or after confirms (at
most 10 bpm apart), and a workout's own `maxHR` only when it is at most
10 bpm above that (`data/maximum.py`, #34). A wrist sensor gives a
single wrong minute now and then; before, one such minute (say 238 bpm
amid runs at 185) set every zone for good. A real peak lasts more than
a minute, so it still counts. Minutes hours apart confirm nothing.

## Sleep

Zepp OS watches mark asleep minutes with `raw_kind` 120, not worn with
115 and charging with 118[^gb-kind]. The sleep stages (light, deep,
REM) come from separate sleep data, which Amazfish does not fetch for
Zepp OS; the extra bytes of each minute that Gadgetbridge reads for
stages are dropped by Amazfish (`m_sampleSize == 8`)[^af-fetch].

Amazfish's own sleep chart counts minutes whose low four bits are 9
(light) or 11 (deep)[^af-ui]: `120 & 0xf` is 8, so **Amazfish probably
shows no sleep for the Balance**. Pulsus reads 120 as asleep and builds
the night's main sleep (`data/sleep.py`): the night runs from
noon to noon and belongs to the morning's date; asleep minutes closer
than 60 min form one sleep. Each sleep of at least 20 min that starts
at 18:00 or later grows into a night: every other such sleep within 3 h
of it joins, again and again, so a wake-up of an hour or more at 3 a.m.
stays awake time in the night instead of cutting it in two (#30). A
sleep that starts before 18:00 joins nothing and is a night only on its
own, so afternoon naps stay out. Asleep minutes between a night's first
and last minute count as asleep; the night with the most asleep time is
the night's sleep, also when one nap is longer than each half of it. Pulsus shows asleep and awake only.
