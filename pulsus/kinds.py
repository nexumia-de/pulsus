"""Workout kinds: their names and which measure suits them. No GTK."""

# Amazfish's ActivityKind values (lib/src/activitykind.h) for the kinds
# a Zepp OS watch records most; other kinds take the name Amazfish
# stored ("Running-20261104-0730" -> "Running").
KINDS = {
    0x10: "Running", 0x20: "Walking", 0x40: "Swimming", 0x80: "Cycling",
    0x100: "Treadmill", 0x200: "Exercise", 0x400: "Open Water Swimming",
    0x800: "Indoor Cycling", 0x1000: "Elliptical", 0x2000: "Jump Rope",
    0x4000: "Yoga", 0x10000: "Rowing Machine", 0x200000: "Strength Training",
    0x400000: "Hiking", 0x800000: "Climbing", 0x04000009: "Pilates",
    0x04000012: "Indoor Walking", 0x04000016: "Rowing",
}
# Kinds on foot, measured by pace (min/km): running, walking, treadmill,
# hiking, indoor walking.
ON_FOOT = frozenset({0x10, 0x20, 0x100, 0x400000, 0x04000012})
# Kinds on a bike, measured by speed (km/h).
CYCLING = frozenset({0x80, 0x800})


def kind_name(workout):
    if workout.kind in KINDS:
        return KINDS[workout.kind]
    name = workout.name.split("-")[0].strip()
    return name or "Workout"
