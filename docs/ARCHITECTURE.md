# Architecture and decisions

Build one React app and one FastAPI service. In development Vite proxies /api to the backend. Serve the built assets and API from one origin for rehearsal. Use one API worker, one MongoDB replica set and an optional embeddings provider. A replica set lets local and hosted paths use the same multi-document transactions.

~~~mermaid
sequenceDiagram
    participant R as Resident
    participant A as FastAPI
    participant M as MongoDB
    participant V as Voyage
    participant O as Operator
    R->>A: Report and retry key
    A->>M: Insert pending report
    M-->>A: Acknowledged
    A-->>R: Receipt
    O->>A: Poll review queue
    A-->>O: Pending report
    opt Atlas mode
        A->>V: Scrubbed symptom text
        V-->>A: Vector
        A->>M: Search open incidents in building
    end
    A->>M: Store hints if still unassigned
    O->>A: Confirm link and versions
    A->>M: Transaction updates report and incident
    A-->>O: Fresh counts and revision
~~~

## Proposed repository

| Path | Responsibility |
|---|---|
| apps/api/app/main.py | Lifecycle, configuration, request IDs, exception mapping |
| apps/api/app/routes/ | Intake, operator, health, explicit response DTOs |
| apps/api/app/domain/ | State transitions, allowed categories, deterministic draft rendering |
| apps/api/app/storage/ | Index bootstrap, scoped repositories, transactions |
| apps/api/app/matching/ | Rule engine, Voyage adapter, retrieval, queue loop |
| apps/api/tests/ | Unit, integration and failure tests |
| apps/web/src/features/ | intake, review, incident, presentation |
| apps/web/src/api/ | Generated types and request wrapper |
| scripts/ | Rehearsal, fixture import, evaluation, safe reset |
| infra/ | Compose, replica initialisation and Atlas index JSON |

## Consistency decisions

1. Insert the report with a unique request key before replying. The database is the durable queue. Poll pending reports oldest first every second. In the single-process demo allow one background loop with bounded provider concurrency. A restart can pick up an unfinished pending record.
2. Store results only if the report version and unassigned state still match. A match update does not increment the human edit version. On provider timeout finish in rules mode. No infinite retries.
3. On create or attach, update the report link and incident version together in a transaction. Derive counts from reports. On detach clear hints, requeue, update the incident, remove its draft and archive if empty. Keep original titles as reviewed labels. Recompute the search anchor if its source was detached.
4. Use conditional writes on expected versions even inside transactions. A stale action returns 409 and fresh UI options. Never retry a domain conflict as success. Retry transient transaction failures via the driver with bounded request time.
5. The client polls every two seconds with one in-flight request per resource. Keep selection stable by ID. Refresh immediately after mutations. Later, use Change Streams to invalidate views through SSE, retaining snapshot refresh on reconnect.

## Operational signals

Structured log fields are request ID, route name, status, duration, matching mode, candidate count and fallback reason code. Keep message content, unit codes, invitations and credentials out of logs. Track pending age, provider timeouts and conflicts. A failed embedding service degrades matching. A failed database makes readiness fail.

## Why this scope

A small fixed vocabulary makes an offline demo inspectable. Multilingual retrieval can surface synonyms outside those rules. A deterministic template prevents the work order from inventing facts. Measure improvements before adding a generative model.
