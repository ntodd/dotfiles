# Finding: <concise failure title>

- **Class:** `breach` | `integrity` | `denial of service` | `availability` | `hardening`
- **Scope / slice:** `<subsystem, route group, or slice>`
- **Target revision:** `<git rev-parse HEAD>`
- **Environment:** `<runtime and dependency versions; sandbox command>`
- **Reachability:** `direct` | `conditional` | `local-only`

## Summary

<What the boundary promises and which code path violates it.>

## Impact

- <Concrete attacker outcome.>
- <Who is affected and what access or state changes.>

## Preconditions

- <Configuration, deployment shape, headers, cookies, session, or state.>
- <Reachability condition.>

## Code references

- `<path>:<line>` — <what this line does.>
- `<path>:<line>` — <what this line does.>

## Reproduction

1. <Setup step.>
2. <Stub or fixture step; state that external calls are offline.>
3. <Build the attacker input.>
4. <Invoke the real entry point or the exact hook it calls.>

```elixir
# Minimal runnable reproduction or assertion.
```

5. <State the observed result.>

```text
<command and output>
```

## Expected

<The invariant that should hold.>

## Observed

<The actual result, with exact assertion or output.>

## Suggested fix

<One or two concrete changes at the correct layer.>

## Verification

- Command: `<baseline and focused sandbox command>`
- Result: `<observed result>`
- External calls: `<none / stubbed / allowed>`
