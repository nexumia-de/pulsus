"""Workout kinds: their names and which measure suits them. No GTK."""

# Amazfish's ActivityKind values (lib/src/activitykind.h) for the kinds
# a Zepp OS watch records most; other kinds take the name Amazfish
# stored ("Running-20261104-0730" -> "Running"). A Zepp OS watch's
# runs and rides come as Outdoor Running and Outdoor Cycling
# (ActivityKind::fromZeppOsType), the older codes from older watches.
KINDS = {
    0x10: "Running", 0x20: "Walking", 0x40: "Swimming", 0x80: "Cycling",
    0x100: "Treadmill", 0x200: "Exercise", 0x400: "Open Water Swimming",
    0x800: "Indoor Cycling", 0x1000: "Elliptical", 0x2000: "Jump Rope",
    0x4000: "Yoga", 0x10000: "Rowing Machine", 0x200000: "Strength Training",
    0x400000: "Hiking", 0x800000: "Climbing", 0x04000009: "Pilates",
    0x04000012: "Indoor Walking", 0x04000016: "Rowing",
    0x04000067: "Cross-Country Running", 0x040000b0: "Indoor Running",
    0x040000b1: "Outdoor Running", 0x040000b2: "Outdoor Walking",
    0x040000b3: "Outdoor Cycling", 0x040000d5: "Race Walking",
    0x040000e2: "Mountain Hiking", 0x040000f1: "Trekking",
    0x040000f2: "Trail Running",
}
# Kinds on foot, measured by pace (min/km): running, walking, treadmill,
# hiking and their variants.
ON_FOOT = frozenset({0x10, 0x20, 0x100, 0x400000, 0x04000012, 0x04000067,
                     0x040000b0, 0x040000b1, 0x040000b2, 0x040000d5,
                     0x040000e2, 0x040000f1, 0x040000f2})
# Kinds on a bike, measured by speed (km/h).
CYCLING = frozenset({0x80, 0x800, 0x040000b3})


def kind_name(workout):
    if workout.kind in KINDS:
        return KINDS[workout.kind]
    name = workout.name.split("-")[0].strip()
    return name or "Workout"
