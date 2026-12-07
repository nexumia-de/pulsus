"""Reading Amazfish's database: finding it, the read-only snapshot, and
the daily values, checked against hand-made minutes."""
import os
import shutil
import sqlite3
import stat
import threading
import time as time_module
from datetime import date, datetime, time, timedelta

import pytest

from pulsus import data as store
from pulsus import demo
from pulsus.data.values import KIND_SLEEP
from pulsus.metrics import METRICS


def make_db(path, minutes):
    """A database with Amazfish's activity table and the given
    (datetime, steps, heartrate, raw_kind) minutes."""
    db = sqlite3.connect(path)
    db.executescript(demo.SCHEMA)
    db.executemany(
        "INSERT INTO mi_band_activity (timestamp, steps, heartrate, raw_kind) "
        "VALUES (?, ?, ?, ?)",
        [(int(t.timestamp()), s, h, k) for t, s, h, k in minutes])
    db.commit()
    db.close()
    return path


def test_finds_the_native_and_the_flatpak_location(tmp_path):
    assert store.find_database(home=tmp_path, environ={}) is None
    flatpak = tmp_path / store.LOCATIONS[1]
    flatpak.parent.mkdir(parents=True)
    flatpak.write_bytes(b"")
    assert store.find_database(home=tmp_path, environ={}) == flatpak
    native = tmp_path / store.LOCATIONS[0]
    native.parent.mkdir(parents=True)
    native.write_bytes(b"")
    # The system package wins if both exist.
    assert store.find_database(home=tmp_path, environ={}) == native
    assert store.find_database(home=tmp_path, environ={
        "PULSUS_DATABASE": str(flatpak)}) == flatpak
    assert store.find_database(home=tmp_path, environ={
        "PULSUS_DATABASE": str(tmp_path / "none")}) is None


def test_snapshot_never_writes_to_amazfish(tmp_path, demo_db):
    """The database stays byte for byte the same, in a read-only
    directory as in the Flatpak (--filesystem=…:ro)."""
    source_dir = tmp_path / "amazfish"
    source_dir.mkdir()
    source = source_dir / "amazfish.kexi"
    source.write_bytes(demo_db.read_bytes())
    before = source.read_bytes()
    source.chmod(stat.S_IRUSR)
    source_dir.chmod(stat.S_IRUSR | stat.S_IXUSR)
    try:
        copy = store.snapshot(source, tmp_path / "cache" / "snapshot.sqlite")
        s = store.Store(copy)
        assert s.has("mi_band_activity")
        s.close()
        assert sorted(os.listdir(source_dir)) == ["amazfish.kexi"]
    finally:
        source_dir.chmod(stat.S_IRWXU)
        source.chmod(stat.S_IRUSR | stat.S_IWUSR)
    assert source.read_bytes() == before


def test_snapshot_while_amazfish_holds_a_write_transaction(tmp_path, demo_db):
    """Amazfish's file may be half written: no copy, the old one stays."""
    source = tmp_path / "amazfish.kexi"
    source.write_bytes(demo_db.read_bytes())
    target = store.snapshot(source, tmp_path / "snapshot.sqlite")
    before = target.read_bytes()
    writer = sqlite3.connect(source)
    writer.execute("BEGIN")
    writer.execute("INSERT INTO mi_band_activity (timestamp, steps) VALUES (1, 5)")
    try:
        with pytest.raises(store.Busy):
            store.snapshot(source, target)
    finally:
        writer.rollback()
        writer.close()
    assert target.read_bytes() == before
    assert not target.with_suffix(".tmp").exists()


def test_amazfish_commits_while_a_snapshot_is_taken(tmp_path):
    """A writer set up like KDb (no busy timeout, rollback journal) never
    fails because Pulsus copies the file (#29)."""
    source = demo.create(tmp_path / "amazfish.kexi", days=365)
    target = tmp_path / "snapshot.sqlite"
    errors = []

    def copy():
        try:
            store.snapshot(source, target)
        except store.Busy:
            pass
        except Exception as e:   # a torn copy kept, or quick_check failed
            errors.append(e)

    for i in range(20):
        thread = threading.Thread(target=copy)
        thread.start()
        time_module.sleep(0.005)
        writer = sqlite3.connect(source, timeout=0, isolation_level=None)
        try:
            writer.execute("BEGIN")
            writer.execute("INSERT INTO mi_band_activity (timestamp, steps, heartrate, "
                           "raw_kind) VALUES (?, 10, 70, 1)", (2_000_000_000 + i * 60,))
            writer.execute("COMMIT")
        finally:
            writer.close()
            thread.join()
    assert errors == []
    db = sqlite3.connect(source)
    assert db.execute("SELECT count(*) FROM mi_band_activity "
                      "WHERE timestamp >= 2000000000").fetchone()[0] == 20
    db.close()
    # Copies that overlapped a commit were thrown away; once Amazfish is
    # quiet, the snapshot is the file.
    assert store.snapshot(source, target).read_bytes() == source.read_bytes()


