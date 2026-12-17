# HausPulse

**Can one maintenance team turn five messages in three languages into two clear decisions?**

HausPulse is a local maintenance inbox for a supervised Berlin buildathon demo. It stores resident reports in MongoDB. Operators compare original messages, group them into incidents and approve German work orders locally. Nothing is dispatched.

Matching uses a small set of explicit English, German and Turkish phrases. Suggestions never change the counts. Optional Atlas Vector Search and Voyage AI adapters are implemented. The local vector test uses a real search index with synthetic embeddings. Live multilingual retrieval and audience access remain unverified. Use fictional information only.

## Run locally

Install Docker with Compose, Python 3.12+, uv, Node 22.12+, npm and Make on macOS or Linux. Start Docker. From the repository root run

```sh
make bootstrap
make db-up
make seed
make dev
```

Open [the maintenance desk](http://localhost:5173/manage). Sign in with the generated `OPERATOR_PASSWORD` in the ignored `.env` file. In another terminal run `make links` to redisplay the private intake links. Open one in a separate tab. Invitations expire after 24 hours. Run `make seed` to renew expired invitations. Reloading intake clears its in-memory invitation, so reopen the original link.

## Rehearse

1. Run `make demo` in a second terminal. Press Enter for F01. In Lindenhof, select the report and create a separate **No hot water** incident. Wait for the symptom check or choose the category manually.
2. Submit F02–F04 one at a time. Compare each original to the suggestion and attach it. Create a separate lift incident for F05. The two incident cards should show four reports from four units and one report from one unit.
3. Generate and approve the German water draft. Open **Projector** from the desk to show approved summaries, or open **Resident acknowledgement preview** to switch between German, English and Turkish. F06 repeats a unit. Attaching it clears approval and leaves four distinct units. Use **Return to review** to undo. F07 goes to Hofgarten.
4. Type `q` at a replay prompt to pause. Repeating earlier steps returns their original receipts. To intentionally erase demo data stop the app with Ctrl+C, leave MongoDB up, run `make reset-demo`, type the database name, then run `make seed` and `make dev`. Use `make stop` to shut down without deleting data.

## Verify

```sh
make test
make lint
make build
make browser
make audience-browser
make latency
```

The browser and latency commands require Google Chrome. The audience rehearsal also requires OpenSSL. Tests use a dedicated local `hauspulse_test` database and clear its HausPulse collections. Run test commands sequentially. See [setup](docs/SETUP.md), [verification results](TASKS.md), [product requirements](PRD.md) and the [demo script](docs/DEMO.md).

## Audience QR

With audience HTTPS configured, select a building and choose **Audience intake → Create QR code**. Visitors scan the code, select a fictional unit and preset issue, and get a receipt. Their reports appear in the building's review queue. Codes expire in one hour, and **Close audience intake** revokes a code immediately. [Audience setup and venue checks](docs/SETUP.md#audience-qr)

## Optional vector search

Local rules remain the default. Run `make evaluate-atlas-local` with the [Atlas Local setup](docs/SETUP.md#local-vector-verification) to exercise calibration and held-out retrieval with synthetic embeddings. The operator can compare up to three scoped candidates. Every link still requires confirmation. Hosted use can incur charges and requires explicit configuration.

## Engineering map

| Question | Read |
|---|---|
| What should the coding agent preserve? | [Agent instructions](AGENTS.md) |
| What does the operator see? | [Screen designs and copy](docs/UX.md) |
| Where does logic run? | [Architecture](docs/ARCHITECTURE.md) |
| How do we store and retrieve evidence? | [MongoDB design](docs/MONGODB.md) |
| How do clients talk to the service? | [HTTP contract](docs/API.md) |
| When should a match be suggested? | [Matching and evaluation](docs/MATCHING.md) |
| What data can we show? | [Demo boundaries](docs/PRIVACY.md) |
| What proves the workflow works? | [Test plan](docs/TESTING.md) and [30 cases](docs/FIXTURES.md) |
| How does this become an open-source project? | [Contribution and release plan](CONTRIBUTING.md) |

## Working decisions

React, TypeScript, Vite, FastAPI, PyMongo Async and MongoDB. Local mode uses explicit rules. The optional Atlas path uses Voyage query and document embeddings. The HausPulse application is licensed under [Apache-2.0](LICENSE).
