"""The window: one navigation view (swipe back everywhere), the Today page
as its root, and a status page while no Amazfish database is found."""
import logging
from datetime import date

from gi.repository import Adw, Gio, GLib, Gtk

from pulsus import NAME, data
from pulsus.metrics import BY_ID

log = logging.getLogger("pulsus.window")


class Window(Adw.ApplicationWindow):
    def __init__(self, app, source, settings_store):
        super().__init__(application=app, default_width=1000,
                         default_height=700, title=NAME)
        # Breakpoints need a minimum size (phosh-toolkit adaptive rules).
        self.set_size_request(360, 294)
        self.source = source
        self.settings_store = settings_store
        self.settings = settings_store.load()
        self.nav = Adw.NavigationView()
        self.toasts = Adw.ToastOverlay(child=self.nav)
        self.set_content(self.toasts)
        self.today = None
        source.connect("changed", self._on_changed)
        source.connect("notify::error", self._on_error)
        # Back in front: Amazfish may have synced meanwhile.
        self.connect("notify::is-active", self._on_active)
        # Past midnight Today also moves on while the window stays in front
        # and Amazfish does not sync (#32); seconds timers are batched.
        self._clock = GLib.timeout_add_seconds(60, self._on_clock)
        self.connect("destroy", lambda *_: GLib.source_remove(self._clock))
        self._show_root()

    def menu_model(self):
        menu = Gio.Menu()
        menu.append("Summary", "app.show-summary")
        menu.append("Workouts", "app.show-workouts")
        menu.append("Preferences", "app.preferences")
        menu.append("Report a Problem…", "app.report-problem")
        menu.append(f"About {NAME}", "app.about")
        return menu

    def _show_root(self):
        if self.source.found:
            from pulsus.today import TodayPage
            self.today = TodayPage(self)
            self.nav.replace([self.today])
        else:
            self.today = None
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
        status = Adw.StatusPage(
            icon_name="pulsus-heart-symbolic", title="No Amazfish Data Found",
            description="Watch Health shows the data that Amazfish downloads from your "
                        "watch. Pair your watch in Amazfish and let it sync once.\n\n"
                        f"<small>Watch Health looked for:\n{paths}</small>")
        if self.source.error:
            status.set_description(status.get_description() + "\n\n<small>"
                                   + GLib.markup_escape_text(self.source.error)
                                   + "</small>")
        button = Gtk.Button(label="Look Again", halign=Gtk.Align.CENTER)
        button.add_css_class("pill")
        button.add_css_class("suggested-action")
        button.connect("clicked", self._on_look_again)
        status.set_child(button)
        toolbar.set_content(status)
        page.set_child(toolbar)
        return page

    def _on_look_again(self, *_):
        path = data.find_database()
        if path is None:
            self.toast("Still no Amazfish database")
            return
        from pulsus.data.source import Source
        self.source = Source(path)
        self.source.connect("changed", self._on_changed)
        self.source.connect("notify::error", self._on_error)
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
        self.toasts.add_toast(Adw.Toast(title=GLib.markup_escape_text(message)))

    # --- navigation ----------------------------------------------------

    def _day(self):
        return self.today.day if self.today is not None else date.today()

    def show_metric(self, metric_id, day=None, range_id=None):
        """Without `range_id` the page opens on the range it last showed
        (#22)."""
        if not self.source.found or metric_id not in BY_ID:
            return
        from pulsus.metric import MetricPage
        self.nav.pop_to_page(self.today)
        self.nav.push(MetricPage(self, BY_ID[metric_id], day or self._day(),
                                 range_id or self.settings.ranges.get(metric_id)))

    def show_workouts(self):
        if not self.source.found:
            return
        from pulsus.workouts import WorkoutsPage
        visible = self.nav.get_visible_page()
        if not isinstance(visible, WorkoutsPage):
            self.nav.pop_to_page(self.today)
            self.nav.push(WorkoutsPage(self))

    def show_summary(self):
        if not self.source.found:
            return
        from pulsus.summary import SummaryPage
        if not isinstance(self.nav.get_visible_page(), SummaryPage):
            self.nav.pop_to_page(self.today)
            self.nav.push(SummaryPage(self))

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
