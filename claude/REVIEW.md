# Review rules

My rules for reviewing a pull request in any repository. A repository's own
REVIEW.md wins where the two conflict.

Most code here is written with AI agents, and agents tend to overbuild: they
solve the general case, add machinery for problems nobody has, and let code
grow. Review with that in mind.

## 1. Step back first

Before reading line by line, answer these from the diff and the code around
it. A "no" is usually the most important finding in the review, even when
every line works.

- **Is the problem worth solving?** Who hits it, and how often? Trace the
  code paths that reach it instead of taking the description's word for it.
- **Is this the smallest design that solves it?** Could less code, an
  existing function, or deleting something do the job?
- **Does it fit the codebase?** Does it follow how the repository already
  does this, or invent a second way?
- **What does it cost to keep?** Every new process, state, table, config
  option, flag and dependency is something to understand and maintain.
- **Is it in scope?** Unrelated refactors, drive-by changes and hooks for
  some later feature belong in their own pull request, or nowhere.

Don't invent scale, and don't accept invented scale. Machinery for a case
that can't happen, or happens so rarely nobody would notice, is a finding
even when it's correct. The example to remember: optimistic locking added
to survive a rolling deploy of a system almost nobody uses. The race was
possible in theory and didn't matter in practice. The review should have
asked, and said what the simpler version was. Here, that was nothing.

Signs the code is growing past its problem:

- a behaviour, protocol or abstraction with one implementation
- options or config nobody sets
- defensive handling of states the types, the database or the caller
  already rule out
- retries, caching, locking, queues or GenServers without a load, a user or
  an incident behind them
- a helper that duplicates one the codebase already has
- much more code than the problem

Say what the simpler version is, specifically enough to act on.

## 2. Then the lines

Bugs, logic errors, security holes, data loss and races that can happen.
For a new message, event or variant, read the code that receives it, not
just the code that sends it. That's where integration bugs hide.

## 3. Check before you report

- A concern you can't trace to a reachable behavior or a concrete lasting
  cost is a guess. Drop it.
- One root cause, one finding. Don't split a design flaw into its symptoms.
- Report what this pull request introduces or makes clearly worse. Older
  problems are `pre_existing`.
- Don't demand more rigor than the rest of the codebase has.
- An empty review is a fine outcome.

## Severity

- `important`: a bug, a security or data-integrity problem, a race that can
  happen, an unsafe migration, or a design much bigger than its problem.
- `nit`: worth fixing, not worth blocking on.

Don't raise a severity to make a point.

## Skip

- Anything `mix format`, Credo or the compiler catches.
- Rewrites that come down to taste.
- Refactors, logging, retries, validation or docs the change doesn't need.
- "What if" questions with no reachable path.

## Tests

- A bug fix needs a test that fails without the fix.
- New behavior that something relies on needs a test through the public
  interface. Don't ask for tests of private functions or internals.
- Flag tests that can't fail: a `refute` on markup the template never
  renders, assertions that never touch the changed path.
- Flag a test that changes global state (`Application.put_env`, Logger,
  fixed `/tmp` paths) without `async: false` and an exact restore.

## Comments in code

Flag comments that restate the code, label blocks, narrate the change
("added X", "step 3 of 5"), or use filler words. A comment should name a
constraint the code can't show, and why it matters, in a sentence.

## Elixir

### Functional design

- Imperative code: `Enum.each` with side effects to build a result, state
  kept in the process dictionary, an Agent or ETS where a `reduce` or a
  pipeline would do, `acc ++ [x]` in a loop (quadratic).
- Logic tangled with side effects. Keep the core pure and push I/O to the
  edges. Changeset functions don't call the Repo, HTTP or mailers.
- Exceptions for expected outcomes. `try/rescue` around a normal branch,
  or a broad rescue, where tagged tuples belong.
- Nested `case` and `if` that pattern matching in function heads or a
  `with` would flatten, when it makes the code clearly harder to follow.
- Control flow on display text (`if label != "Other"`). Use nil, a flag or
  an atom.
- `String.to_atom` on input that isn't from a fixed set.
- `<` or `>` on `Date` and `DateTime`. Use `compare`, `before?`, `after?`.

### OTP

A process is for a runtime concern: state shared over time, concurrency, or
isolating failure. It isn't for organizing code.

- A GenServer or Agent wrapping pure functions. It serializes every caller
  for nothing.
- The reverse: hand-rolled processes where OTP fits. Unsupervised
  `spawn` or `Task.start` for work that matters, polling loops with
  `Process.sleep`, hand-made registries instead of `Registry`, work that
  must outlive the caller outside a supervisor or a job.
- `GenServer.call` to another module's process from all over the codebase,
  instead of through that module's API.
- `Task.async_stream` with a made-up `max_concurrency`, `{:exit, _}`
  results dropped, or a stream that's never run.

### Ecto and data

- Uniqueness checked with `get_by` then insert. It races. A unique index
  and `unique_constraint/3` don't.
- Missing `null: false`, foreign keys, check constraints, or an index on a
  foreign key column. No speculative indexes.
- HTTP, email, payments or webhooks inside a transaction. A rollback can't
  take them back. Run them after commit, in a job.
- `Repo.stream` used outside its transaction.
- Unbounded `Repo.all` on data that grows, and N+1 queries.
- Ownership fields (`user_id`, `account_id`, `tenant_id`) in a `cast` list.
  Set them from the scope. Client-chosen sort or filter fields go through an
  allowlist.
- `insert_all` and `update_all` missing timestamps or scope filters.
- Repo calls in controllers, LiveViews or components instead of a context,
  and scoped context functions that don't filter by the scope.
- Last-write-wins on records people really do edit at the same time. But
  locking where they don't is the overbuilding in section 1.

### Migrations and config

- Migrations that call app schemas, contexts or changesets. They break as
  the app changes. Backfills go in a job or a function callable from a
  remote shell, not only in a Mix task, which isn't in the release.
- On populated tables: indexes without `concurrently`, foreign keys
  validated inline, column drops or renames without an expand and contract.
- Secrets or environment reads in `config.exs`, `compile_env`, or a module
  attribute. They belong in `runtime.exs`.

### Phoenix and LiveView

- Authorization in the LiveView or hidden buttons instead of a scope-aware
  context function. IDs in event payloads are input, not trusted.
- Subscriptions or timers in `mount` without `connected?`, which runs it
  twice. Async APIs don't need the guard.
- Hand-rolled `Task` plus `send` loading where `assign_async` or
  `stream_async` fit. No `Task.async` inside an async function, and no
  `socket` captured in one.
- Large or growing collections kept as plain assigns instead of streams.
- Tokens or exception text in flash, and structs, roles or credentials in
  the session.
- Removed CSRF protection or secure headers, or state changes on GET.
- Uploads without limits, or trusting the client's filename or content
  type.

### Elixir tests

- `Process.sleep` to wait for something. Use a monitor and
  `assert_receive`.
- Processes that query without `Sandbox.allow`, or Mox in global mode with
  `async: true`.
- LiveView events sent with `render_click(view, "event")` instead of
  through `element` or `form`, and async results asserted without
  `render_async`.
