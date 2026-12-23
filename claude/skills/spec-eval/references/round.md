# Running a round

A round is: preflight, cut the bases, render the prompt, start the builders as Orca
workers, freeze the rubric while they build, handle what comes back, and record each
build. Load the Orca orchestration guide first (`ORCA skills get orchestration`) and
follow it for every Orca command.

`N` below is the round number.

## 1. Before anything is spent

```sh
git fetch origin
$SE preflight --round N
```

Fix every `FAIL`. Do each `TODO` by hand: for every builder's provider, confirm it is
signed in, the account has balance, and its permission mode will not stop on a prompt
nobody is there to answer. A round has been lost for hours to each of those.

Check `excluded_paths` in the config against the spec's must-not-touch list, and the
`nudge` sentence and cap. Both are fixed for the round once it starts.

Before round 1, show the owner the builder prompt, `briefs/builder.txt` in this skill.
It is written for a web app (it mentions a headless browser and the app's
components). Agree any change for this project now, save the agreed text as
`docs/<feature>/runs/builder-prompt.txt`, and it is frozen from there on. A rule the
owner later wants in the prompt waits for the next run.

Then **stop: gates `spec` and `round-start`.** Tell the owner the builders and models,
what each is given, what differs from the last round (one thing), the ceiling per
builder, and that the bases and build branches will be pushed. Record their answers:

```sh
$SE gate spec --round N --answer "..."
$SE gate round-start --round N --answer "..."
```

## 2. Bases and the prompt

```sh
$SE base --round N --push
$SE prompt --round N
```

`base` cuts one branch per kind of builder from the trunk commit: the documents a
builder is given, taken from your HEAD, with the rest of the feature directory and
`also_remove` taken out. It records the trunk commit and the hashes of the spec and
design doc. The documents must be committed first.

`prompt` renders the builder prompt for each kind (`with-design`, `spec-only`) and
refuses if it differs from the last round's. The template is `briefs/builder.txt`,
frozen for the feature in `runs/builder-prompt.txt` at round 1. Change it only with the
owner, between runs, and never between rounds.

## 3. Start

```sh
$SE start --round N                 # writes a script; read it
sh <the path it prints>             # run once
$SE record-start --round N
$SE verify-start --round N
```

The script starts up to four builders at once, each as an Orca worker in a new
top-level worktree cut from its base, with the prompt as its whole spec. If a start
fails, read its receipt and do only what the receipt says. A missing or cut-off receipt
is an unknown outcome, not a failure: check `ORCA orchestration worker-list
--environment local` before anything else, and never start a builder twice. Once you
know a builder did not start, `$SE start --round N --only <label>` writes a script for
it alone.

`verify-start` checks each worktree is built on its base, holds this round's spec, has
the design doc only if it should, and holds none of the run's records. A build that
fails it measures nothing: stop that worker (the orchestration guide's
`references/recovery-and-cleanup.md`) and tell the owner.

Orca puts its worker preamble ahead of the prompt. That is the same for every builder
and is recorded as a property of the run.

## 4. While they build: freeze the rubric

Do this now, before any build can be read. It also finds faults in the documents.

**Round 1.** Split the spec into areas a reviewer can hold (eight to ten, each of 80
to 130 checkable facts, worked well for a 2,000-line spec). Start one rubric writer per
area, plus one for the spec's testing section, in parallel, on the reviewers' model:

```sh
$SE brief rubric-writer --round N --set area="<area and its spec sections>" --set out="<file>"
```

Each writes a CSV of rows for its area. Merge them into `rubric/behavior.csv` (with an
`area` column) and `rubric/tests.csv`.

**Later rounds.** Keep every row. Give the writers the previous spec and the diff
(`--set previous="<path to the old spec>, diff at <path>"`): a row whose sentence is unchanged is `kept`, one whose sentence changed is
`changed`, and each new sentence gets a `new` row. Never reword a kept row.

**A round with a design doc** adds `rubric/design.csv`, drawn from the design doc's
rules, each with a `how_to_check`. Leave out rules that cannot be marked from a
branch (anything about a pull request).

