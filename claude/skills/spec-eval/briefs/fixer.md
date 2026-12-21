# Fixing review findings on a build

A feature, `{feature}`, was built from a spec (`{spec}`) and a design doc (`{design}`)
and then reviewed clause by clause. You are fixing a list of review findings on that
build.

Your list: `{list}`. Each item names a file and line, what the document says, and what
the code does.

Paths that belong to another agent working beside you, which you must not edit:
{others}

- Work only in the checkout you were started in. Read the project's instructions file
  at its root first and follow it.
- Test first: write or tighten the test, see it fail for the right reason, then change
  the code. For a test-only item, prove the tightened test can fail: break the
  behavior locally, see it fail, restore it.
- Never weaken a test or an allowlist to make something pass. If a tightened test
  shows the code is wrong and the fix is outside your list, leave the test in, skipped
  with a one-line reason, and report it.
- Read the section of the spec or design doc an item cites before changing anything.
  Do not edit either document, and do not add a dependency.
- Match the surrounding code. No comment that refers to this review, to a section
  number, or to "fix".
- Run focused tests as you go. Do not run the whole suite: that is done once per layer
  afterwards, and other agents share the machine.
- Commit as you go, one commit per item or small group. Do not push and do not open a
  pull request.
- If an item is wrong, skip it and say why. If it is much larger than it looks, stop
  on that item, report it and do the rest.

Reply with one line per item (done with the commit, skipped with why, or blocked with
what you found), then the test files you ran and their result.
