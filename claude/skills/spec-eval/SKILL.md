---
name: spec-eval
description: >-
  Test a feature spec by having several coding agents each build it alone, score
  the builds on a fixed rubric, and revise the spec from where they differ. Use
  when asked to "test this spec by building it", "run a spec eval", "have
  several agents build this spec", "run a round of builds", "score the builds",
  "which build should we adopt", "write the design doc from the builds", "turn
  the winning build into PRs", or to show the spec-eval dashboard. Drives the
  whole loop: plan and mockups, the spec, rounds of builds as Orca workers, a
  frozen rubric, scoring with reviewers, the review and the owner's decisions,
  the design pass, picking a base, fixing it as a stack of pull requests, and
  the write-up. Stops for the owner at fixed points. Needs Orca. Pairs with the
  orchestration, orca-cli, humanizer, git-workflow, stacked-pr and
  codex-discussion skills.
---

# Spec eval

A spec is tested the way code is: run it and see what comes out. Several agents each
build the whole spec, alone, from nothing but the document. Where a build differs from
the spec, the spec was unclear or the builder ignored it. Where builds differ from each
other, the spec left something open. Where they all did the same thing unasked, the
spec is missing a sentence. Each round's differences become a revision, and the next
round is built from that. The builds are measurements. One of them may be adopted at
the end, and only then.

You are the **driver**. The **owner** is the person whose product it is. **Builders**
are the agents under test, started as Orca workers. **Reviewers** are your own
subagents.

Invoked as `/spec-eval [phase] [feature]`. With no phase, run `status` and carry on
from what it says is next, up to the next stop.

## The tool

Everything mechanical goes through one script. Set this once per shell command:

```sh
SE=$HOME/.claude/skills/spec-eval/scripts/se.py
$SE status
```

It is executable and runs isolated (`python3 -I`, standard library only). Run it from
the driver's checkout. `$SE --help` lists the commands. It keeps the run's
records in `docs/<feature>/runs/`, and every total you report comes from it, never from
a reviewer's own count and never from memory.

## Hard rules

These hold in every phase. Each one came from something that went wrong.

1. **Builders don't know.** Nothing a builder can see says eval, trial, round or
   comparison: not the prompt, the branch, the worktree name, the base branch, or any
   other branch name in the repository, your own documents branch included (worktrees
   share refs). Builders are never told other builds exist. `$SE preflight` refuses
   hinting names and lists branches that give the game away.
2. **One prompt, word for word, for every builder and every round.** `$SE prompt`
   freezes it in `runs/builder-prompt.txt` the first time and refuses a silent change.
3. **Vary one thing per round**: a new spec version, or a design doc, or the builders.
4. **A builder's question is a finding.** Record it, do not answer it.
5. **Never change anything in a builder's worktree.** Read it. Run its checks through
   `$SE check`, which reports any tracked change so you can restore it.
6. **The rubric is frozen before a build is read**, from the documents alone.
7. **Reviewers read code**, one reviewer per slice across all builds. Every mark but
   `missing` and `unknown` carries a file and a line.
8. **You open the files behind the worst findings yourself** before reporting them.
9. **Say what was not run.** Scores are a reading of code. Mark every number that
   rests on it.
10. **Stop at every gate below.** Record a gate only with the owner's answer from this
    conversation, in their words. An old or general go-ahead is not an answer.
11. **Never merge.** Pull requests are opened for the owner to merge.
12. **Anything posted under the owner's name** (pull requests, issues, comments) goes
    through the `humanizer` skill first and carries no AI attribution. Follow the
    owner's own instructions file where it says more.
13. **Keep what the project marks internal out of issues, screenshots and briefs**
    (`confidential` in the config).

## The stops

| Gate | When | What the owner decides |
|---|---|---|
| `config` | after `init` | builders, models, what they are given, checks, ceilings |
| `plan` | after the plan | the plan's numbered decisions |
| `spec` (per round) | before a round is spent | reads the spec or its revision, and the design doc when there is one, says go |
| `round-start` (per round) | before any base is pushed or builder started | builders, what varies, the time and money a round may take |
| `decisions` (per round) | after the review | what only the owner can decide, in rounds of four questions |
| `next-step` (per round) | after the decisions | another round, the design pass, or stop |
| `design-decisions` | in the design pass | words, structure, what joins the release |
| `surplus` | before issues are filed | the list of issues |
| `base-pick` | after the comparison | which build to adopt |
| `worklist` | before fix agents start | the sorted work list, and the items that are theirs |
| `stack` | before anything is pushed or opened | the shape of the stack |
| `cleanup` | before anything is deleted | the list of what goes |

