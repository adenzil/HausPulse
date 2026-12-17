# Instructions for coding agents

Read PRD.md and TASKS.md first. Use docs/API.md for HTTP shapes, docs/MONGODB.md for storage and docs/MATCHING.md for ranking. Keep these contracts aligned in the same change. The product requirements govern user behaviour. Document any necessary departures.

## Workflow

- Inspect the repository and existing changes before editing. Work in small, runnable increments. Preserve unrelated work and keep this pack at the project root.
- Start with M0. Implement the smallest end-to-end slice before adding hosted services. Use local MongoDB for integration tests. Never substitute an in-memory implementation for the persistence acceptance test.
- Use Python 3.12+, typed FastAPI models, PyMongo Async, React and strict TypeScript. Generate the frontend API types from OpenAPI. Keep routing, domain logic, database access and providers separate.
- Keep the proposed Make targets stable. Commit dependency lockfiles when implementing. Update setup commands if you change the workflow.
- Every behaviour change needs a positive and a negative test. Run relevant checks. Report commands, actual results and anything skipped. Mark only verified boxes in TASKS.md.
- Use synthetic fixtures only. Do not commit keys, local environment files or logs. Do not publish, provision paid resources or send communications without explicit direction.
- Never trust a client-supplied building scope, candidate ID, count, draft revision or model output. Enforce scope and revisions at write time. Keep provider calls outside database transactions.
- An intake receipt means the report is durable. A suggestion is never an assignment. A draft is never a dispatch. Show fallback mode visibly.
- Prefer the rules fallback to an invented model score. Keep a single app process for the demo. Avoid adding queues, autonomous agents or extra services unless the task requires them.
- Deliver each milestone with the changed files, test evidence, a manual verification path and the next unchecked task.
