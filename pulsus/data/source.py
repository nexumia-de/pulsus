"""Amazfish's database as Pulsus sees it: found, copied into a private
snapshot, and copied again shortly after Amazfish has written to it, so
the pages follow every sync without Pulsus talking to Amazfish
(docs/amazfish-data.md#reading-safely)."""
import logging

from gi.repository import Gio, GLib, GObject

from pulsus import settings
from pulsus.data.location import Busy, find_database, snapshot
from pulsus.data.store import Store

log = logging.getLogger("pulsus.source")

# Amazfish writes a sync in many small transactions: wait until it has
# been quiet this long before taking a new snapshot.
SETTLE_MS = 3000
# A copy Amazfish wrote into is thrown away and tried again after
# SETTLE_MS, this many times; after that the old snapshot stays until
# the folder changes again.
TRIES = 5


class Source(GObject.Object):
    """`store` is a pulsus.data.Store on the newest snapshot, or None if
    no database was found. "changed" is emitted after a new snapshot.
    `error` says why the newest data could not be read (the old store
    stays), None after a good snapshot; "notify::error" follows it."""

    __gsignals__ = {"changed": (GObject.SignalFlags.RUN_FIRST, None, ())}
    error = GObject.Property(type=str, default=None)

    def __init__(self, path=None, watch=True):
        super().__init__()
        self.path = path or find_database()
        self.store = None
        self._monitors = []
        self._timeout = 0
        self._stamp = None
        self._tries = 0
        self.reload()
        if watch and self.path is not None:
            self._watch()

    @property
    def found(self):
        return self.store is not None

    def _file_stamp(self):
        stamps = []
        for suffix in ("", "-journal", "-wal"):
            try:
                st = self.path.with_name(self.path.name + suffix).stat()
                stamps.append((st.st_mtime_ns, st.st_size))
            except OSError:
                stamps.append(None)
        return tuple(stamps)

    def reload(self):
        """Take a new snapshot if the database changed since the last
        one. Returns True if the store is new."""
        if self.path is None:
            return False
        stamp = self._file_stamp()
        if stamp == self._stamp and self.store is not None:
            return False
        try:
            target = snapshot(self.path, settings.cache_dir() / "amazfish-snapshot.sqlite")
            new = Store(target, folder=self.path.parent)
        except Busy as e:
            self._try_again(e)
            return False
        except Exception as e:   # sqlite3.Error, OSError: keep the old one
            log.warning("can't read %s: %s", self.path, e)
            # The reason without the path, so it fits a phone's banner.
            reason = e.strerror if isinstance(e, OSError) else None
            self.error = reason or str(e) or type(e).__name__
            return False
        if self.store is not None:
            self.store.close()
        self.store = new
        if self.error is not None:
            self.error = None
        self._stamp = stamp
        self._tries = 0
        log.debug("snapshot of %s", self.path)
        return True

    def _try_again(self, reason):
        self._tries += 1
        log.debug("no snapshot (%s), try %d of %d", reason, self._tries, TRIES)
        if self._tries >= TRIES:
            # Out of tries with old data: say so, as for any failure (#33).
            self.error = "Amazfish was saving data during every try"
        elif self.store is None:
            self.error = ("Amazfish is saving data. Watch Health tries again "
                          "in a moment.")
        if self._tries < TRIES and not self._timeout:
            self._timeout = GLib.timeout_add(SETTLE_MS, self._on_settled)

    def _watch(self):
        # The directory, so journals and a replaced file are seen too.
        directory = Gio.File.new_for_path(str(self.path.parent))
        try:
            monitor = directory.monitor_directory(Gio.FileMonitorFlags.NONE, None)
        except GLib.Error as e:
            log.info("no file monitor: %s", e.message)
            return
        monitor.connect("changed", self._on_changed)
        self._monitors.append(monitor)

    def _on_changed(self, monitor, file, other, event):
        if not file.get_basename().startswith(self.path.name):
            return
        self._tries = 0
        if self._timeout:
            GLib.source_remove(self._timeout)
        self._timeout = GLib.timeout_add(SETTLE_MS, self._on_settled)

    def _on_settled(self):
        self._timeout = 0
        if self.reload():
            self.emit("changed")
        return GLib.SOURCE_REMOVE

    def stop(self):
        """Stop watching: no monitors, no retry, no more signals. For a
        Source that is replaced by a new one (Look Again, #43)."""
        for monitor in self._monitors:
            monitor.cancel()
        self._monitors.clear()
        if self._timeout:
            GLib.source_remove(self._timeout)
            self._timeout = 0

    @property
    def waiting(self):
        """A new snapshot is due within SETTLE_MS (Amazfish is writing)."""
        return bool(self._timeout)

    def refresh(self):
        """Check now (the window came back to the front, Try Again); a
        copy Amazfish writes into gets its TRIES again."""
        self._tries = 0
        if self.reload():
            self.emit("changed")
