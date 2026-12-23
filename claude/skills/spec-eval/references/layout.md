# Files, config and formats

## Where things live

```
docs/<feature>/
  spec-eval.json          the run's config (never reaches a builder)
  spec.md                 what the feature does
  design.md               how it is built, once the builds agree on behavior
  mockups/                reference images or pages
  rubric/                 behavior.csv, tests.csv, design.csv: fixed from round 1
  reviews/round-<n>.md    the review of each round
  process.md              the write-up of the run
  runs/
    dashboard.html        rewritten by the tool: a summary tab, then a tab per round with its screenshots and reports
    gates.json            the owner's answers at each stop
    builder-prompt.txt    the one prompt, frozen at round 1
    round-<n>/
      manifest.json       builders, bases, hashes, prompts, events, size, cost, totals
      prompts/            the prompt as each builder received it
      rubric/             the rubric as frozen for this round
      rows/, slices.json  the rubric cut into reviewer-sized slices
      scores/             <slice>.<build>.csv and <slice>.md from each reviewer
      calibration/        the slices scored a second time
      marks.csv           every mark of the round in one file
      totals.json         every total
      defects.csv         defects found by reading, checked by the driver
      findings.md         the slice reports merged
      reports/            each builder's final report
      screenshots/<label>/ the round's pages from each build, the names from screenshots.shots_file
      decisions.md        every question, option and answer
    design-pass/          the conventions audit and the mockup read
    stack/                the work list and the re-score of the adopted build
```

Scratch (briefs, start receipts, check logs, screenshots in progress) goes under
`~/.cache/spec-eval/<repo>/<feature>/`, which survives a reboot. Nothing a later step
needs stays only there.

The driver works in its own checkout on a documents branch, one pull request per
revision, named for the feature and nothing else (`task/<feature>-docs-2`, never
"round" or "eval": every worktree can list every branch). The owner reads each round's
records and revision there.

Do not merge those pull requests until the run ends. A builder's base is the trunk
plus the documents it is given, with the run's records removed. If the records are
already on the trunk, that removal is a commit the builder can read. `preflight` warns
when it sees this. Merge the spec alone if the trunk needs it sooner.

The plan and its mockups live in `docs/<feature>/plan/` and never reach a builder.
`docs/<feature>/mockups/` holds only the reference images the design doc cites.

## `init`

```sh
$SE init --feature <name>            # writes docs/<name>/spec-eval.json
```

It fills in the trunk and, when `ORCA_CLI_COMMAND` is set, the Orca CLI path and the
repo id. Then fill the rest with the owner, read it back to them, and record the gate:

| Key | Meaning |
|---|---|
| `builders[]` | `label` (stable across rounds: it is how a builder is compared with itself; lowercase letters, digits, hyphens), `name` (the worktree name, neutral, and new every round since earlier builds are kept), `agent` (an Orca agent id), `model`, `effort`, `gets` (`spec` or `spec+design`), optional `harness` (`claude`, `codex`, `omp`) when the agent id doesn't say |
| `builder_docs` | paths under the feature directory a builder is given. Everything else there is removed from its base |
| `design_only` | the subset a spec-only builder does not get |
| `also_remove` | other paths removed from every base, such as a directory describing this process |
| `excluded_paths` | the spec's must-not-touch list, as paths or globs. Copy it from the spec each round |
| `areas[]` | `name` and `match` globs, first match wins: how added lines are sorted. Fit them to the project (separate the web layer from the core if it has one) |
| `dependency_files` | manifests and lockfiles to flag when changed |
| `checks[]` | `name`, `cmd`, `timeout_min`: the project's own gates, run by the driver in each worktree |
| `nudge` | the one sentence and the cap |
| `ceilings` | what the owner agreed a round may cost |
| `reviewers.model`, `reviewers.slice_rows` | the model reviewers run on, and the size of a slice |
| `calibration.slices`, `calibration.model` | how many slice-and-build pairs to score twice, and on which model. It must differ from `reviewers.model` |
| `min_free_gb` | free disk required before a round |
| `confidential` | what must stay out of issues, screenshots and briefs |
| `screenshots.recipe` | how to get pages with seeded state in this project, for `pick` |
| `base_prefix`, `base_commit_message` | the base branches' name prefix and commit message. Keep both dull |
| `orca.cli`, `orca.repo`, `orca.setup`, `orca.task_title` | the Orca executable, `id:<repoId>`, the setup policy for new worktrees, and the title a builder's task carries (the feature's name by default) |

Names: a builder sees its own branch and worktree name. Use the feature and a neutral
word (`<feature>-oak`, `<feature>-elm`). Never the model, a letter that implies an
order, or anything `preflight` rejects.

## Formats

**Rubric** (`rubric/<name>.csv`): columns `id`, `clause` (or `rule`), `section`, and
optionally `area`, `status` (`kept`, `new`, `changed`), `how_to_check`, `note`. Ids are
unique within an area. One checkable fact per row. `behavior` rows carry an `area`,
which becomes the slice.

**Score file** (`scores/<slice>.<build>.csv`): header exactly `id,mark,where,note`,
one line per row of `rows/<slice>.csv`, same ids. `mark` is `ok`, `partial`,
`contradicts`, `missing` or `unknown`. `where` is `path:line` in that build and is
required for every mark but `missing` and `unknown`. `aggregate` rejects a file that
breaks any of this, and warns about citations that do not resolve to a real line.

**Defects** (`defects.csv`): header `build,severity,what,where,cause,confidence`.
`severity` is `critical`, `high`, `medium` or `low`. `cause` is `spec` or `build`.

**Re-score** (for `$SE after`): header `slice,id,mark,where,note`, one line per row
of the file `$SE short` wrote.

## Commands at a glance

| Command | Does |
|---|---|
| `init`, `status`, `gate` | set up, see where the run stands, record the owner's answers |
| `preflight`, `base`, `prompt`, `start`, `record-start`, `verify-start` | everything before a builder runs |
| `event`, `collect`, `check` | everything while and after it runs |
| `rubric check`, `rubric freeze` | validate the rubric; snapshot it and cut the slices |
| `brief <name>` | render an agent brief with this run's paths |
| `aggregate`, `calibrate`, `stop-test`, `trend` | every total |
| `short`, `delta`, `after` | the work list for an adopted build, and its re-score |
| `dashboard`, `cleanup` | the page; the inventory of what a run left behind |