Record each with `$SE gate <name> [--round N] --answer "<their words>"`. The `spec`
gate records the hash of the committed spec and design doc, and `round-start` records
the builders. `$SE base` and `$SE start` refuse if either has changed since: ask again
and record the gate again. `$SE status` will not call a round closed until its
`decisions` and `next-step` gates are recorded. Between gates, work
without asking: freeze the rubric, score, calibrate, aggregate, draft.

Use the question tool for gates with choices, recommendation first. Make each question
stand on its own, since the owner may see only the question.

## Phases

Read the reference for a phase before starting it. Each ends at a gate or hands to the
next phase.

| Phase | Reference | Produces |
|---|---|---|
| `init` | `references/layout.md` | `docs/<feature>/spec-eval.json`, gate `config` |
| `plan`, `spec` | `references/plan-and-spec.md` | `PLAN.md`, mockups, `spec.md` as a PR |
| `round` | `references/round.md` | bases, builders running, the frozen rubric, the manifest |
| `score` | `references/score.md` | score files, `marks.csv`, `totals.json`, calibration, findings |
| `review` | `references/review-decide-revise.md` | `reviews/round-N.md`, `decisions.md`, the next spec as a PR |
| `design` | `references/design-pass.md` | `design.md`, its rubric, issues for the surplus |
| `pick`, `rectify` | `references/pick-and-rectify.md` | screenshots, a recommendation, a stack of PRs, a re-score |
| `write-up`, `cleanup` | `references/write-up-and-cleanup.md` | `process.md`, the inventory of what to remove |

The method, its rules and the two tests for stopping are in `references/method.md`.
Read it once at the start of a run.

The usual path:

```
init ─► plan ─► spec ─► round 1 ─► score ─► review ─► (revise, round 2 ...)
                                                 │ builds agree on behavior
                                                 ▼
                 design ─► a round with the design doc, one builder without it
                                                 │
                                                 ▼
                              pick ─► rectify ─► write-up ─► cleanup
```

A run that starts from a spec someone already wrote skips `plan` and `spec` and begins
at `init` then `round`.

## Picking up a run

Runs last days and your context will be summarized more than once. State lives in
files, so at the start of any session:

```sh
$SE status          # what exists, which gates are recorded, what is next
$SE gate --list     # the owner's answers so far
```

Then read the newest `reviews/round-N.md` and `runs/round-N/decisions.md` if they
exist. Do not rely on a summary for a number: recompute it.

## The dashboard

`docs/<feature>/runs/dashboard.html` is one self-contained page, rewritten by every
command that records something (`record-start`, `event`, `collect`, `check`,
`rubric freeze`, `aggregate`, `calibrate`) and by `$SE dashboard`. It tracks each
builder across rounds: conformance on each rubric, agreement between builders, lines
added and how much of that is tests, time, tool calls, tokens, cost, defects, paths
touched that the spec excludes, nudges and retries.

Give the owner its path whenever you stop at a gate. Two things feed it that no command
writes for you: `runs/round-N/defects.csv` (see `references/score.md`) and a `varies`
line in the manifest when the automatic one is not what you would say.

## What to tell the owner before a round

A round is hours of several agents and real money. Before `round-start`, say plainly:
how many builders, on what models, the ceiling per builder, that reviewers will cost
roughly a tenth of what the builders do, and that you will stop only at the gates. For
scale, one run of four builders on a 2,500-line spec took between one and a half and
ten hours a builder, and thirteen reviewers scored the four builds in about forty
minutes.

## Leaning on other skills

- `orchestration` and `orca-cli`: starting builders and fix agents, waking, sending.
  Load the orchestration guide before the first Orca command and follow it: never
  poll, never steer through a terminal, never rerun a failed start.
- `humanizer`: every pull request, issue and comment.
- `git-workflow` and `stacked-pr`: document PRs, and the stack in `rectify`.
- `codex-discussion`: a second opinion on a revision or a design decision, when the
  owner wants one.
