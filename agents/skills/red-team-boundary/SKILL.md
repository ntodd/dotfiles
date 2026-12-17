---
name: red-team-boundary
description: >-
  Use when asked to red-team, penetration-test, or security-audit an application,
  service, or authorization boundary without modifying it. Supports a named
  subsystem or a whole application, splits broad applications into disjoint
  parallel investigation slices, reproduces candidate findings in an offline
  sandbox, classifies impact, reports verified controls and residual risks, and
  files issues with reproduction steps.
---

# Red Team Application / Boundary

Audit an application or security boundary as an attacker and produce
sandbox-verified findings. Accept either a named target area (authentication,
access control, uploads, an API, a route group) or the whole application.

For a broad application, map the surfaces first and assign disjoint slices to
parallel agents. The parent owns the scope, merges duplicate findings, and
reproduces every candidate before reporting or filing it.

Do not modify target code unless the user asks for fixes after the report.

## Invariants

- **No target edits during the audit.** Use throwaway tests outside the
  repository or temporary test files that are removed before the report. Keep
  `git status` clean.
- **Record the target revision and environment.** Record `git rev-parse HEAD`,
  runtime and dependency versions, and the sandbox command before reproducing.
  A finding without a revision is hard to reproduce after the code moves.
- **Refute every candidate before reporting it.** A second pass must check
  guards, configuration, deployment conditions, and alternate paths. If the
  behavior is documented and intended, it is a control, not a bug.
- **No external service calls unless the user allows them.** Stub or fake every
  network dependency. Record that the reproduction is offline.
- **Every finding has a sandbox reproduction.** A code-reading hypothesis is not
  a finding until a deterministic test or command shows the behavior.
- **Every reproduction has a positive control and a negative control.** Show the
  valid path works, show the attack changes the result, and show removing the
  attack condition restores the valid result.
- **Parallel agents investigate; the parent verifies.** A subagent finding is a
  candidate until the parent reruns its reproduction from a clean state.
- **Scope is explicit.** Name the subsystem or application under review. If the
  scope is the whole application, partition it before deep reading and list what
  each slice covers.
- **Classify impact before severity.** Authentication bypass, data exposure,
  business-logic integrity, denial of service, fail-closed outage, and hardening
  gaps are different outcomes.
- **State preconditions and reachability.** Name the deployment shape, headers,
  cookies, configs, clocks, roles, or state the attack requires. A finding that
  only works in a local test is marked conditional.
- **Report only what ran.** Include commands and observed output. An unverified
  claim is labeled as a hypothesis, not a finding.
- **Keep verified controls separate from residual risks.** The reader needs to
  know what was tested and did not break, not only what failed.
- **Do not file issues for hypotheses.** File issues for reproduced findings;
  keep unreproduced ideas in the report as open questions.

## Inputs

Read these from the repository and prompt. Ask only for material gaps that the
repository cannot answer.

- **Target:** repository, application, or service.
- **Target revision:** `git rev-parse HEAD` and the runtime/dependency versions
  used by the sandbox.
- **Scope:** one named subsystem or the whole application. If unspecified, infer
  the likely boundary from the prompt and repository, then state the scope in
  the report.
- **Stack:** language, framework, routing, storage, background jobs, frontend,
  and test harness.
- **Attacker controls:** headers, cookies, tokens, query parameters, request
  bodies, URLs, session data, cache keys, uploaded files, webhooks, jobs, or
  environment values the attacker can influence.
- **Trusted inputs:** keys, certificates, issuer/client identifiers, signer
  identifiers, database rows, upstream headers, and config values assumed to be
  trustworthy.
- **Sandbox command:** the test runner or script that exercises the surface
  without external calls.
- **Baseline command:** the project's normal test or check command.
- **External-call policy:** prohibited by default; call out when the user allows
  live calls.
- **Parallel budget:** how many investigation slices are useful. Use one agent
  for a narrow target, two to five for a medium application, and four to eight
  for a broad application.
