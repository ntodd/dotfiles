# Picking a base and turning it into the implementation

## Pick

The scores say which build conforms. They say nothing about how a page looks, because
reviewers read code and nobody opens a browser. Do that here, before the choice.

### The screenshots

One capture subagent per candidate, in parallel, each in that candidate's checkout,
each told to change nothing tracked:

```sh
$SE brief capture --round N --set label=<label> --set path=<worktree> \
    --set shots="<the list>" --out <scratch>/capture-<label>.md
```

Give every candidate the same list and the same file names: every admin page in its
main states at 1440x900, every page a customer's user sees at 1280x800, the three most
important again at 390x844 with a `-phone` suffix, and any generated document rendered
to an image. The project's way of getting pages with seeded state is
`screenshots.recipe` in the config. Write it there the first time you work it out.

Check `git -C <worktree> status --short` is empty before and after each capture.

Then lay them side by side, with the mockup first where there is one:

```sh
uvx --with pillow python -I ~/.claude/skills/spec-eval/scripts/montage.py \
    --out <scratch>/cmp mockup=<mockups dir> <label>=<dir> <label>=<dir>
```

Read every image yourself. The capture agents' notes on what raised an error or looked
broken are findings. None of them is in the rubric.

### The recommendation

Per candidate, from the round's files:

- conformance on behavior, tests and design rules (`totals.json`);
- defects by severity, and whether any is in code or only in tests;
- rows where this candidate conforms and another doesn't, each way
  (`$SE delta --round N a b --out <file>`: it is the list of what to port);
- size, commits (one per spec step maps onto a stack), and whether its own checks
  pass when you run them;
- what its report got right;
- what the screenshots showed.

Recommend one, say what to bring over from the others, and say what to fix in it
first. Name what the numbers can't see and how you checked it.

**Stop: gate `base-pick`.** The owner accepts or overrides.

## Rectify

### The shape

| Layer | Contents | Why separate |
|---|---|---|
| Base | The build's own commits, cherry-picked onto the trunk unchanged | It is the thing that was scored. A reviewer can trust the review's numbers for it |
| Server and tests | Behavior the review found wrong, and tests too weak to fail | Reviewable against the review, finding by finding |
| UI | The design rules it missed, and what the screenshots showed | Needs a browser and before and after images |
| Documents | The spec and design doc corrected where the answer is settled, and every decision the fix layers made | So the documents and the code agree when the stack merges |

The trial branch was cut from a base with the run's records removed, so a pull request
of the trial branch itself would delete them. Build the base layer from the trunk with
a cherry-pick of the build's commits.

### The work list

```sh
$SE short --round N --build <label> --out docs/<feature>/runs/stack/rows.csv
```

Add to those rows: the build's defects, the rows another build conforms to and this
one doesn't (`delta`), and what the screenshots showed. Sort each item before
assigning it:

- **Fix in code.**
- **The document is wrong.** If the existing code already does what the build did, or
  every build did the same thing, correct the document and leave the code.
- **Needs the owner.**
- **Not worth it.** A structural rule no build met, where the fix carries more risk
  than the inconsistency. Say so in the pull request.

**Stop: gate `worklist`.** Show the owner the sorted list and get answers on the items
that are theirs.

### Fix agents

One per layer, in parallel, as Orca workers, each in a new worktree cut from the base
branch (`--worktree new-child --base-branch <base layer branch>`), each with its own
copy of the dependencies:

```sh
$SE brief fixer --set list="<path to this agent's items>" --set others="<paths that are another agent's>"
```

Each item in an agent's list names the file and line, what the document says, and what
the code does. Where an item needs a decision, make it in the prompt and write it in
the documents layer. Give the tests agent a reference build to read where another
build pins a clause properly.

The UI agent also gets the side-by-side images, the script that made them, and a
second part to its list: after the known defects, regenerate the shots, compare every
page with the mockup and the other build, and fix what is visibly broken or less
finished, without adding a page, a setting, a field or an action.

### Your part

- **Read every diff.** Fix agents cover three of five endpoints, or over-correct. Send
  it back to the same agent.
- **Look at the final screenshots yourself.**
- **Stack the layers and expect small conflicts** in test files, where one agent
  renamed a test and another added one beside it. Keep both sides.
- **Run the project's full checks on each layer** after stacking, before pushing it.
- **Stop: gate `stack`** before anything is pushed or opened. Show the layers, their
  sizes and what each leaves out.
- Open the stack with the `stacked-pr` skill, each description through `humanizer`:
  before and after images in the UI pull request, the base build's pages in the base
  pull request, and the "not worth it" items named where they belong.
- **Never merge.** The owner merges, bottom up.

### Re-score

Score the rows the base fell short on against the top of the stack, with one subagent.
Give it the scorer brief for the marks and the method, and tell it these three things
override the brief's output section: its rows are `runs/stack/rows.csv` (every row, in
order), the one build to read is the checkout of the top of the stack, and it writes a
single file, `runs/stack/after.csv`, with header `slice,id,mark,where,note`:

```sh
$SE after --round N --build <label> --file docs/<feature>/runs/stack/after.csv
```

That is the measured "after". It counts every row the build was short on, including
any the re-score skipped. Report what is still short and why.

### What it cost once

Three fix agents for 24, 38 and 57 minutes, 1.4M tokens. Two capture agents, 0.5M,
about twelve minutes each for 28 shots. Three test-file conflicts. Four pull requests,
the largest fix layer 1,165 lines on a 23,070-line base.
