# The design pass

Run it once the builds agree on behavior and still differ one level down: the same
JSON and the same types, and dozens of different choices in the UI, the data layout
and the module structure. A design doc written before that pins the wrong layer.

It has four parts. The first two run in parallel. Their reports go in
`docs/<feature>/runs/design-pass/`.

## 1. Audit the app's conventions

```sh
$SE brief conventions-audit
```

One read-only subagent. Fill in the list of things to cover for this project: list
pages, forms, routing and refusal, navigation, shared components, file-returning
routes, DOM ids, CSS, the shape of a domain module, authorization, transactions,
schemas, jobs, rate limits, the test layout and every tripwire a new module must
join, and how a front-end bundle is registered.

Its report opens with every place the spec or the project's written rules ask for
something the code does not do. Expect a dozen. Each is a correction to the spec or to
the rules, decided in part 3.

## 2. Read the mockups

```sh
$SE brief mockup-read
```

One subagent turns the mockup into written design input: an inventory of pages in and
out of scope, its design language against the app's own, a section per in-scope
surface with every label and state, the spec surfaces the mockup lacks, and decisions
for the owner. The mockup predates the spec. Where they disagree, the spec wins.

Keep this subagent: it files the surplus in part 5.

## 3. Decide

**Stop: gate `design-decisions`.** Walk the owner through part 2's decisions and
part 1's conflicts, four questions at a time, as in the round's decisions. Ask about
words, structure, what from the mockup joins the release, and taste. Take the
conventions as the audit found them.

Write the answers to `runs/design-pass/decisions.md`. If the owner pulls something
from the surplus into the release, tell the mockup reader at once so no issue is filed
for it.

## 4. Write it

Two writers in parallel, one for architecture and one for UI, then one reconciliation:

```sh
$SE brief design-writer --set half=architecture --out <scratch>/writer-arch.md
$SE brief design-writer --set half=UI --out <scratch>/writer-ui.md
```

Then send each writer the other's half and ask it to reconcile names, filters and
anything the other left for it, and to say what in the other half is wrong or cannot
be built. Assemble `docs/<feature>/design.md` and apply the spec lines the writers
asked to have changed.

Before the owner reads it:

- **Open every component the doc tells a builder to use.** Rules that are wrong about
  the app (a component that takes no such attribute, a helper that already exists)
  cost every builder the same detour.
- **Read it once for places two sections cover the same thing.** Most contradictions
  are between sections by different writers.
- **Keep how-to-work rules few.** One test per clause, one commit per step and what a
  comment may say are the rules builders meet least and the least worth fixing after.
- **Nothing in it assumes a pull request**, an evaluation, or another build.
- **Verify what it ships** (a template that compiles, a checksum) on the version the
  spec pins.

Write `rubric/design.csv` from its rules, each with a `how_to_check`, during the next
round as usual.

The next round measures the design doc: every builder gets it but one, who gets the
spec alone (`gets: "spec"`). That builder is the only thing that puts a number on what
the document does. Nothing else changes in that round.

## 5. File what the mockup has beyond the spec

Continue the mockup reader:

```sh
$SE brief surplus
```

It writes one issue-ready file per feature, with screenshots, and an index. Then:

1. Check the drafts for anything in `confidential` and for customer names.
2. Run each through `humanizer`.
3. **Stop: gate `surplus`.** Show the owner the index: titles, sizes, dependencies,
   and what was judged not worth an issue.
4. File a tracking issue first, then each issue with "Part of #N" and its screenshots,
   then fill in the tracking issue with the list and the dependencies.