- **Issue tracker:** repository, labels, templates, and whether to file issues
  now or only report.

## Phase 0: Scope and surface map

Read the project's context files, entry points, public API, configuration
defaults, and failure paths before proposing attacks.

1. Write a short threat model: assets, actors, trust boundaries, invariants, top
   abuse cases, and out-of-scope surfaces. Use `reference/threat-model.md`.
2. Confirm the scope. If the user names a subsystem, stay inside it and list
   adjacent surfaces that are out of scope. If the scope is the whole
   application, inventory the surfaces before assigning work.
3. Inventory entry points:
   - HTTP routes, controllers, API endpoints, GraphQL queries and mutations;
   - LiveView, WebSocket, channel, and real-time handlers;
   - authentication, logout, MFA, password-reset, invite, and OAuth/OIDC flows;
   - admin and internal routes;
   - background jobs, queues, cron, webhooks, and callbacks;
   - file upload, download, import, export, and signed-URL paths;
   - CLI, RPC, and event handlers that accept external data.
4. Name the security decisions each surface makes: authentication, identity
   binding, authorization, tenant isolation, session validity, input
   validation, state transition, rate limiting, or data disclosure.
5. List every trust transition. Mark where data moves from attacker-controlled
   to trusted, and where trusted data becomes a session, cache entry, database
   row, token, file, or authorization decision.
6. List the invariants that must hold. Examples: a token signed by another
   issuer is rejected; a session belongs to one user and one application; a
   stale role cache cannot grant a new role; a user cannot read another
   tenant's row; a failed lookup fails closed. Compare docs and comments with
   code; documented invariants are test oracles, and mismatches are candidates.
7. Identify failure paths: `nil`, empty list, malformed input, duplicate
   headers, unknown algorithm, missing claim, cache miss, timeout, upstream 4xx
   or 5xx, lock contention, job retry, and process crash.
8. Map deployment-specific behavior from docs and config: reverse proxies,
   header overwrites, multi-app nodes, shared cookies, compile-time flags,
   default strategies, debug modes, and background workers.
9. Record the target revision and environment, then run the baseline check
   once. Record the command and result before probing.

For an authentication or authorization library, prioritize the authentication,
session, authorization, tenancy, token, and cache slices. For a general
application, include input handling, browser behavior, jobs, files, business
logic, and configuration as well.

## Phase 0.5: Sandbox harness readiness

Before attacking, prove one offline happy path through the harness.

1. Identify the test support, fakes, fixtures, and stub mechanisms that exercise
   the real entry point.
2. Identify how to start the endpoint, caches, queues, workers, and any test
   process the boundary needs.
3. Identify global state (application config, ETS, cache, database, environment)
   and how to reset it between cases.
4. Confirm every external dependency is stubbed; capture outbound requests when
   call count or reachability matters.
5. Run one valid request or test and record the command and result.
6. Choose a unique temporary file prefix for each slice so parallel agents do
   not overwrite each other's reproduction.
7. Record the target revision, runtime and dependency versions, and baseline
   result in the report.

## Phase 1: Partition and parallel investigation

Use parallel agents only after the surface map exists. A slice is a set of
routes, files, or security decisions with one owner.

### Common slices

| Slice | Target | Primary questions |
|---|---|---|
| Authentication and session | Login, logout, MFA, reset, OAuth/OIDC, cookies, tokens | Can identity be forged, replayed, fixated, or confused across users or apps? |
| Authorization and tenancy | Route guards, object ownership, roles, admin, GraphQL fields, channels | Can a user reach another user's, role's, or tenant's data or action? |
| Input and rendering | Controllers, templates, queries, serializers, search, parsers | Is there injection, unsafe deserialization, XSS, path traversal, or mass assignment? |
| External calls | URL fetchers, webhooks, redirects, integrations, token forwarding | Can an attacker control the destination, headers, credentials, or parsed response? |
| State, jobs, and caches | Background jobs, queues, locks, caches, idempotency keys | Can stale data, races, key collisions, retries, or poisoning change authorization or state? |
| Files and uploads | Upload, download, import, export, archives, image processing | Can content type, extension, path, size, archive entry, or signed URL escape the intended boundary? |
| Business logic | Checkout, quota, pricing, approvals, state machines, invites | Can a request skip a step, replay, race, or alter a value the server should decide? |
| Configuration and secrets | Env, defaults, headers, CORS, cookies, debug endpoints, dev/test modes | Can a production setting weaken authentication, disclose data, or enable a test path? |

