---
type: Concept
title: How Pulsus shows the data
description: The rules for Pulsus's charts and texts, what other fitness apps taught us, and how each page applies them.
tags: [design, visualisation, charts, baseline, accessibility]
resource: ../pulsus/charts.py
generated: { by: claude-code/2.1.318, at: 2026-11-04T19:30:00Z }
---

# What other apps taught us

From a look at Gadgetbridge's charts (its source) and at well-known
commercial apps (from general knowledge, not checked against their
current versions), on 2026-11-04 at the owner's request:

| App | Idea Pulsus takes |
|---|---|
| Gadgetbridge | Per metric a day view and a period view; a dashboard of small cards; step streaks; HRV against a baseline |
| Apple Health | The same ranges everywhere (day, week, month, year); trends said in a sentence; one colour per meaning |
| Garmin Connect | The user's own normal range as a band, the value placed in it instead of a population norm |
| Fitbit, Oura | Sleep as a timeline of the night; a learning phase until the baseline exists; scores always with their factors |
| Strava | A workout page with its numbers and the heart rate during it |
| Zepp | Counter-example: every metric a separate deep page, hard to find |

# Rules

1. **One measure per chart**, never two y axes. Bars for amounts that
   add up (steps, sleep, PAI), dots with a 7-day average line for levels
   (heart rate, stress, HRV, SpO₂, temperature). Bars start at zero.
   The axis does not zoom into noise (#24): each measure has a minimum
   span centred on the data (`Metric.span`: resting heart rate, stress
   and HRV 20, SpO₂ 10 % and never above 100 %, skin temperature
   2 °C, steps 1,000, so a day without steps is 0–1,000), and its ticks
   have no more decimals than its values (`stats.nice_ticks(digits=)`:
   whole numbers for steps, bpm, %, stress, PAI). x labels too close to
   each other are thinned to every second (or third) one.
2. **Your own normal range**: the 10th to 90th percentile of the 30
   days before the day shown (`stats.baseline`), drawn as a band; not
   shown before 14 days of data, and the page says so.
3. **Trends in words, without judgement**: the last 7 complete days
   against the 4 weeks before; under 5 % change is "about the same"
   (`stats.split`, `stats.trend_sentence`, the same rule on every page
   and in the Summary). No "good" or "bad", no medical advice.
   A day that has not ended yet is not complete (`stats.last_complete_day`):
   it holds only part of its steps and would pull averages down every
   morning (#21). A night (sleep, keyed by the morning's date) is
   complete at noon, when its [window](amazfish-data.md#sleep) ends
   (`Metric.ends`).
4. **Gaps stay gaps**: no line across missing minutes or days; missing
   values are "–" or "No data", never 0. A day without steps has no
   busiest hour ("–", #25).
5. **Estimates say so**: resting heart rate and sleep are derived by
   Pulsus ([Amazfish's data](amazfish-data.md)); each page explains how
   in "How It Is Measured".
6. **Numbers are written out**: headline, lowest/average/highest rows,
   the value under the finger (tap), and an accessible label with a
   summary for every chart. Colour is never the only carrier. A number
   says what it counts ("3 workouts, 1 h 46 min") and carries its unit
   once: sleep's "8 h 16 min" has no extra "h" (`Metric.unit` is empty,
   #25).
7. **No invented scores**: Pulsus shows what the watch measured and
   simple statistics of it. PAI is the watch's own score.
8. **Swipe back everywhere**; the chart takes taps only, so horizontal
   swipes stay with the navigation view.

# Pages

Today, Workouts and Summary are peer views of the home page
(`pulsus/home.py`, #23): an `AdwViewStack` with an
`AdwViewSwitcherBar` at the bottom below 600 sp, in thumb reach, and an
`AdwViewSwitcher` in the header from 600 sp. Before, Workouts and
Summary were the last two cards of Today (about four screens down at
360×720) or two entries of the main menu between Preferences and About.
The header keeps the title (the view, or the day shown on Today), the
day arrows (on Today only; wide, the day shown stands next to them,
because the switcher takes the title's place) and the menu. Ctrl+W
shows Workouts. Every other page is pushed over the home page, so back
returns to the view it was opened from. Workouts and Summary read the
whole history and are filled when first shown and again after a new
snapshot or new settings.

- **Today**: one card per metric with data in the last 5 weeks: value,
  context line (goal, normal range, times), 7-day sparkline with its
  first weekday on the left and the day shown ("Today", or its weekday)
  on the right, so an empty last slot reads as "nothing yet" (#27); a
  card for the last workout and a Summary card with its own icon, kept as
  previews that switch to their views. Each
  card is as tall as its content (no homogeneous flow box, #27), at every
  width: a breakpoint sets one or two columns and each card asks for its
  column's full width, because `GtkFlowBox` measures a row's height at
  the cards' natural width (#58). The header's ‹ › are one linked pair, so the ‹ does
  not read as Back; while another day is shown, a bar above the switcher
  offers **Go to Today**, in thumb reach. A third Today button in the
  header did not fit at 360 px (toolkit adaptive rules 5 and 10). The
  title of a day before yesterday is "6 Dec", its weekday the subtitle
  (#22). Showing today, the
  page moves on to the new day after midnight (on the next snapshot,
  when the window comes back to the front, or within a minute while it
  stays open); a day picked with ‹ stays (#32). At the bottom when
  Amazfish last stored data. After 24 h without new data a banner names
  the newest day with data ("Newest data from Amazfish: Sat 5 Dec. Open
  Amazfish to sync the watch.") with a button **Show 5 Dec** that jumps
  there, hidden while that day is shown; a screen of "–" for today
  looked as if the data were lost (#26). When old data (or the first
  data) gets newer while the app is open, a toast says "New data from
  Amazfish", once for a sync that Amazfish writes in several parts
  (each part makes a snapshot); a sync while the data is fresh stays
  silent. If the button led to the day shown, Today moves on to the
  new newest day (today,
  following the clock again); a day picked with ‹ › stays. There is no
  button that opens Amazfish ([permissions](dependencies.md#permissions)).
  When Watch Health could not copy Amazfish's newest data, a banner
  with the reason and Try Again comes instead
  ([reading safely](amazfish-data.md#reading-safely)); `pulsus/newest.py`
  decides which.
- **Metric**: Day / Week / Month / Year, four 44 px buttons on every
  page; where there is no day view (PAI) Day stays as an insensitive
  slot with a tooltip, so Week does not move (#27); the year shows 52
  weekly averages. Headline, trend sentence, chart with the hint "Tap
  or click the chart to see a value." (also a click on the desktop,
  #27), numbers, normal range, "How It Is Measured". Week, Month and Year use
  complete days only: while the day shown is not over they end the day
  before (for sleep: until noon),
  and the caption names the days used ("Average per day, 28 Nov –
  4 Dec"). Week and Month keep today as one more, lighter bar (or dot)
  at the end whose tapped value says "Today, so far: …"; it is in no
  number, trend or normal range (#21). Day views: steps per
  hour, heart rate as 5-minute averages, sleep as a timeline, single
  readings as dots. A bottom bar `‹  29 Nov – 5 Dec  ›` steps one
  period of the chosen range (`metric/span.py`): ‹ shows the days just
  before the ones shown, so periods never overlap, › comes back and
  ends on the newest period; the label names the days the numbers use
  (the year when it is not this year) and jumps back to the newest
  period. A week, month or year that holds the newest complete days
  (opened on yesterday) is the newest period (`span.anchor`), and a page
  at the newest period moves on with the clock after midnight, as Today
  does (#32). › is insensitive at the newest period and the label takes no
  taps there (not dimmed: it names the days), ‹ is insensitive once
  the period before would end before the first day Amazfish stored.
  Taps only, so swipes stay with the navigation view (rule 8). An
  earlier period's trend names its days ("7 days to 27 Nov: …").
  Sleep, Steps and Resting Heart Rate open on Day for the day Today
  shows (what their card shows), the others on Week; after that each
  page opens on the range it last showed (`Settings.ranges`) (#22).
- **Summary** (`insight.py`, `summary.py`): a view of the home
  page, also opened from its card on Today. *Last 7 Days*: steps, sleep, resting heart rate
  and workouts of the seven complete days (for sleep, nights: last
  night from noon on) against the
  four weeks before, in the words of rule 3 ("about the same" under
  5 %, "more/fewer", "higher/lower", never good or bad; no comparison
  before 14 earlier days with data: then the line says over how many
  days, for workouts too, "Over 4 days.", #25). Workouts: "3 workouts,
  1 h 46 min" and how many a week there were in the four weeks before,
  counted from Amazfish's first day with data. *Step Goal Streak*: days in a row at the
  step goal; today counts once it reached the goal and does not break
  the streak before; a day without data breaks it; the longest streak
  with its last day. *Records*: most steps in a day, longest workout
  (of any kind), then for each kind of workout, the kind done most often
  first, its own longest distance and, from workouts of 1 km and more,
  the fastest average pace for kinds on foot (running, walking,
  treadmill, hiking and their variants, such as a Zepp OS watch's
  Outdoor Running) or the highest average speed in km/h for cycling
  (also Indoor and Outdoor Cycling); the kind is in the title ("Running: Longest
  Distance"), because a ride is always longer and faster than a run
  (#35). Each record has its date; a workout record opens the workout, Most
  Steps in a Day opens Steps ▸ Day of that date (back returns to the
  Summary, #25). The Today
  card shows the current streak and reads back only as far as the
  streak reaches; its sentence reads "Last 7 days: 10,678 steps a day,
  about the same as in the 4 weeks before." (#25).
- **Workouts**: a view of the home page; by month.
- **Workout**: duration and times; the route from the GPS track, to
  scale, north up, start as a dot and end as an open square (so a dot
  inside a square on a round course), one label "Start and end" when
  they are less than 30 px apart, a scale bar, no
  map ([decision](decisions/route-without-map.md)), a jump of more than
  500 m breaks the line; the heart rate during it (from the minute
  rows); minutes in five heart-rate zones as rows with a bar, limits in
  percent and bpm, the maximum heart rate named with its source ("Time
  in each zone, as a share of your maximum heart rate: 168 bpm,
  estimated from your highest reading. You can set your own in
  Preferences.", #27); the
  time of each kilometre from the track, pauses included; the watch's
  numbers. A ride (cycling, Indoor and Outdoor Cycling) shows its
  average speed in km/h where kinds on foot show the average pace in
  min/km, also for the last part of a kilometre.

# Not yet

Sleep stages: Amazfish does not store them
([decision](decisions/amazfish-gaps.md)).
