"""The root page: Today, Workouts and Summary as peer views of one
AdwViewStack, switched from a bar at the bottom on a phone and from the
header when wide (#23, docs/visualisation.md#pages). Pages opened from a
view are pushed onto the window's navigation view on top of this one."""
from gi.repository import Adw, Gtk

from pulsus.summary import SummaryView
from pulsus.today import TodayView
from pulsus.workouts import WorkoutsView

# Below this the switcher moves from the header to a bar at the bottom,
# in thumb reach (toolkit adaptive rule 10).
NARROW = "max-width: 600sp"


class HomePage(Adw.NavigationPage):
    def __init__(self, window):
        super().__init__(title="Today", tag="home")
        self.window = window
        self.today = TodayView(window)
        self.workouts = WorkoutsView(window)
        self.summary = SummaryView(window)
        # Workouts and Summary read the whole history: filled when shown,
        # and again on the next showing after a change.
        self._stale = {self.workouts, self.summary}

        self.stack = Adw.ViewStack()
        for name, title, icon, view in (
                ("today", "Today", "view-grid-symbolic", self.today),
                ("workouts", "Workouts", "pulsus-workout-symbolic", self.workouts),
                ("summary", "Summary", "pulsus-summary-symbolic", self.summary)):
            self.stack.add_titled_with_icon(view, name, title, icon)

        header = Adw.HeaderBar()
        self.day_controls = Gtk.Box(spacing=6)
        # Linked, so ‹ reads as a date control and not as Back (#22).
        days = Gtk.Box()
        days.add_css_class("linked")
        days.append(self.today.previous)
        days.append(self.today.next)
        self.day_controls.append(days)
        # Wide, the switcher takes the title's place: the day shown
        # stays next to its arrows.
        self.wide_day = Adw.WindowTitle(visible=False)
        self.today.title.bind_property("title", self.wide_day, "title", 2)
        self.today.title.bind_property("subtitle", self.wide_day, "subtitle", 2)
        self.day_controls.append(self.wide_day)
        header.pack_start(self.day_controls)
        self.titles = Gtk.Stack()
        self.titles.add_named(self.today.title, "today")
        self.titles.add_named(Adw.WindowTitle(title="Workouts"), "workouts")
        self.titles.add_named(Adw.WindowTitle(title="Summary"), "summary")
        self.switcher = Adw.ViewSwitcher(stack=self.stack,
                                         policy=Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(self.switcher)
        menu = Gtk.MenuButton(icon_name="open-menu-symbolic", tooltip_text="Main Menu",
                              primary=True, menu_model=window.menu_model())
        menu.update_property([Gtk.AccessibleProperty.LABEL], ["Main Menu"])
        header.pack_end(menu)
        self.header = header

        toolbar = Adw.ToolbarView(content=self.stack)
        toolbar.add_top_bar(header)
        toolbar.add_top_bar(self.today.banner)
        # Above the switcher: "Go to Today" while Today shows another day.
        toolbar.add_bottom_bar(self.today.to_today_bar)
        self.bar = Adw.ViewSwitcherBar(stack=self.stack)
        toolbar.add_bottom_bar(self.bar)
        content = Adw.BreakpointBin(width_request=360, height_request=294, child=toolbar)
        narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse(NARROW))
        narrow.add_setters([header, self.bar], ["title-widget", "reveal"],
                           [self.titles, True])
        narrow.connect("apply", lambda *_: self._update_header())
        narrow.connect("unapply", lambda *_: self._update_header())
        content.add_breakpoint(narrow)
        self.set_child(content)
        self.stack.connect("notify::visible-child", self._on_view)
        self._update_header()

    @property
    def view(self):
        return self.stack.get_visible_child_name()

    def show(self, name):
        self.stack.set_visible_child_name(name)

    def _on_view(self, *_):
        view = self.stack.get_visible_child()
        if view in self._stale:
            self._stale.discard(view)
            view.refresh()
        self._update_header()

    def _update_header(self):
        name = self.view
        self.titles.set_visible_child_name(name)
        self.set_title(self.titles.get_visible_child().get_title())
        self.day_controls.set_visible(name == "today")
        self.today.to_today_bar.set_visible(name == "today")
        self.wide_day.set_visible(not self.bar.get_reveal())

    def refresh(self):
        """A new snapshot or new settings: Today now, the others when shown."""
        self.today.refresh()
        self._stale = {self.workouts, self.summary}
        self._on_view()