### Partition rules

- Give each slice disjoint paths, routes, or decisions. Name shared files and
  tell agents to read them without editing.
- Start with the smallest useful number of slices. A narrow target gets one
  investigator; a broad application gets four to eight. More slices increase
  duplicate and merge work.
- Spawn the slice agents in one batch after the shared context is written.
- Give every agent the same offline rule, baseline, output format, and unique
  temporary file prefix. Use `reference/agent-brief.md`.
- Agents run targeted checks only. Do not run the full suite, migrations, or
  shared mutable fixtures in parallel.
- If the sandbox mutates global config, caches, ETS, or database state, run the
  slices in separate processes or sequentially. Parallel agents must not share
  mutable state.
- Each agent returns a coverage ledger (`reference/coverage-ledger.md`),
  candidate findings, and hypotheses. Agents do not edit the target or file
  issues.
- The parent deduplicates findings by root cause, reproduces every candidate in
  the sandbox, and decides whether it is a finding, a hypothesis, or a control
  that held.
- If subagents are unavailable, run the same slices sequentially.

## Phase 2: Attacker input inventory

For each input, record where it enters and what consumes it.

| Input | Entry point | Validation | Consumer | Trusted after |
|---|---|---|---|---|
| Header, cookie, token, URL, param, body, file, job payload, session, config | Router, controller, API, job, CLI | Parser, regex, allowlist, schema | Verifier, resolver, query, cache, adapter, renderer | Which line? |

Prioritize inputs that reach a comparison, key lookup, cache key, authorization
branch, outbound request, template, shell, file path, or database write without
a full validation step.

## Phase 3: Attack classes

Check each class against the mapped surfaces. Skip classes that do not apply.

- **Authentication and session:** wrong key, algorithm confusion, missing
  signature check, unsigned claims, issuer/audience/client/signer mismatch,
  expired token, clock skew, replay, session fixation, stale cookie, cookie
  flags, cookie-store logout, cross-app or cross-tenant session confusion.
- **Authorization and tenancy:** missing route guard, IDOR/BOLA, object owner
  check, role mapping, role cache key, stale fallback, break-glass list,
  default allow, admin route exposure, GraphQL field or mutation authorization,
  WebSocket/channel subscription authorization, job actor authorization.
- **Input and injection:** SQL/NoSQL, command, template, LDAP, XPath, header,
  log, deserialization, mass assignment, path traversal, parser differentials,
  duplicate parameters, Unicode normalization.
- **Web and browser:** stored/reflected/DOM XSS, CSRF, CORS, open redirect,
  clickjacking, CSP, cache poisoning, host-header handling, unsafe HTML,
  third-party script assumptions.
- **External calls and SSRF:** URL and host pinning, redirects, `nextLink`,
  query parameters, token forwarding, header reflection, DNS rebinding,
  response parsing, webhook signature verification.
- **State, jobs, and caches:** key collisions, race between read and write, lock
  contention, stale values after revocation, negative caching, cache poisoning,
  retries, idempotency, duplicate jobs, ordering.
- **Files and uploads:** content type, extension, path traversal, archive
  entries, image processing, size limits, signed URLs, temp-file cleanup.
- **Business logic:** price or quota manipulation, state-machine bypass,
  approval skip, replay, race, invite reuse, enumeration, rate-limit gaps.
- **Data exposure and configuration:** excessive API fields, verbose errors,
  logs, secrets, debug endpoints, default credentials, dev/test strategies in
  production, missing security headers, permissive CORS, environment whitespace.
