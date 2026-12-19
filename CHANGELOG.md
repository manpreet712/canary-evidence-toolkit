# Changelog

## 0.2.0 — 2026-12-18

- Assess exact aggregate counts without storing or reconstructing request IDs. Require a separate assignment total for every arm and route.
- Try the packaged four-row example with `canary-evidence counts --sample`. Use the [counts guide](examples/counts/README.md) to interpret missing outcomes.
- Install the Markdown report and JUnit adapter alongside the CLI. HOLD produces a skipped test and exit 3. Source entry points still work.
- Include a fleet coverage exercise, a CI rehearsal and optional trial feedback instructions.

## 0.1.0

Initial offline candidate. Includes exact bounds, four deterministic read schedules, a remaining-budget check, CSV import, JSON output and synthetic trials. There is no cluster integration, network client or telemetry collection.