def test_a_copy_the_file_changed_during_is_thrown_away(tmp_path, demo_db, monkeypatch):
    source = tmp_path / "amazfish.kexi"
    source.write_bytes(demo_db.read_bytes())
    target = store.snapshot(source, tmp_path / "snapshot.sqlite")
    before = target.read_bytes()
    copyfile = shutil.copyfile

    def copy_while_amazfish_commits(src, dst):
        copyfile(src, dst)
        db = sqlite3.connect(source)
        db.execute("UPDATE mi_band_activity SET steps = steps + 1 WHERE rowid = 1")
        db.commit()
        db.close()

    monkeypatch.setattr(shutil, "copyfile", copy_while_amazfish_commits)
    with pytest.raises(store.Busy):
        store.snapshot(source, target)
    assert target.read_bytes() == before
    assert not target.with_suffix(".tmp").exists()
    monkeypatch.setattr(shutil, "copyfile", copyfile)
    assert store.snapshot(source, target).read_bytes() == source.read_bytes()


def test_a_damaged_copy_is_thrown_away(tmp_path, demo_db):
    source = tmp_path / "amazfish.kexi"
    data = bytearray(demo_db.read_bytes())
    page = int.from_bytes(data[16:18], "big")
    middle = len(data) // 2 // page * page
    data[middle:middle + page] = bytes(page)
    source.write_bytes(bytes(data))
    with pytest.raises(sqlite3.DatabaseError):
        store.snapshot(source, tmp_path / "snapshot.sqlite")
    assert not (tmp_path / "snapshot.sqlite").exists()
    assert not (tmp_path / "snapshot.tmp").exists()


def test_a_copy_that_can_not_be_put_in_place_is_deleted(tmp_path, demo_db):
    """Full storage or a blocked target: no .tmp copy stays behind to
    take more space (#33)."""
    target = tmp_path / "snapshot.sqlite"
    target.mkdir()
    (target / "in-the-way").touch()
    with pytest.raises(OSError):
        store.snapshot(demo_db, target)
    assert not (tmp_path / "snapshot.tmp").exists()


def test_snapshot_of_a_wal_database_has_its_newest_commits(tmp_path, demo_db):
    source = tmp_path / "amazfish.kexi"
    source.write_bytes(demo_db.read_bytes())
    writer = sqlite3.connect(source)
    writer.execute("PRAGMA journal_mode=WAL")
    writer.execute("PRAGMA wal_autocheckpoint=0")
    writer.execute("INSERT INTO mi_band_activity (timestamp, steps) VALUES (1, 5)")
    writer.commit()
    try:
        copy = store.snapshot(source, tmp_path / "snapshot.sqlite")
        db = sqlite3.connect(copy)
        assert db.execute("SELECT count(*) FROM mi_band_activity "
                          "WHERE timestamp = 1").fetchone()[0] == 1
        db.close()
    finally:
        writer.close()


def test_steps_heart_rate_and_gaps(tmp_path):
    day = date(2026, 3, 10)
    t0 = datetime.combine(day, time(8, 0))
    minutes = [(t0 + timedelta(minutes=n), 100, 255 if n % 2 else 60 + n, 80)
               for n in range(40)]
    # The next day: only readings of 0 (no reading).
    minutes += [(t0 + timedelta(days=1, minutes=n), 7, 0, 80) for n in range(3)]
    s = store.Store(make_db(tmp_path / "a.kexi", minutes))
    assert s.daily_steps(day, day + timedelta(days=2)) == {
        day: 4000, day + timedelta(days=1): 21}
    readings = [m.heart_rate for m in s.day_minutes(day)]
    assert readings[:3] == [60, None, 62]
    lo, avg, hi = s.daily_heart_rate_range(day, day)[day]
    assert (lo, hi) == (60, 98)
    # 20 awake readings and no asleep ones: no resting heart rate.
    assert s.daily_resting_heart_rate(day, day + timedelta(days=1)) == {}