- **Resource limits:** key-fetch budget, request size, pagination, timeouts,
  retry amplification, concurrent refresh, unbounded memory, expensive queries.

## Phase 3b: Technique selection

Use `reference/standards-and-techniques.md` to select coverage and evidence
techniques. For a security-focused audit, the minimum set is:

- a data-flow diagram with trust boundaries and STRIDE or abuse-case analysis;
- an authorization matrix for roles, routes, objects, and tenants where access
  control exists;
- property-based tests or fuzzing for parsers, tokens, URLs, and serialized
  inputs;
- fault injection for authentication providers, caches, databases, queues, and
  locks;
- concurrency tests for sessions, role caches, jobs, quotas, and state
  transitions;
- static analysis, dependency/SBOM checks, and secret scanning where the stack
  supports them;
- DAST, API schema fuzzing, or browser tests when the running surface is
  available;
- formal methods only where a protocol or state-machine invariant justifies the
  cost.

Use standards as coverage checklists, not as a substitute for a reproduction:
OWASP ASVS, WSTG, API Security Top 10, CWE Top 25, NIST SP 800-115 and SSDF,
PTES, and MITRE ATT&CK/CAPEC. For a continuous program, add CI static analysis,
SCA/SBOM, secret scanning, staging DAST, periodic threat-model updates,
purple-team exercises, and external review.

## Phase 4: Sandbox reproduction

For each candidate finding, build the smallest test that shows the behavior.

1. Place the throwaway test or script outside the repository, or in a temporary
   test file that will be removed. Give each parallel agent a unique prefix.
2. Stub every external dependency. For Elixir, use `Req.Test` or an injected
   transport; for other stacks, use a local fake server or dependency injection.
3. Capture outbound requests when reachability or call count matters.
4. Write four assertions where applicable:
   - valid input succeeds;
   - attacker input changes the result;
   - removing the attacker condition restores the valid result;
   - the condition needed for reachability is stated in the test setup.
5. Exercise the real integration path when cheap: router, endpoint, middleware,
   hook, job worker, browser, or parser. If the full transport is not available,
   call the exact hook or function that the transport invokes and say so.
6. Run the focused test and record the target revision, runtime and dependency
   versions, command, and output.
7. The parent reruns every candidate from a parallel agent in a clean state.
8. Keep the reproduction file until the report and issues are filed; delete
   throwaway files after recording the command and output.

If a candidate cannot be reproduced, keep it as a hypothesis in the report. Do
not promote it to a finding or an issue.

## Phase 4.5: Refutation and triage

Before classifying a candidate, try to prove it is not a finding.

- Re-read the guard, configuration default, and every caller. Look for a check
  that already blocks the input.
- Check whether the behavior is documented or intended; if so, record it as a
  control, not a bug.
- Test the exact deployment condition: proxy behavior, shared session, multi-app
  config, default strategy, clock skew, or worker mode. Mark a finding
  `conditional` if it needs one.
- Re-run the positive and negative controls and confirm the attack changes the
  result.
- Deduplicate by root cause. Two symptoms from one bug are one finding.
- For high-impact or non-obvious findings, ask a second agent or a fresh pass
  to refute the finding. Record the attempt and why it failed.
- Assign reachability: `direct` (normal entry point, default config),
  `conditional` (requires a named deployment/config/state), or `local-only`
  (function/hook reproduction only; state the transport limitation).
- If the candidate cannot be reproduced or refuted, keep it as a hypothesis.

## Phase 5: Classification

Classify every finding before writing the report.

| Class | Meaning |
|---|---|
| Breach | Authentication bypass, identity confusion, privilege escalation, IDOR/BOLA, cross-tenant access, or unauthorized data access |
| Integrity | Business-logic manipulation, state transition bypass, price/quota/approval change, or data mutation the attacker should not control |
| Denial of service | Attacker-controlled work, budget exhaustion, unbounded wait, expensive query, or resource amplification |
| Availability | Fail-closed behavior during an upstream outage, stale-cache inconsistency, or lost role/access state |
| Hardening | Conditional weakness that needs a second bug, shared deployment state, or unsafe config to exploit |

