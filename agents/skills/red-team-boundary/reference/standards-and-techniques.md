# Standards and techniques

Use standards as coverage checklists. Use techniques to generate candidates and
produce evidence. A standard is not a substitute for a sandbox reproduction.

## Minimum process for a security-focused audit

- Draw a data-flow diagram and mark trust boundaries before reading attack
  code. Apply STRIDE to each element or boundary; add abuse cases or attack trees
  for the highest-value assets.
- Inventory entry points and attacker-controlled inputs.
- Build an authorization matrix for roles, routes, objects, and tenants where
  the application has access control. Test missing, cross-user, cross-role, and
  cross-tenant cases.
- Run the baseline check, then reproduce each finding offline with a positive
  control and a negative control.
- Inject failures in authentication providers, caches, databases, and network
  calls to verify fail-open versus fail-closed behavior.
- Test concurrency where sessions, role caches, jobs, quotas, or state
  transitions use locks, retries, or read-modify-write sequences.
- Classify findings and state preconditions and reachability.
- Report controls verified, residual risks, commands run, and clean working tree.

## Standards and frameworks

| Standard or framework | Use for |
|---|---|
| OWASP ASVS | Verification requirements for web applications and services |
| OWASP WSTG | Web application test cases and coverage checklists |
| OWASP API Security Top 10 | API-specific authorization, object access, and resource risks |
| OWASP Top 10 | Awareness and common web risk categories; not a complete test plan |
| OWASP Cheat Sheet Series | Implementation checks for sessions, auth, CSRF, XSS, files, and APIs |
| OWASP Threat Dragon, Microsoft Threat Modeling Tool, pytm, Threagile | Data-flow diagrams and threat-model artifacts |
| STRIDE | Threat elicitation by spoofing, tampering, repudiation, information disclosure, denial of service, and elevation of privilege |
| LINDDUN | Privacy threat modeling when personal data is in scope |
| PASTA | Risk-driven threat modeling tied to business objectives |
| OWASP Cornucopia | Elicitation of web-application threats during threat modeling |
| CWE Top 25 / SANS Top 25 | Weakness classes and review checklists |
| NIST SP 800-115 | Technical security testing and assessment process |
| NIST SSDF SP 800-218 | Secure software development lifecycle practices |
| PTES | Penetration-testing phases from scoping through reporting |
| MITRE ATT&CK | Adversary tactics and techniques for emulation and detection review |
| MITRE CAPEC | Attack patterns for threat and abuse-case modeling |
| MITRE ATLAS | Adversary techniques for AI and machine-learning systems |
| CVSS plus SSVC, EPSS, or KEV | Severity and exploitability prioritization; do not use CVSS alone as a business decision |
| OWASP MASVS / MASTG | Mobile application security verification and testing |
| OWASP Top 10 for LLM Applications | Prompt injection, data leakage, tool abuse, and model-integration risks |
| SLSA, Sigstore, SPDX, CycloneDX | Build provenance, signing, and software bill of materials |
| OWASP SAMM / BSIMM | Security-program maturity and continuous improvement |

## Techniques

| Technique | Use when | Examples |
|---|---|---|
| Threat modeling, attack trees, abuse cases | Before code review or whenever a trust boundary changes | STRIDE per element, data-flow diagrams, misuse cases |
| Authorization matrix and policy tests | Any route, object, tenant, or role boundary | Roles x routes x objects matrix; IDOR/BOLA cases; OPA/Rego or Cedar policy tests |
| Property-based testing | Invariants over parsers, state machines, sessions, tokens, and authorization | QuickCheck, Hypothesis, StreamData, PropEr |
| Coverage-guided fuzzing | Parsers, token formats, HTTP inputs, URL handling, serializers, file formats | AFL++, libFuzzer, Jazzer, cargo-fuzz, OSS-Fuzz, Atheris |
| Differential and metamorphic testing | Two implementations or two parser paths should agree | Compare verifier implementations, parser versus framework, normalized inputs |
| Static analysis and taint tracking | Broad codebase, injection, auth checks, unsafe data flow | CodeQL, Semgrep, Joern, Brakeman, Sobelow |
| Dependency, SBOM, and secret scanning | Every application and CI pipeline | osv-scanner, Trivy, Grype, Syft, gitleaks, trufflehog |
| DAST and API schema fuzzing | Running HTTP or API surface is available | OWASP ZAP, Burp Suite, Nuclei, Schemathesis, RESTler |
| Browser automation | Client-side rendering, cookies, CSRF, DOM XSS, redirects | Playwright, Cypress, browser-driven auth flows |
| Fault injection and chaos testing | Auth providers, caches, databases, queues, and locks can fail | Toxiproxy, proxy stubs, dependency fakes, kill/restart tests |
| Concurrency and race testing | Sessions, caches, jobs, quotas, idempotency, state transitions | Deterministic scheduling, stress loops, ThreadSanitizer, Jepsen, Loom |
| Formal methods and model checking | Protocol, state-machine, or cryptographic invariants justify the cost | TLA+, Alloy, Tamarin, ProVerif, Kani, CBMC, KLEE |
| Mutation testing | Test suite may assert status but miss authorization or validation behavior | Stryker, PIT, mutmut |
| Adversary emulation and purple teaming | Validating detection and response, not only prevention | Atomic Red Team, Caldera, MITRE ATT&CK mapping |
| Tabletop exercises, game days, bug bounty | Organizational readiness and unknown unknowns | Incident scenario, external researchers, continuous red-team program |

## Selection by target

- **Authentication or authorization library:** threat model, token and session
  protocol checks, authorization matrix, property-based tests, fuzzing of token
  and URL parsers, fault injection for key/cache/provider outages, concurrency
  tests for cache refresh and locks, and formal methods for state-machine
  invariants when the protocol is complex.
- **General web application:** STRIDE threat model, authorization matrix,
  OWASP ASVS/WSTG/API checks, injection and rendering tests, CSRF/CORS/XSS
  checks, file/upload tests, job and cache tests, business-logic tests, browser
  automation, dependency and secret scanning.
- **API or multi-tenant service:** object-level authorization, tenant matrix,
  schema fuzzing, rate-limit and pagination tests, token forwarding, SSRF, and
  cross-tenant data access.
- **Background or distributed system:** job authorization, idempotency, replay,
  ordering, race tests, fault injection, and state-machine verification.
- **Continuous program:** CI static analysis, SCA/SBOM, secret scanning, DAST
  against staging, periodic threat-model updates, purple-team exercises, and
  bug-bounty or external review.

## Red-team, penetration-test, and assessment

- **Vulnerability assessment:** identify and list weaknesses; usually broad and
  shallow.
- **Penetration test:** reproduce exploit paths against a defined scope and
  report impact; follows a process such as PTES or NIST SP 800-115.
- **Red team:** goal-driven adversary emulation that tests people, process,
  detection, and response as well as code; often uses MITRE ATT&CK.
- **Purple team:** red and blue collaborate to validate detections and improve
  response; useful after a red-team exercise.
- **Threat-model review:** design-time analysis before or alongside code; use it
  to choose the penetration-test scope.