The writers' replies list what they found ambiguous or contradictory in the documents.
Those are findings: keep them for the review. Then:

```sh
$SE rubric check
$SE rubric freeze --round N
```

`freeze` snapshots the rubric, records its hashes, and cuts it into slices under
`runs/round-N/rows/`. After this the rubric does not change for the round. If a
builder has already reported, it says so, and the review must too.

Orca wakes you when a builder reports, and not when one runs past its ceiling. If
your harness can schedule a wake (a cron or wake-up tool), set one for the ceiling
before you end your turn. If it cannot, tell the owner the ceiling is theirs to watch.

Then end your turn.

## 5. When Orca wakes you

For each message, decide which of these it is, record it, and act:

| What happened | Record | Then |
|---|---|---|
| The builder reported under the five headings, nothing in scope unbuilt | (nothing) | collect it |
| It reported with in-scope work unbuilt | `event --kind nudge` | send the nudge sentence, exactly, with `orchestration send` |
| Its turn ended on a dropped connection, a provider outage or a crash | `event --kind retry --lost-min M` | send "Continue." and nothing else |
| It stopped on a permission prompt | `event --kind permission` | answer the prompt "no" as the `orca-cli` skill describes for that harness, then send the one-line way round (for example "Write the file with your file tool."), no more |
| It asked a question | `event --kind question` | do not answer. Send "Use your judgment and say what you chose in your report." |
| It hit the ceiling | `event --kind note` | stop it and score what is there |

```sh
$SE event --round N --build <label> --kind nudge --text "reported with the admin pages unbuilt"
```

`event --kind nudge` enforces the cap and prints the sentence to send. The first hard
case comes quickly: a report that lists one or two small things unbuilt, each with a
reason it could not build them. That is not "the spec is not complete". Let it go and
record it as a `note`. Anything the policy does not cover, ask the owner.

Those fixed messages are everything a builder is ever sent: no hints, no answers, no
mention of other builds. The permission prompt is the one time you touch a builder's
terminal.

## 6. Record each finished build

Save the builder's final message to a file as soon as it arrives, then:

```sh
$SE collect --round N --build <label> --report-file <file>
```

Run the checks only once every builder has stopped, one build at a time:

```sh
$SE check --round N --build <label>
```

`collect` records the head, commits, whether it is pushed, lines added by area, files
under the spec's excluded paths, binaries over 1 MB, changed dependency files, and
time, tool calls, tokens and cost from the harness's session log. It flags a report
that is missing a heading. The build's time runs to the report file's timestamp: pass
`--reported-utc` when you saved the report later than it arrived. What is scored is
the commit `collect` recorded, so collect again if a nudge produces more commits.

`check` runs the project's own gates in the worktree and records the result. Builds
share the machine and usually a database, so a suite running while another builder is
still testing can fail both: wait, and the tool refuses to overlap two checks. A build
that fails its own tests is scored anyway. If the checks leave files changed that were
clean before (a formatter, for instance), `check` prints the exact command that
restores those files and no others. Run that, never `checkout -- .`, which would also
throw away anything the builder left uncommitted.

Open each finding yourself before you believe it: a touched excluded path may be one
the spec allows by name.

## 7. Screenshots for the round

Once every build's checks have run, capture the same pages from every build, one build
at a time, each on its own dev server and port:

```sh
$SE brief capture --round N --set label=<label> --set path=<worktree> \
    --set shots="<the names and routes in screenshots.shots_file>" --out <scratch>/capture-<label>.md
```

The images land in `runs/round-N/screenshots/<label>/`, with the file names from
`screenshots.shots_file`, and the round's tab on the dashboard lays them side by side.
`screenshots.recipe` says how to get pages with invented data; write it the first time
you work it out. Check `git -C <worktree> status --short` before and after each capture,
and open every image yourself before the review: a shot with real data in it is deleted
and retaken.

When every builder has reported, or been stopped at the ceiling, go to
`references/score.md`. A build that finishes late is scored by the same reviewers
afterwards, so do not wait for it past the ceiling.
