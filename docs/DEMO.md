# Berlin demo runbook

## Application copy

HausPulse is an open-source maintenance inbox for multilingual apartment buildings. I’ll show five synthetic reports in English, German and Turkish, including an unrelated lift fault. MongoDB stores each message and counts distinct apartments. The manager checks proposed matches and prepares a German work order. In the Atlas version, multilingual vector search finds related reports across languages.

Use the Atlas sentence only after verifying live retrieval. Describe the project as planned for open-source release until published.

## Before presenting

1. Confirm the application deadline and pitch duration. Prepare one local operator window and a separate intake tab. Open **Projector** from the desk in the browser signed in as the operator. Share that tab and use 125% zoom.
2. Seed A and B. Create the water incident using F01 and wait for its anchor if using Atlas. Keep F02–F05 ready in a paused replay. Do not include F06 until questions.
3. Check the actual mode badge and test a matching query. Prepare a local replay if the network fails. Disable real outbound integrations.
4. Rehearse with the private intake tab. After the venue access and privacy checks, use **Audience intake** to create and download a QR for the active building. Approve an incident draft to make its fixed summary appear on the projector. Close audience intake after the volunteer submission.

## 90 seconds

| Time | Show | Say |
|---|---|---|
| 0–12 s | First English report | “A resident says the shower only runs cold. How many repair jobs will five messages create?” |
| 12–30 s | Submit German F02 and show its candidate | “Different language, same building. Here is the English report it resembles.” |
| 30–48 s | Confirm F02, replay and attach F03 and F04 | “The manager checks each link. Now four different homes report the same symptom.” |
| 48–61 s | Create F05 separately | “This lift complaint belongs to a different job.” |
| 61–78 s | Generate and approve German draft | “The contractor gets a clear description to investigate. The cause remains unknown. Nothing has been sent.” |
| 78–90 s | Show two cards and mode | “Five reports, two decisions. Who here manages a building and would test this workflow?” |

## Questions worth demonstrating

- “What if someone reports twice?” Add F06. Five reports still represent four homes.
- “What if the grouping is wrong?” Detach F06. The old draft is cleared.
- “What if two buildings have the same issue?” Show F07 in B with no A candidates.

If the model fails, identify the rules fallback aloud. If Atlas fails, switch to the separately seeded local setup. If both fail, use a previously recorded rehearsal and identify it as a recording.
