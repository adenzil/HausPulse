# Demo boundaries and operational safeguards

Use only invented details. This build is unsuitable for actual maintenance or emergencies. No real addresses, identifiers, private correspondence or photographs. Show the simulation notice before input. Use local rules by default.

## Access model

- Intake links grant submission to one fictional building only. Generate random 32-byte tokens, store hashes, expire after the session and reject disabled invites. Keep tokens out of URLs sent to the server by using fragments and POST bodies.
- Require a server-side operator session for all read, routing and approval operations. Restrict sessions to explicit building IDs. Use strong random secrets and a four-hour session lifetime. Check expiry even before TTL deletion.
- Bind to loopback by default. For audience mode use HTTPS, Secure cookies, same-origin validation, CSRF checks and an explicit origin. Keep docs, debug output and management access private. Do not expose a developer server or database publicly.
- Limit intake to five requests per minute per source and 60 per minute per invitation as starting values. Account for venue Wi-Fi sharing an address. Prefer preset synthetic choices if public input cannot be moderated. Add an immediate intake-off switch.
- Render text as plain escaped content. Never execute instructions inside messages. The projector must use an allowlist of fixed fields. Do not display unreviewed content or invitation-bearing URLs in logs.

## Data handling

Before enabling hosted processing, tell participants which text leaves the app and who processes it. Prefer preset messages. If provider disclosure or screening is unavailable, disable hosted processing for audience input. Scrubbing can miss private details. Keep synthetic fixtures separate from audience submissions.

After the event disable invitations, invalidate sessions, clear demo records using the guarded script, remove exported datasets and rotate temporary credentials. Check hosted provider retention separately. Avoid sending any email or external work order.

## Before an actual pilot

Agree on responsibility for emergencies and service hours. Review access controls, retention, deletion, regional hosting, processors, staff accountability and restore procedures with the pilot organisation. Obtain appropriate privacy and legal review before handling real resident data. This document makes no compliance claim.
