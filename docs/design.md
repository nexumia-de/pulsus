---
type: Concept
title: Visual design
description: Stock libadwaita with Pulsus's pulse-red accent, the chart colours, the screens at 360 px and on the desktop, and the review checklist.
tags: [design, accent, adaptive, libadwaita]
resource: ../pulsus/style.css
generated: { by: claude-code/2.1.318, at: 2026-12-17T12:00:00Z }
---

Pulsus follows the toolkit's [visual design](../../phosh-toolkit/docs/design.md)
and [adaptive UI](../../phosh-toolkit/docs/adaptive-libadwaita.md) rules;
how data is drawn is in [visualisation](visualisation.md).

# Accent

Pulse red `#c6345a` with white text (contrast 5.2:1), set only through
`--accent-bg-color`/`--accent-fg-color` in `style.css` (plus
`@define-color` for libadwaita 1.5 hosts)
([one accent per app](../../phosh-toolkit/docs/decisions/app-accent-colours.md)).
Light and dark follow the system; Preferences → Appearance → Style
offers Follow System / Light / Dark (`phosh_toolkit.style`). The
metainfo branding colours are `#f5c2cf` (light) and `#6e1a31` (dark).

# Chart colours

Marks use the accent, `#c6345a` in light mode (5.0:1 on the light
card) and `#ef7b9b` in dark mode (5.0:1 on `#303030`), so they keep
the 3:1 that graphics need (4.1:1 and 3.9:1 on the normal-range band);
the band is the same colour at 16 %. The measured values (dots, bars)
are always drawn at full accent; the 7-day average, derived from them,
is a 1.5 px line at 70 % behind the dots (3.2:1 on the card) and named
under the chart ("Line: 7-day average.") (#24). Grid lines and axis text use the theme's foreground colour at
12 % and 60 %. Fixed data colours are allowed by the toolkit; none
carries information alone.

# Screens

| Screen | Narrow (≤ 600 sp) | Wide |
|---|---|---|
| Home | Today, Workouts, Summary in a bottom switcher bar, linked day arrows and title in the header, Go to Today above the switcher while another day is shown | switcher in the header, the day shown next to the arrows |
| Today | one column of cards below 700 sp | two columns of equal width from 700 sp (a phone in landscape too), clamped to 1100 px |
| Metric | four range buttons, 44 px high, headline, chart 220 px, number rows | clamped to 760 px |
| Summary | three groups of rows: last 7 days, streak, records | same |
| Workouts | rows by month | same |
| Workout | duration, route 240 px, heart-rate chart, zone rows, kilometre rows, numbers | clamped to 760 px |
| No database | status page with the paths searched and "Look Again" | same |

Today, Workouts and Summary are views of the home page: a bottom
`AdwViewSwitcherBar` with three targets below 600 sp, an
`AdwViewSwitcher` in the header from 600 sp
([pages](visualisation.md#pages)). Every other page is pushed onto one
`AdwNavigationView` over the home page. Own symbolic icons
for the metrics, the workouts and the Summary (a calendar with lines)
are in `data/icons/hicolor/symbolic/apps` (drawn for
Pulsus, AGPL like the app). No logos of Amazfish or the watch maker.

# Review checklist

The toolkit's checklist, and for Pulsus: no horizontal scrolling at
360 px, values never wrap inside number rows, every chart has an
accessible label, icon-only buttons (previous/next day, menu) have
tooltips and labels, gaps show as gaps. Single-sentence group
descriptions and row subtitles (Summary, Workout, Preferences) have no
trailing period ([P8](../../phosh-toolkit/docs/design.md#page-composition));
chart summaries for screen readers keep theirs.
