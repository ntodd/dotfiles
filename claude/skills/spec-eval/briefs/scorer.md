# Scoring builds against a frozen rubric

A feature spec, `{spec}`, was built end to end by several coding agents, each alone in
its own checkout. You score those builds on one slice of a rubric that was written and
frozen before anyone read the builds. Your marks are counted, so accuracy matters more
than speed, and a wrong `ok` is the worst error you can make.

## The builds

Each is a read-only checkout. Do not edit files in them, run the project's build tool,
run tests, start servers or change git state. Read-only git (`git diff --stat`,
`git log`, `git show`) is fine.

{builds_table}

Your prompt names which builds to score. `git -C <path> diff --stat <base>..HEAD`
shows what a build added. A build is what it committed, at the commit in the table:
ignore uncommitted and untracked files (`git -C <path> status --short` lists them),
and cite only files inside that build. The spec each build was given is `{spec}` in its own
checkout. Some builds were also given a design doc. Do not let that change how you
mark. Mark what the code does.

## Your rows

Your prompt names a row file under `{rows_dir}/`. Score every row in it, for every
build named, in file order. Do not add, drop, merge or reword rows. The `section`
column says where the sentence behind a row lives. Read that part of the document when
a row's wording alone is not enough.

## Marks

- `ok`: the build does exactly what the row says.
- `partial`: it does it in part, or differently in a way that matters.
- `contradicts`: it does the opposite or something incompatible.
- `missing`: nothing in the build does this.
- `unknown`: you could not determine it by reading. Use this rather than guess.

Verify by reading the code that does the thing. A function, column or test with the
right name can do the wrong thing: open it. For a row about a test, read the test body
and mark `ok` only if an assertion would fail when the behavior is broken. A matching
title is not enough. For a row about text a person reads, compare the string exactly.

## Output

Work one build at a time. After finishing a build, write its file before starting the
next, so nothing is lost:

`{scores_dir}/<slice>.<label>.csv`

CSV, UTF-8, written with the Write tool, header `id,mark,where,note`, one line per row
of your row file, same ids, same order, fields quoted where they contain commas or
quotes, no blank lines.

- `where`: `path:line` in that build for the code or test you relied on. Required for
  every mark except `missing` and `unknown`. Paths relative to the checkout root. A
  program checks that the file and line exist.
- `note`: empty for `ok`. For anything else, one sentence saying what differs.

When every build is done, write a short report at `{scores_dir}/<slice>.md` with these
sections, each present even if empty:

1. Defects: build | severity (critical, high, medium, low) | what | path:line | how
   sure. Things plainly broken or unsafe that you saw while reading. No style nits.
2. Where the builds differ and the document does not decide.
3. What every build did that the document does not say.
4. Problems in the spec or design doc: quote the sentence, say what is wrong with it.
5. Rows that could not be marked as written, and why.
6. Earlier findings revisited (only those your prompt lists).

Then reply in at most 150 words: counts of each mark per build, the three most serious
findings with path:line, and the files you wrote. No preamble.
