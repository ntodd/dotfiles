# Scoring a round

No gate in this phase. Run it through without asking.

## 1. One reviewer per slice

```sh
$SE brief scorer --round N           # prints the path of the rendered brief
```

Start one subagent per slice in `runs/round-N/slices.json`, all in one message so they
run together, on `reviewers.model` from the config. Each prompt is short:

```text
Read <path to the rendered brief> first and follow it exactly.
Your slice: <slice>. Your row file: <rows dir>/<slice>.csv.
It covers these sections of the spec: <section numbers>. Start in: <directories>.
Builds to score: <labels>.
Open findings from the last round in your area: <ids and one line each, or "none">.
```

Collect every build before its reviewers start. The brief tells them which commit to
read, and `aggregate` checks their citations against that commit.

One reviewer covers a slice across every build, so the same eyes compare the builds.
Never one reviewer per build. Reviewers write their files as they go, so a long review
that dies loses one build at most.

A build that reports late goes to the same reviewers: continue each one with its
context (`SendMessage`), naming the new label, so one reader still covers the slice.

Add one more reviewer for what no row covers:

```sh
$SE brief shape-reviewer --round N
```

## 2. Validate and total

```sh
$SE aggregate --round N
```

It checks every score file has every row once, a valid mark, and a file and line where
one is required, and that the frozen rubric has not changed. It warns about citations
that do not resolve to a real line in the build: open a few of those. On a `FAIL`,
send the problem back to the reviewer that owns the slice and rerun. Do not fix a
reviewer's file yourself, and do not pass `--allow-incomplete` for a number you will
report.

It writes `marks.csv` and `totals.json`: conformance per build, rubric and slice,
kept rows and new or changed rows apart, and for every pair of builds the share of
rows both conform on and the share with the same mark.

## 3. Calibrate

Pick `calibration.slices` slice-and-build pairs: one of the largest slices, one with
the most marks short of `ok`, one from the tests rubric. Score each again with a fresh
subagent on `calibration.model`, which must not be the reviewers' model (a second
reading by the same model checks less). Give it none of your context, so not a fork.
Use the same brief with the output directory changed:

```sh
$SE brief scorer --round N --out <scratch>/scorer-second.md \
    --set scores_dir="$(pwd)/docs/<feature>/runs/round-N/calibration"
$SE calibrate --round N
```

`$SE calibrate` prints two numbers, per slice and overall:

- **Same mark**, the share of marks the two reviewers agree on, says how markable the
  rubric is. Read `calibration/differences.csv`: a slice where the two reviewers
  disagree a lot usually has rows that cannot be marked as written, which is a finding
  about the rubric.
- **Net shift**, the rows the second reviewer marked `ok` and the first didn't, minus
  the reverse, in points of conformance. It is how far a total moves when someone else
  reads the same code.

Neither is a margin on the gap between two builds in one round. One reviewer marks a
slice for every build, so its strictness falls on all of them equally, and a 10%
disagreement per mark says nothing about a 3-point gap in the totals. Compare this way:

- **Between builds in one round:** `$SE aggregate` prints, for each pair, how many
  slices each scores higher on and how many are tied. A gap counts when it points the
  same way in every slice. When the slices split both ways, call the builds level on
  that rubric and name the slices each one leads.
- **Between rounds, or a builder against itself:** the reviewers changed, so a change
  no larger than the net shift is what a different reader would have moved it by.

Report both numbers with every score.

## 4. Merge the reports

Thirteen slice reports are too much to read cold. One more subagent merges them:

```sh
$SE brief findings-merge --round N
```

It writes `runs/round-N/findings.md` and a draft `defects.csv`.

## 5. Check the worst yourself

Before anything is reported:

- Open the file and line behind every defect rated high or critical, and the three
  most consequential findings about the spec. Remove what does not hold. Mark what you
  could not confirm.
- Fix `defects.csv` to match: `build,severity,what,where,cause,confidence`, with
  `cause` either `spec` or `build`. The dashboard and the stop test read it.
- A finding two reviewers reached independently is its own check. Say so.

```sh
$SE dashboard
$SE stop-test --round N
```

## What it costs

In one run, thirteen reviewers on a cheaper model scored four builds on three rubrics
(8,556 marks) for about 8M tokens and forty minutes. Calibrating three slices on the
driver's model cost a tenth of that and matched on 96% of 491 marks, with disagreement
in both directions. Rubric writers cost about 1M.
