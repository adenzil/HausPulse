# Contributing to HausPulse

Start with the local path in docs/SETUP.md. Pick one unchecked task or a reproducible issue. Keep pull requests small enough to verify one behaviour. Include the problem, affected requirement IDs, test output and screenshots for UI changes.

## Good first contributions

- Add a synthetic paraphrase and a confusing negative example in the same language.
- Improve keyboard navigation in the review queue.
- Add a failure test for stale evidence or a provider outage.

Keep held-out evaluation cases separate from training examples. Never include a real tenant message, address, provider key or database dump. Report sensitive issues privately to the maintainer using the repository’s private reporting channel once enabled. Do not put credentials in public issues.

## Maintainer release checklist

- [ ] Confirm project name and application license. Proposed default is Apache-2.0. Add the complete [official license](https://www.apache.org/licenses/LICENSE-2.0.txt) at LICENSE and review third-party notices.
- [ ] Replace planning claims in README with verified features, install commands, synthetic screenshots and known limitations.
- [ ] Test a fresh clone without hosted keys. Document optional services and possible charges.
- [ ] Run tests, lint, production build and a secret scan. Review history before publishing.
- [ ] Configure private security reporting, issue templates and CI. Tag the first working release v0.1.0 after approval.
