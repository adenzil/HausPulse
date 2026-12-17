# Implementation backlog

Work top to bottom. Check a box only after running the associated verification. The time budget below assumes a working local scaffold before the event. If starting from zero, prioritise M0–M2.

## M0 — Repository and persistence

- [x] Create the structure in docs/ARCHITECTURE.md, lock dependencies and implement the local setup targets in docs/SETUP.md.
- [x] Bootstrap a replica set, initialise indexes and seed buildings. Import the 30 rows in docs/FIXTURES.md into a test harness separate from live data.
- [x] Add health, operator session, CSRF and scope checks. Verify invalid invites and unauthorised reads fail.
- [x] Run bootstrap twice and verify no duplicate buildings or lost secrets.

## M1 — Intake to inbox

- [x] Implement HP01–HP03 and HP10 with the HTTP contract. Persist pending reports before matching.
- [x] Build mobile submission, receipt, retry and an operator list polling every two seconds.
- [x] Submit F02, retry the same key, restart services and confirm one visible report. Verify changed payload returns 409.

## M2 — Review and correction

- [x] Implement rules, pending loop and manual selection. Display mode and original evidence.
- [x] Implement create, attach, dismiss and detach with transaction tests. Derive counts via aggregation.
- [x] Replay F01–F06. Verify the fifth water report adds no new unit. Verify B isolation and conflicting operator edits.

## M3 — Complete the local demo

- [x] Implement German templates, approval, invalidation and resolution. Finish HP01–HP10.
- [x] Add pauseable replay and guarded reset. Test with the network disabled.
- [x] Run the local release gate in docs/TESTING.md. Record results and update README with working commands.

## Local verification · 16 December 2026

Working tree before the first Git commit. Tested on macOS arm64 with Python 3.12.13, Node 26.14, Chrome and Docker MongoDB 8.0.12 as rs0. Rules mode only. No external publication, dispatch or paid calls.

| Stage | Files and evidence | Manual check |
|---|---|---|
| M0 | Makefile, infra/compose.yaml, scripts/bootstrap.py, primary.py, seed.py, app/storage and routes/access. 3 tests passed. Repeated bootstrap and seed preserved the file digests and two buildings. | Follow README setup. Check /api/v1/health and sign in. |
| M1 | routes/reports.py, src/features/Intake.tsx, main.tsx, generated API schema. 6 tests passed. Concurrent F02 requests gave 201 and 200 with identical receipts. Changed payload returned 409. Chrome verified a single report after API restart. | Use make links, submit a fictional German report, then reload the desk. |
| M2 | matching/rules.py, storage/incidents.py, routes/incidents.py and Desk.tsx. 10 tests passed. F01–F06 yielded two incidents and five water reports from four units. F07 isolated. Browser verified create, attach and detach. | Repeat the README rehearsal. Return the only lift report to review to archive that incident. |
| M3 | domain/draft.py, incident routes, Desk.tsx, scripts/demo.py, reset.py, browser.py and latency.py. Final suite passed 20 tests. Replaying a paused sequence twice through F01 stored seven records for F01–F07. Reset on a disposable replica set cleared only demo collections. | Generate and approve the German draft, attach F06, check the cleared draft, regenerate and resolve. |

- Passed local cases T01–T08, T10, T13 and T14. T03 used a stubbed timeout plus a disposable MongoDB shutdown during Chrome intake. Readiness returned 503, text stayed editable, Retry appeared and no receipt was shown. T13 simulated a late anchor write after detachment. No live embedding call was made.
- Ran make test, make lint and make build. Vite emitted nonfatal Lucide client directive warnings. Repeated pytest and the built app Chrome journey under a macOS sandbox denying non-loopback outbound IP connections. Chrome covered sign-in via keyboard focus, 390 px intake and desk, 720 px reflow, 1440 px desktop, approval, correction and resolution. A separate make stop, make db-up, make seed and make dev cycle preserved F01 in the actual demo database.
- scripts/latency.py under the same network restriction measured 12.7 ms p95 over 50 warm HTTP submissions and 2.325 s maximum submission-to-visible time across 20 Chrome checks. These figures describe this local run only.
- Untested manually with a screen reader or real browser zoom at 200%. No human usability study. T09 Atlas retrieval, T11 projector and T12 replies are outside the local gate. No production or public access claim.

## M4 — Buildathon enhancements

