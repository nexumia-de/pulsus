"""The window: one navigation view (swipe back everywhere), the Today page
as its root, and a status page while no Amazfish database is found."""
import logging
from datetime import date

from gi.repository import Adw, Gio, GLib, Gtk
from phosh_toolkit import closing

from pulsus import NAME, data
from pulsus.metrics import BY_ID

log = logging.getLogger("pulsus.window")


class Window(Adw.ApplicationWindow):
    def __init__(self, app, source, settings_store):
        super().__init__(application=app, default_width=1000,
                         default_height=700, title=NAME)
        # Breakpoints need a minimum size (phosh-toolkit adaptive rules).
        self.set_size_request(360, 294)
        self.source = None
        self._handlers = []
        self.settings_store = settings_store
        self.settings = settings_store.load()
        self.nav = Adw.NavigationView()
        # Closed pages and dialogs are freed (#78). None of them waits for a
        # late answer; one that does asks closing.closed() first.
        closing.Closer("pulsus").follow(self, self.nav)
        self.toasts = Adw.ToastOverlay(child=self.nav)
        self.set_content(self.toasts)
        self.today = None
        self.home = None
        self._status = None
        self._use(source)
        # Back in front: Amazfish may have synced meanwhile.
        self.connect("notify::is-active", self._on_active)
        # Past midnight Today also moves on while the window stays in front
        # and Amazfish does not sync (#32); seconds timers are batched.
        self._clock = GLib.timeout_add_seconds(60, self._on_clock)
        self.connect("destroy", lambda *_: GLib.source_remove(self._clock))
        self._show_root()

    def menu_model(self):
        menu = Gio.Menu()
        menu.append("Preferences", "app.preferences")
        menu.append("Report a Problem…", "app.report-problem")
        menu.append("What's New", "app.whats-new")
        menu.append(f"About {NAME}", "app.about")
        return menu

    def _use(self, source):
        """Follow `source`; a replaced one stops watching, so two never copy
        into the same snapshot (#43)."""
        if self.source is not None:
            for handler in self._handlers:
                self.source.disconnect(handler)
            self.source.stop()
        self.source = source
        self._handlers = [source.connect("changed", self._on_changed),
                          source.connect("notify::error", self._on_error)]

    def _show_root(self):
        if self.source.found:
            from pulsus.home import HomePage
            self.home = HomePage(self)
            self.today = self.home.today
            self.nav.replace([self.home])
        else:
            self.home = self.today = None
            self._status = None
            self.nav.replace([self._missing_page()])

    def _missing_page(self):
        page = Adw.NavigationPage(title=NAME, tag="missing")
        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar()
        menu = Gtk.MenuButton(icon_name="open-menu-symbolic", tooltip_text="Main Menu",
                              primary=True, menu_model=self.menu_model())
        menu.update_property([Gtk.AccessibleProperty.LABEL], ["Main Menu"])
        header.pack_end(menu)
        toolbar.add_top_bar(header)
        paths = "\n".join(GLib.markup_escape_text(str(p))
                          for p in data.searched_paths())
        status = Adw.StatusPage(icon_name="pulsus-heart-symbolic",
                                title="No Amazfish Data Found")
        self._missing_text = (
            "Watch Health shows the data that Amazfish downloads from your "
            "watch. Pair your watch in Amazfish and let it sync once.\n\n"
            f"<small>Watch Health looked for:\n{paths}</small>")
        self._status = status
        self._update_missing()
        button = Gtk.Button(label="Look Again", halign=Gtk.Align.CENTER)
        button.add_css_class("pill")
        button.add_css_class("suggested-action")
        button.connect("clicked", self._on_look_again)
        status.set_child(button)
        toolbar.set_content(status)
        page.set_child(toolbar)
        return page

    def _update_missing(self):
        """The missing page's text with the newest error: it follows the
        retries instead of keeping the text it was built with (#43)."""
        text = self._missing_text
        if self.source.error:
            text += ("\n\n<small>" + GLib.markup_escape_text(self.source.error)
                     + "</small>")
        self._status.set_description(text)

    def _on_look_again(self, *_):
        path = data.find_database()
        if path is None:
            self.toast("Still no Amazfish database")
            return
        from pulsus.data.source import Source
        self._use(Source(path))
        # A window opened later uses it too, not the stopped one.
        self.get_application().source = self.source
        self._show_root()

    def _on_active(self, *_):
        if self.is_active() and self.source.found:
            # After midnight Today moves on even if Amazfish has not synced.
            self._on_clock()
            self.source.refresh()

    def _on_clock(self):
        # After midnight Today and the metric pages at the newest period
        # move on to the new day.
        if self.today is not None and self.today.date_changed():
            for page in self._pages():
                if hasattr(page, "refresh"):
                    page.refresh()
        return GLib.SOURCE_CONTINUE

    def _on_changed(self, *_):
        """A new snapshot: refresh every page on the stack, or show Today
        if the first snapshot had to wait for Amazfish."""
        if self.today is None:
            self._show_root()
            return
        for page in self._pages():
            if hasattr(page, "refresh"):
                page.refresh()

    def _on_error(self, *_):
        """A snapshot failed or worked again: Today's banner says so."""
        if self.today is not None:
            self.today.update_status()
        elif self._status is not None:
            self._update_missing()

    def try_again(self):
        """Today's banner after a failed snapshot."""
        self.source.refresh()
        if self.source.waiting:
            self.toast("Amazfish is saving data. Watch Health tries again in a moment.")
        elif self.source.error:
            self.toast("Watch Health still can't read Amazfish's data")

    def _pages(self):
        stack = self.nav.get_navigation_stack()
        return [stack.get_item(i) for i in range(stack.get_n_items())]

    def toast(self, message):
        toast = Adw.Toast(title=GLib.markup_escape_text(message))
        self.toasts.add_toast(toast)
        return toast

    # --- navigation ----------------------------------------------------

    def _day(self):
        return self.today.day if self.today is not None else date.today()

    def show_metric(self, metric_id, day=None, range_id=None, on_top=False):
        """Without `range_id` the page opens on the range it last showed
        (#22). `on_top`: push onto the visible page (back returns to it),
        else onto Today."""
        if not self.source.found or metric_id not in BY_ID:
            return
        from pulsus.metric import MetricPage
        if not on_top:
            self.show_today()
        self.nav.push(MetricPage(self, BY_ID[metric_id], day or self._day(),
                                 range_id or self.settings.ranges.get(metric_id)))

    def _show_view(self, name):
        """One of the home page's views, with nothing pushed on top."""
        if self.home is None:
            return
        self.nav.pop_to_page(self.home)
        self.home.show(name)

    def show_today(self):
        self._show_view("today")

    def show_workouts(self):
        self._show_view("workouts")

    def show_summary(self):
        self._show_view("summary")

    def show_workout(self, workout_id):
        from pulsus.workout.page import WorkoutPage
        workout = self.source.store.workout(workout_id) if self.source.found else None
        if workout is not None:
            self.nav.push(WorkoutPage(self, workout))

    def save_settings(self):
        self.settings_store.save(self.settings)
        for page in self._pages():
            if hasattr(page, "refresh"):
                page.refresh()
