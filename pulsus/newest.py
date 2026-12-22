"""What Today says about how new Amazfish's data is: the line at the
bottom and the banner, either for a snapshot that failed (#33, with Try
Again) or for data older than a day (#26, with a button to the newest
day that has data)."""
from datetime import timedelta

from gi.repository import Adw, Gtk

from pulsus import text

# A banner when Amazfish has not stored anything for this long.
STALE = timedelta(hours=24)


def is_stale(last, now):
    return last is None or now - last > STALE


class Newest:
    def __init__(self, window, show_newest):
        self.window = window
        self.show_newest = show_newest
        self.banner = Adw.Banner(use_markup=False)   # the error is plain text
        self.banner.connect("button-clicked", self._on_button)
        self.status = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER,
                                css_classes=["caption", "dimmed"])
        self.last = None
        self._seen = False
        self._action = None
        self._toast = None

    def arrived(self, last, now):
        """Take the newest sample's time; True when it is newer than data
        that was older than a day, or the first data at all, so Today can
        say that Amazfish has synced."""
        old, seen = self.last, self._seen
        self.last, self._seen = last, True
        if not seen or last is None:
            return False
        return old is None or (last > old and is_stale(old, now))

    def say_new_data(self):
        """The toast for `arrived`. Amazfish writes a long sync in parts
        that each make a snapshot: no second toast while one is shown."""
        if self._toast is None:
            self._toast = self.window.toast("New data from Amazfish")
            if self._toast is not None:
                self._toast.connect("dismissed", self._on_dismissed)

    def _on_dismissed(self, *_):
        self._toast = None

    def update(self, day, now):
        """`day`: the day Today shows; the banner's button is hidden there."""
        last = self.last
        error = self.window.source.error
        if last is None:
            self.status.set_label("Amazfish has not stored any data yet.")
        else:
            newest = ("Newest data Watch Health could read from Amazfish"
                      if error else "Newest data from Amazfish")
            self.status.set_label(f"{newest}: {text.ago(last, now)}. "
                                  "Watch Health only shows what Amazfish has downloaded "
                                  "from the watch.")
        # A failed snapshot comes first: syncing the watch does not help then.
        if error:
            self._show(f"Watch Health can't read Amazfish's newest data: {error}",
                       "Try Again", self.window.try_again)
        elif last is None:
            self._show("Amazfish has no data from the watch yet. "
                       "Open Amazfish to sync the watch.")
        elif is_stale(last, now):
            when = text.day(last.date(), now.date())
            when = "yesterday" if when == "Yesterday" else when
            button = (None if day == last.date()
                      else f"Show {text.short_day(last.date())}")
            self._show(f"Newest data from Amazfish: {when}. "
                       "Open Amazfish to sync the watch.", button, self.show_newest)
        else:
            self._show(None)

    def _show(self, title, button=None, action=None):
        self.banner.set_title(title or "")
        self.banner.set_button_label(button)
        self._action = action if button else None
        self.banner.set_revealed(title is not None)

    def _on_button(self, *_):
        if self._action is not None:
            self._action()
