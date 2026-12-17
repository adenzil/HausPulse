# Contributing to HausPulse

Start with the local path in docs/SETUP.md. Pick one unchecked task or a reproducible issue. Keep pull requests small enough to verify one behaviour. Include the problem, affected requirement IDs, test output and screenshots for UI changes.

## Good first contributions

- Add a synthetic paraphrase and a confusing negative example in the same language.
- Improve keyboard navigation in the review queue.
- Add a failure test for stale evidence or a provider outage.

Keep held-out evaluation cases separate from training examples. Never include a real tenant message, address, provider key or database dump. Report sensitive issues privately to the maintainer using the repository’s private reporting channel once enabled. Do not put credentials in public issues.

## Maintainer release checklist

- [x] Add the [Apache-2.0 application license](LICENSE).
- [ ] Review third-party notices for the release bundle.
- [ ] Replace planning claims in README with verified features, install commands, synthetic screenshots and known limitations.
- [x] Test a fresh clone without hosted keys. See [local setup and optional services](docs/SETUP.md).
- [ ] Run tests, lint, production build and a secret scan. Review history before publishing.
- [ ] Configure private security reporting, issue templates and CI. Tag the first working release v0.1.0 after approval.
