# Screen specifications

Design for a 390 px phone and a 1440 × 900 laptop. Use system sans text, deep navy ink on off-white, teal primary actions and amber review states. Use visible labels and icons alongside colour. Minimum 44 px tap areas. Support keyboard navigation, visible focus, reduced motion and screen-reader status announcements.

## 1. Resident /report#invite=…

Read the fragment, clear it from the visible URL and hold the token in memory. Resolve building context. Show “Lindenhof · Simulated building” above a single-column form. Offer EN, DE and TR labels. Support message entry in any script. Limit language claims to tested examples.

| Element | Copy or behaviour |
|---|---|
| Notice | Demo only. Use fictional details. This form is not monitored for emergencies. |
| Unit | Choose a fictional unit. No initial selection |
| Message | What stopped working? Describe one issue. Live count up to 1000 |
| Submit | Report issue → Sending… → Report received |
| Success | Show short reference, “No contractor has been contacted” and “Report another issue” |
| Failure | Keep text, explain retry, restore focus to first error |

## 2. Operator /manage

After sign-in show a building switcher and mode badge. The summary strip shows unassigned reports, open incidents and last refresh time. Never combine counts across buildings.

Use three columns at desktop widths. Left 30% is the review queue, centre 40% is incident cards, right 30% is selected evidence. Below 1000 px switch to tabs with a sticky action bar. Preserve the selected row when new messages arrive. Announce new counts without stealing focus.

Selecting F02 should show original German text, suggested “No hot water”, its original English example, a match reason and buttons “Attach to this incident”, “Choose another”, “Create separate incident” and “Dismiss suggestion”. A pending row can be handled manually.

## 3. Evidence and draft

Show “4 reports · 4 units” above a timeline ordered oldest first. Each row has an accessible “Return to review” action. On edit, explain that the previous draft was cleared. Require confirmation for resolution. Display times in Europe/Berlin.

Example generated preview for the stage story, using fixture time:

> **Prüfauftrag – Lindenhof**  
> Seit dem 17.12.2026 um 10:00 Uhr liegen vier Meldungen aus vier Wohnungen über fehlendes Warmwasser vor. Die Ursache ist noch unklar. Bitte prüfen Sie die Warmwasserversorgung und teilen Sie uns den nächsten möglichen Termin mit.

Generate counts as numerals in code. Use “Anzahl der Meldungen” and “Betroffene Wohnungen laut Meldungen” to avoid singular errors. Map lift to Aufzug, heating to Heizung, leak to Wasseraustritt and other to Sonstige Störung. Label “Approve draft” and then “Approved locally · Nothing sent”.

### Optional reply previews

- DE — Wir haben Ihre Meldung erhalten. Ein Termin steht noch nicht fest.
- EN — We received your report. No appointment has been scheduled.
- TR — Bildiriminizi aldık. Henüz bir randevu planlanmadı.

## 4. Projector /present

Use an authenticated read-only layout with a 48 px headline, large counts, fixed category labels and a mode badge. Show a QR only when audience intake is enabled. Exclude raw text, operator-entered titles and unit numbers. If offline, show the last refresh and “Reconnecting”. Never silently substitute fixture data.