def test_resting_heart_rate_needs_asleep_readings(tmp_path):
    day = date(2026, 12, 3)
    # Worn only for a 25-minute run at 140–159 bpm (#31).
    run = datetime.combine(day, time(18, 0))
    minutes = [(run + timedelta(minutes=n), 150, 140 + n % 20, 1) for n in range(25)]
    # The next day: 29 asleep minutes are not enough, ...
    night = datetime.combine(day + timedelta(days=1), time(0, 0))
    minutes += [(night + timedelta(minutes=n), 0, 50, KIND_SLEEP) for n in range(29)]
    minutes += [(night + timedelta(hours=8, minutes=n), 0, 90, 80) for n in range(300)]
    # ... the day after, 30 asleep minutes and a run are.
    night += timedelta(days=1)
    minutes += [(night + timedelta(minutes=n), 0, 48 + n % 5, KIND_SLEEP)
                for n in range(30)]
    minutes += [(night + timedelta(hours=8, minutes=n), 150, 150, 1) for n in range(60)]
    s = store.Store(make_db(tmp_path / "r.kexi", minutes))
    resting = s.daily_resting_heart_rate(day, day + timedelta(days=2))
    assert resting == {day + timedelta(days=2): pytest.approx(50)}


def test_sleep_from_the_watch_minutes(tmp_path):
    night = date(2026, 3, 11)
    bed = datetime.combine(night - timedelta(days=1), time(23, 0))
    minutes = []
    for n in range(8 * 60):
        t = bed + timedelta(minutes=n)
        # Awake 02:00–02:20, and a 10-minute nap in the afternoon before.
        kind = 80 if 180 <= n < 200 else KIND_SLEEP
        minutes.append((t, 0, 55, kind))
    nap = datetime.combine(night - timedelta(days=1), time(15, 0))
    minutes += [(nap + timedelta(minutes=n), 0, 60, KIND_SLEEP) for n in range(10)]
    s = store.Store(make_db(tmp_path / "s.kexi", minutes))
    sleep = s.sleeps(night, night)[night]
    assert sleep.start == bed
    assert sleep.end == bed + timedelta(hours=8)
    assert sleep.asleep == timedelta(hours=8) - timedelta(minutes=20)
    assert sleep.awake == timedelta(minutes=20)
    assert len(sleep.segments) == 2
    assert s.daily_sleep(night, night + timedelta(days=1)) == {night: sleep.asleep}


def test_old_database_without_tables(tmp_path):
    db = sqlite3.connect(tmp_path / "old.kexi")
    db.execute("CREATE TABLE mi_band_activity (id INTEGER, timestamp INTEGER, "
               "steps INTEGER, heartrate INTEGER, raw_kind INTEGER)")
    db.close()
    s = store.Store(tmp_path / "old.kexi")
    today = date.today()
    assert s.daily_stress(today, today) == {}
    assert s.daily_pai(today, today) == {}
    assert s.workouts() == []
    assert s.latest("hrv") is None
    assert s.last_sample() is None


def test_demo_has_every_kind_of_data(demo_db):
    s = store.Store(demo_db)
    today = date.today()
    week = today - timedelta(days=6)
    assert len(s.daily_steps(week, today)) == 7
    assert len(s.sleeps(week, today)) == 7
    for method in ("daily_stress", "daily_spo2", "daily_hrv", "daily_temperature",
                   "daily_pai", "daily_resting_heart_rate"):
        assert getattr(s, method)(week, today), method
    workouts = s.workouts()
    assert workouts and workouts[0].start >= workouts[-1].start
    assert workouts[0].number("distanceMeters") > 0
    assert s.workout(workouts[0].id).id == workouts[0].id


def test_demo_person_has_every_value_from_midnight(tmp_path):
    """The Today page of the demo person (screenshots, test_ui.py) shows
    every metric at any time of day, also in the first minute; the
    resting heart rate once 30 asleep minutes are measured, by 01:00."""
    midnight = datetime.combine(date.today(), time())
    day = midnight.date()
    for now in (midnight, midnight + timedelta(hours=1)):
        db = store.Store(demo.create(tmp_path / "amazfish.kexi", now=now, days=3))
        for metric in METRICS:
            if metric.id != "heart-rate" or now > midnight:
                assert day in getattr(db, metric.daily)(day, day), (metric.id, now)
        db.close()
