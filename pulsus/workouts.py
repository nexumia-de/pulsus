"""Workouts: their kinds and numbers, and the list grouped by month
(docs/visualisation.md#pages). One workout's page is pulsus/workout/."""
from gi.repository import Adw, GLib, Gtk

from pulsus import insight, text
from pulsus.kinds import CYCLING, kind_name

ICONS = dict.fromkeys(CYCLING, "pulsus-cycling-symbolic")

# Shown first, in this order: key, title, how. A ride shows its speed
# in place of the pace (numbers()).
NUMBERS = (
    ("distanceMeters", "Distance", lambda v: f"{v / 1000:.2f} km"),
    ("paceAvg", "Average pace", text.pace),
    ("averageHR", "Average heart rate", lambda v: f"{v:.0f} bpm"),
    ("maxHR", "Highest heart rate", lambda v: f"{v:.0f} bpm"),
    ("caloriesBurnt", "Energy", lambda v: f"{v:.0f} kcal"),
    ("steps", "Steps", lambda v: text.number(v)),
    ("stepsAvgCadence", "Average cadence", lambda v: f"{v:.0f} steps/min"),
    ("elevationGain", "Climbed", lambda v: f"{v:.0f} m"),
    ("aerobicTrainingEffect", "Aerobic training effect", lambda v: f"{v:.1f}"),
    ("maximumOxygenUptake", "VO₂ max (watch)", lambda v: f"{v:.0f} ml/kg/min"),
)



def numbers(workout):
    """The watch's numbers as (title, text). Amazfish stores a pace for
    rides as well, but a ride is measured by its speed (km/h)."""
    found = []
    for key, title, how in NUMBERS:
        value = workout.number(key)
        if key == "paceAvg" and workout.kind in CYCLING:
            value, title, how = insight.speed(workout), "Average speed", text.speed
        if value:
            found.append((title, how(value)))
    return found


# Amazfish fetches workouts only from its Sports page, one per tap
# (docs/amazfish-data.md#workouts); its hourly sync does not.
NO_WORKOUTS = ("Amazfish downloads workouts only when asked. In Amazfish, open "
               "Sports and choose Download Next Activity, once for every "
               "workout on the watch. They show here right after.")


def summary(workout):
    parts = [text.clock(workout.start), text.duration(workout.duration)]
    distance = workout.number("distanceMeters")
    if distance:
        parts.append(f"{distance / 1000:.2f} km")
    return " · ".join(parts)


class WorkoutsPage(Adw.NavigationPage):
    def __init__(self, window):
        super().__init__(title="Workouts", tag="workouts")
        self.window = window
        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(Adw.HeaderBar())
        self.page = Adw.PreferencesPage()
        toolbar.set_content(self.page)
        self.set_child(toolbar)
        self.groups = []
        self.refresh()

    def refresh(self):
        for group in self.groups:
            self.page.remove(group)
        self.groups = []
        store = self.window.source.store
        workouts = store.workouts() if store else []
        if not workouts:
            group = Adw.PreferencesGroup()
            group.add(Adw.StatusPage(icon_name="pulsus-workout-symbolic",
                                     title="No Workouts",
                                     description=NO_WORKOUTS))
            self.page.add(group)
            self.groups.append(group)
            return
        group = None
        month = None
        for w in workouts:
            if (w.start.year, w.start.month) != month:
                month = (w.start.year, w.start.month)
                group = Adw.PreferencesGroup(title=f"{w.start:%B %Y}")
                self.page.add(group)
                self.groups.append(group)
            row = Adw.ActionRow(
                title=GLib.markup_escape_text(
                    f"{kind_name(w)}, {text.day(w.start.date())}"),
                subtitle=GLib.markup_escape_text(summary(w)), activatable=True)
            row.add_prefix(Gtk.Image(icon_name=ICONS.get(w.kind, "pulsus-workout-symbolic")))
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            row.connect("activated", lambda r, wid=w.id: self.window.show_workout(wid))
            group.add(row)
