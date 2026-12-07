"""Where Amazfish keeps its database, and the read-only snapshot Pulsus
takes of it (docs/amazfish-data.md#reading-safely). No GTK."""
import os
import shutil
import sqlite3
from pathlib import Path

# Where Amazfish keeps its database: QStandardPaths::AppDataLocation with
# organisation and application "harbour-amazfish", file "amazfish.kexi".
_RELATIVE = Path("harbour-amazfish") / "harbour-amazfish" / "amazfish.kexi"
LOCATIONS = (
    # Installed as a system package (postmarketOS, Alpine, distributions).
    Path(".local/share") / _RELATIVE,
    # Installed from Flathub (uk.co.piggz.amazfish).
    Path(".var/app/uk.co.piggz.amazfish/data") / _RELATIVE,
)

def find_database(home=None, environ=None):
    """The Amazfish database, or None. PULSUS_DATABASE overrides the
    search. Inside the Flatpak the home directory is the real one, so
    the same paths work there (docs/amazfish-data.md#flatpak)."""
    environ = os.environ if environ is None else environ
    if environ.get("PULSUS_DATABASE"):
        path = Path(environ["PULSUS_DATABASE"]).expanduser()
        return path if path.is_file() else None
    home = Path(home or Path.home())
    for relative in LOCATIONS:
        path = home / relative
        if path.is_file():
            return path
    return None


def searched_paths(home=None):
    home = Path(home or Path.home())
    return [home / relative for relative in LOCATIONS]


class Busy(OSError):
    """Amazfish was writing while Pulsus copied: no snapshot was taken,
    try again later."""


# The first bytes of an SQLite file: its header, with the write mode at
# offset 18 (2 = WAL) and a change counter every commit raises at 24.
_HEADER = 100


def snapshot(source, target):
    """Copy the database `source` to `target` without writing to it and
    without taking an SQLite lock, so Amazfish's writes never fail
    because of Pulsus (docs/amazfish-data.md#reading-safely). Raises
    Busy if Amazfish wrote during the copy; `target` then stays as it
    was, and on any failure no `.tmp` file is left. Returns `target`."""
    source = Path(source).resolve()
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    try:
        if _state(source)[2][18:19] == b"\x02":
            _backup(source, tmp)
        else:
            _copy(source, tmp)
        _check(tmp)
        tmp.replace(target)
    except BaseException:
        # A half-written copy would only take more of a full disk.
        tmp.unlink(missing_ok=True)
        raise
    return target


def _state(path):
    st = path.stat()
    with open(path, "rb") as f:
        return st.st_mtime_ns, st.st_size, f.read(_HEADER)


def _writing(path):
    """A rollback journal with content: a transaction has started, and
    the database file may be half written."""
    try:
        return path.with_name(path.name + "-journal").stat().st_size > 0
    except FileNotFoundError:
        return False


def _copy(source, tmp):
    """The file's bytes, kept only if no transaction ran during the copy:
    a writer creates the journal before it changes the file and raises
    the change counter before it deletes the journal."""
    before = _state(source)
    if _writing(source):
        raise Busy(f"{source.name} is being written")
    shutil.copyfile(source, tmp)
    if _writing(source) or _state(source) != before:
        raise Busy(f"{source.name} changed during the copy")


def _backup(source, tmp):
    """In WAL mode readers never block writers, and the newest commits
    may be only in the -wal file: SQLite's backup API."""
    src = sqlite3.connect(f"{source.as_uri()}?mode=ro", uri=True)
    try:
        dst = sqlite3.connect(tmp)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()


def _check(path):
    db = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
    try:
        result = db.execute("PRAGMA quick_check").fetchone()[0]
    finally:
        db.close()
    if result != "ok":
        raise sqlite3.DatabaseError(f"copy is damaged: {result}")