Record for each finding:

- **Preconditions:** exact config, deployment shape, headers, cookies, or state.
- **Reachability:** what the attacker must be able to send or control.
- **Reachability level:** `direct`, `conditional`, or `local-only`.
- **Target revision:** `<git rev-parse HEAD>` plus runtime/dependency versions.
- **Observed result:** command output or test assertion.
- **Expected result:** the invariant that should hold.
- **Fix direction:** one or two concrete changes, not an implementation.
- **Caveats:** what would make the finding conditional or lower severity.

## Phase 6: Report

Lead with the direct answer: can the boundary be bypassed or broken, and under
what conditions.

Then include:

1. The scope, the slices investigated, and the coverage ledger
   (`reference/coverage-ledger.md`), including what was not reviewed.
2. A summary table of findings: number, class, reachability, impact,
   preconditions, verified.
3. One section per finding with summary, impact, preconditions, code references,
   reproduction steps, observed result, expected result, and fix direction.
4. **Controls verified:** the checks that were exercised and did not break.
5. **Residual risks:** behavior that is documented or conditional but worth
   knowing.
6. **Limitations:** transport paths, deployment shapes, or inputs that were not
   exercised.
7. **Verification:** exact commands run and results. State that the target
   working tree is clean.

Use code references as `path:line` and include the smallest reproduction snippet
that another engineer can run.

## Phase 7: File issues

When the user asks for issues, create one issue per reproduced finding. Check for
duplicates first and follow the repository's label and template conventions.

Use `reference/finding-template.md` as the body. Include:

- a title that names the failure and the condition;
- target revision, runtime/dependency versions, and environment;
- impact, preconditions, and reachability level;
- code references;
- numbered reproduction steps with the sandbox test or command;
- observed versus expected behavior;
- suggested fix direction;
- the verification command and result.

Do not combine unrelated findings into one issue. Do not file a hardening note as
a bug unless the user asks for hardening issues.

## Definition of done

- Scope is explicit and the threat model, surface map, and coverage ledger exist.
- Baseline check and sandbox happy path ran and their results are recorded.
- Parallel candidates were deduplicated, refuted, and reproduced by the parent.
- Every finding has an offline sandbox reproduction with a positive and negative
  control.
- Findings have a reachability level and are classified as breach, integrity,
  denial of service, availability, or hardening.
- The report names target revision, scope coverage, controls verified, residual
  risks, limitations, commands run, and clean working tree.
- If requested, every verified finding has a GitHub issue with reproduction
  steps, target revision, and reachability.

## Failure modes seen in practice

- Treating an application audit as authentication-only and missing access
  control, input handling, jobs, files, or business logic.
- Spawning agents without disjoint slices, producing duplicate findings and
  conflicting temporary files.
- Running parallel slices against shared global config, cache, ETS, or database
  state and cross-contaminating results.
- Accepting a subagent finding without the parent reproducing it.
- Accepting a finding without trying to refute it or testing the exact
  deployment condition.
- Reporting a code-reading hypothesis without running it.
- Not recording the target revision, so a reproduction fails after the next
  commit.
- Trusting existing tests as security coverage when they assert only the happy
  path.
- Treating a documented, intended behavior as a bug.
- Calling a fail-closed 401/403 outage an authentication bypass.
- Assuming a reverse proxy overwrites attacker-supplied headers when it may
  forward them, or assuming it forwards them when it overwrites them.
- Testing one app config while a session can select another app's config.
- Verifying a signature only after a key fetch that the attacker can trigger.
- Treating a cache miss as a cache hit, or testing only a single-threaded refresh.
- Using live vendor APIs in a sandbox and getting a result that depends on the
  network or current time.
- Leaving temporary test files or edits in the target repository.
