# Slice agent brief

You are investigating one security slice of `<repository>`. Read-only: do not edit the target repository. Do not call external services.

## Scope

- Slice: `<slice name>`
- Target revision: `<git rev-parse HEAD>`
- Paths, routes, or decisions in scope: `<list>`
- Out of scope: `<list>`
- Shared files to read only: `<list>`
- Shared mutable state to avoid or isolate: `<config, cache, ETS, database>`

## Boundary and invariants

- Security decision: `<what this slice must guarantee>`
- Trusted inputs: `<keys, rows, config, upstream headers>`
- Attacker controls: `<headers, cookies, tokens, params, bodies, jobs, files>`
- Deployment conditions: `<proxy, multi-app, shared session, background worker, config>`

## Required output

For each candidate finding, return:

- Title:
- Class: `breach`, `integrity`, `denial of service`, `availability`, or `hardening`
- Code references: `path:line`
- Preconditions and reachability:
- Expected versus observed behavior:
- Minimal offline reproduction idea or test command:
- Confidence: `high`, `medium`, or `low`
- Controls checked that remained valid:

Return a coverage ledger using `reference/coverage-ledger.md`, including files,
routes, tests inspected, controls that remained valid, hypotheses, and surfaces
you could not cover.

## Rules

- Do not modify the target repository.
- Use only a unique temporary path such as `/tmp/red-team-<slice>-*`.
- Do not run the full test suite, migrations, or shared mutable fixtures; run targeted checks only.
- Stub every external dependency.
- Do not file issues; the parent deduplicates and verifies every candidate.
