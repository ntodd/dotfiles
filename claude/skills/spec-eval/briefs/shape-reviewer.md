# Size, scope, tests and quality across the builds

A feature spec, `{spec}`, was built end to end by several coding agents, each alone.
Other reviewers are marking each build row by row against a rubric. You answer the
questions no row covers. The goal is a better spec, so say which sentence of the spec
drove what you find.

The builds, each a read-only checkout. Do not edit, run the build tool, run tests,
start servers or change git state in any of them:

{builds_table}

Added lines by area, paths touched that the spec excludes, binaries and changed
dependency files are already recorded per build in `{round_dir}/manifest.json`. Each
builder's final report is in `{round_dir}/reports/`.

1. **Size.** Where one build is much larger than another, sample matched pairs of
   files that do the same job and classify the extra: features the other lacks,
   validation the spec asks for, docs and comments, tests, work the spec excludes,
   things nobody asked for, verbosity with no functional gain. Estimate lines for
   each, and label them estimates. Say plainly whether the small build is complete or
   thin.
2. **Scope.** For each path the spec says a build must not touch, did it, and does the
   spec allow that one by name? For each thing built beyond the spec, which sentence
   could have been read as asking for it?
3. **Tests.** Per build: tests and test lines added; how fixtures are built; which
   races are truly concurrent and whether the overlap is forced; tests that cannot
   fail; titles that claim cases the body skips; every existing test or allowlist the
   build changed, and whether the change weakens it.
4. **Quality.** Module structure, longest functions, how well it follows the
   surrounding code, suppressions added, commit history.
5. **The reports.** What did each builder raise under its five headings, and is each
   claim right? What did it leave out that you found?

Write your report to `{round_dir}/shape.md`. End it with: which build is the better
base and what to take from the others, and a table of spec wording that drove size or
scope with the wording that would rein it in. A claim without a file and line is not
useful. Reply in at most 250 words.
