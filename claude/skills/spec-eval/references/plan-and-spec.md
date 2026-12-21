# Plan, mockups and the first spec

These two steps are a conversation with the owner and should stay one. Skip both when
the owner arrives with a spec.

## Plan and mockups

Run this in a session with subagents, filling the braces with the owner. `{dir}` is
`docs/{feature}/plan`, which no builder is ever given:

```text
It's time to plan {feature} for {product}.

Who it is for and what they need:
{the customers or users, what they do today, what has been promised to whom and by when}

Where to look:
{repos, notes, prior drafts, competitor or incumbent products, standards}

Do a deep research pass first. Use subagents in parallel, one topic each, and have each
write a brief with its sources and a confidence grade into {dir}/research/. Cover at
least: what the incumbents do, the standards involved, what this codebase already has
(with file paths), and what has been promised.

Then write {dir}/PLAN.md. End it with a numbered list of decisions you need from me,
each with your recommendation.

Then build working mockups in {dir}/demos/: plain HTML, CSS and JavaScript against a
small reference server with seeded data, no framework and nothing to install. Use this
product's existing visual language ({path to design system or CSS}). Write the contract
the demos share to {dir}/demos/CONTRACT.md before building against it. Check the main
flows in a headless browser.

Take a screenshot of every page and state into {dir}/shots/, named by surface and
state, at 1280 wide and at 390 wide for anything a customer's user sees.

Write {dir}/HOW-IT-WAS-MADE.md when you finish: the prompts word for word, what each
subagent did, how long each part took and how many rounds it took with me.

Mark anything that must stay internal (customer content, unreleased material) in
{dir}/README.md, so later steps keep it out of issues and screenshots.
```

Then **stop: gate `plan`.** Walk the owner through the plan's numbered decisions with
the question tool, four at a time, recommendation first. Copy what the README marks
internal into `confidential` in the config.

The design pass later copies the reference images a builder should see into
`docs/<feature>/mockups/`. Nothing else from the plan reaches a builder.

The mockups need no design rounds. Their job is to make the spec and the design pass
concrete. They will cover more than the first release, which is useful: the design pass
turns the surplus into issues.

## The spec

```text
Write the spec for the first release of {feature}, from {dir}/PLAN.md and my answers to
its decisions. Put it at docs/{feature}/spec.md and open a PR.

The spec says what the feature does: behavior, contracts, decisions and scope. It does
not say how it is built. Layouts, module names and conventions go in a design doc later.

Before writing, read the existing specs in docs/ for form and the code this builds on.
Then:

1. Ground every statement about the existing code. For each thing the spec says the app
   "already does", "keeps" or "reuses", open the file and confirm it, and give the path.
   A section near the top lists what exists today and must be built on. A wrong premise
   here becomes a defect in every build that follows it to the letter.
2. Write contracts out in full: every request and response body, every status code,
   every type and field with its nullability, every stored shape a later reader depends
   on. Give worked examples with numbers for any arithmetic.
3. Close decisions or list them. Anything you decide, say so in a decisions section with
   the date. Anything waiting on me, list as an open item with your recommendation.
4. Say what is out of scope, and what a build must not touch, as file paths, at the top.
5. End with a testing section of numbered clauses, one behavior each, with the setup
   where the outcome alone wouldn't show it. These become the scoring rubric.
6. Read your own draft once as a builder who has never seen the plan. Fix every place
   you would have to guess.

Stop and ask me before writing if a decision in the plan is still open and the spec
cannot be written around it.
```

What trial builds showed a first draft lacks. Check the draft against each before the
owner reads it:

- **Every sentence about the existing code has a command that shows it.** These are the
  most expensive errors: a build that follows a wrong premise to the letter has a
  defect.
- **Write a rule only if the existing code already follows it.** A rule the trunk
  breaks will be broken by every builder, silently.
- **Where a contract feeds a page, list what the page needs to draw.** A missing field
  shows up as a blank on every build.
- **Ask for one test of the real thing behind each mock.**
- **A testing clause names its setup**, down to "at a later instant" or "with one on
  both versions". A clause that doesn't say what state to set up goes untested.
- **Say what every error state does next**, not only when it is raised.
- **Don't refer to documents the builder won't have**, and don't write rules that
  assume a pull request.

Open the spec as a pull request. Then **stop: gate `spec` for round 1.** The owner
reads it before a round is spent on it.
