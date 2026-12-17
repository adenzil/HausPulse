# Acceptance and test plan

Use pytest for domain and API tests, a dedicated local replica set database hauspulse_test for integration and Playwright for browser journeys. Reject other database names in the automated test harness. Stub the provider for CI. Keep a separate opt-in Atlas smoke run against fictional records.

| Case | Action | Required observation |
|---|---|---|
| T01 HP01–02 | Empty, 4, 5, 1000 and 1001 characters, Turkish text, bad unit, expired code | Only valid scoped messages stored with Unicode intact |
| T02 HP02 | Race two identical POSTs, then reuse key with new text | One document and same receipt, changed body conflicts |
| T03 HP03 | Force provider timeout, then stop database in a disposable run | First report remains routable. Second shows retry without false success |
| T04 HP04–06 | Start F01, attach F02–04, create F05, add F06 | Two open incidents. Water has five reports from four units |
| T05 HP07 | Detach F06 then detach sole lift report | Four water units remain. Lift archived. Both reports return to queue |
| T06 HP08–09 | Generate draft, attach another report, approve old version | 409, no approved stale draft. Regenerate and approve locally |
| T07 HP09 | Resolve water then submit similar text | No resolved suggestion. Direct attach also fails |
| T08 HP10 | Use no session, expired session, wrong CSRF and building A session targeting B | No private data or state change |
| T09 HP11 | Query F07 against A-only anchors | No A result in B even when text is identical |
| T10 HP04 | Two operators route the same report to different incidents | One commit and one conflict. No orphan incident |
| T11 HP12 | Submit markup and F19, try the projector as intake-only, then sign in and approve an incident | Intake-only access fails. The projector displays only the approved category, status and aggregate counts. Detach removes the summary |
| T12 HP13 | Switch DE, EN and TR | Correct local previews and zero delivery requests |
| T13 HP07 | Detach anchor from a two-report incident while its embedding is pending | Stale write discarded, remaining report becomes anchor |
| T14 HP03 | Restart API immediately after intake | Pending work resumes without a duplicate receipt |

## Release evidence

Record commit, environment, commands, passed and failed case IDs, matching mode, observed latencies and known limitations. Run T01–T08, T10, T13 and T14 locally. Add T09 and the held-out evaluation before presenting Atlas. T11 and all audience safeguards are required for QR. Run T12 if previews ship.

`make browser` runs T11 and T12 locally in Chrome. `make audience-browser` tests HP12 from QR creation through a mobile preset submission, the operator queue and revocation, with separate loopback HTTPS origins. Before sharing QR at the venue, repeat access and privacy checks from a real phone on the actual venue network. See [the venue checks](SETUP.md#audience-qr).

Manual checks include tab order, 390 px overflow, 200% zoom, disabled submit while pending, visible offline state, screen-reader receipt and recovery from stale edits. Never call skipped checks passed.