- [x] Implement the Voyage REST adapter with query/document inputs, cache, screening, bounded retries and validation. Verified through simulated HTTP responses.
- [x] Implement scoped Atlas Vector Search and version-guarded anchor maintenance. Verify the real index locally with synthetic vectors, including foreign and resolved exclusions.
- [x] Preserve visible rules fallback and manual comparison. Confirm that no uncalibrated semantic candidate is preselected.
- [x] Record the [rules baseline and local vector verification](docs/EVALUATION.md).
- [x] Add an Atlas calibration and held-out evaluation runner. Exercise it with fixture-derived vectors on Atlas Local.
- [ ] Calibrate with actual Voyage responses, run held-out Atlas evaluation and record one real cross-language vector match. Deferred in favour of local synthetic evaluation.
- [x] Add projector and optional replies. Verify operator and intake permission boundaries locally and keep two-tab rehearsal available.
- [x] Implement audience-only HTTPS intake, the QR lifecycle, preset reports and rate limits. Verify the flow locally.
- [ ] Verify audience access and privacy at the venue before enabling QR.
- [x] Verify the archive-independent clean clone and retain the existing contribution instructions.
- [x] Add the Apache-2.0 application license.

### M4 verification · 16 December 2026

- Changed apps/api/app/matching, API routes, worker startup, generated web types, intake and review UI, infra/incident_v1.json, scripts and configuration. See docs/SETUP.md for the two local paths.
- make test passed all 36 tests. make lint and make build passed. The build retained the existing Lucide directive warnings. Repeated pytest, both Chrome journeys and scripts/vector_smoke.py with non-loopback outbound IP connections blocked for the test processes.
- make vector-smoke passed on disposable Atlas Local. T09 scope isolation passed locally with synthetic vectors. The Chrome vector test observed the rules fallback, waited for indexing, compared evidence and required explicit selection before attaching. The ordinary rules browser journey also passed.
- make evaluate measured eight correct and zero wrong suggestions on 16 development cases. All ten held-out cases abstained. No live model results or threshold tuning. The next matching task is the authorised real cross-language evaluation.
- To reproduce, follow the Atlas Local commands in docs/SETUP.md and run make vector-browser. For the usual demo, keep rules mode and use make demo. No hosted resources were provisioned.

### M4 verification · 17 December 2026

- Projector and acknowledgement changes are in the incident route, generated OpenAPI types, desk and presentation components, and browser suite. `make test` passed 40 tests on the MongoDB replica set. `make lint`, `make build`, `make browser` and `make vector-browser` passed on macOS with Chrome. Vite retained the Lucide directive warnings. T11 verified fixed summaries, rejection of intake-only reads and writes, and removal on approval invalidation. T12 verified all three languages with zero write requests.
- `make evaluate` reproduced the rules baseline. `make evaluate-atlas-local` used fixture-derived vectors, exercised threshold selection and the held-out gate, and removed all run-scoped anchors. Venue audience checks remain pending. Live Voyage evaluation was deferred at the user's direction.
- Tested a fresh `git clone --no-local` of a temporary snapshot with no local configuration, dependencies or hosted credentials. `make bootstrap`, `make db-up`, `make seed`, `make lint`, `make build` and `make dev` passed. The checkout served the desk, intake and projector, and an intake request returned 201 with a persisted document in an isolated database. npm reported an optional fsevents install-script warning.
- To rehearse, approve a draft in the desk, switch the resident acknowledgement through DE, EN and TR, and open **Projector**. Return a report to review and confirm the summary disappears. The next release check is venue audience access and privacy before QR.

### Audience QR verification · 17 December 2026

- Added the audience issue and revoke routes, separate public intake surface, rate limits, preset mobile intake, operator controls and the reference Caddy configuration. OpenAPI types and the Python lockfile include the new endpoints and QR generator.
- `make test` passed 47 tests against local MongoDB. `make lint`, `make build`, `make browser` and `make audience-browser` passed. Chrome covered separate HTTPS origins, a 390 px preset submission and receipt, private route denial, queue arrival, and rejection after revoking and rescanning the same link. A native barcode decoder read the QR from the rendered image, and Caddy 2.10.2 validated the proxy configuration. The build retained the Lucide directive warnings.
- For a venue rehearsal, configure the [audience HTTPS origin](docs/SETUP.md#audience-qr), select a building and open **Audience intake**. Scan from a phone on that network and verify its scope before sharing the code. No venue hostname, public access or hosted Voyage run was used in local verification.

## Suggested 180-minute event budget

| Minutes | Deliverable if M0–M1 already work |
|---|---|
| 0–45 | Confirm two linked reports with a distinct-unit count |
| 45–75 | Finish undo, German draft and approval |
| 75–125 | Test preconfigured vector retrieval and fallback |
| 125–150 | Improve presentation and run negative cases |
| 150–180 | Freeze features, rehearse and submit demo if still open |

Check demo submission timing with organisers at arrival. If behind, cut public QR and optional replies first. Preserve human review and the second, unrelated incident.
