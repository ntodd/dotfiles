# The write-up and the cleanup

## Write up the run

Write `docs/<feature>/process.md` from the manifests, `marks.csv`, `totals.json` and
the decision logs, not from memory:

1. A timeline: each step, when, who ran it, what it produced, how long it took.
2. Results per round on the fixed rubric: conformance per builder and slice,
   contradictions, agreement between builders, tests pinned, defects by severity,
   scope. For the same builder across rounds, the change (`$SE trend`).
3. What each revision of the spec fixed, by kind of fault (wrong premise,
   contradiction, silence), with the count of each and one example.
4. Cost: per build (time, tool calls, tokens, money where the log has it), per review,
   and the owner's (questions answered, how many took the recommendation).
5. What did not change between rounds, and whether it is the builder or the spec.
6. What you could not measure and why.
7. What went wrong, and what to do differently next time.

Give numbers with their denominators. Mark every number that rests on reading code
without running it. Do not claim an effect the data cannot separate from another: when
two things changed in one round, say so and do not split the gain between them.

Link the dashboard from it. If the owner wants a version for people who weren't there,
write it second and shorter: one table of the headline numbers across rounds, the
findings nobody expected, where the gain came from, what it cost, what worked and what
didn't. Every number in it comes from a file it names.

Open it as a pull request, through `humanizer`.

## Clean up

```sh
$SE cleanup
```

It lists every round's workers, worktrees, build branches and base branches, the
scratch directory and the project's own notes (`cleanup_notes`), with the command for
each. It runs none of them.

**Stop: gate `cleanup`.** Show the owner the list and ask what to keep. Then:

- Tag any build worth keeping before its branch goes.
- Remove worktrees through Orca, not with `git worktree remove`.
- Delete the build and base branches, local and remote.
- Drop what outlives a worktree in this project: per-worktree databases, build
  caches, uploaded files. Write what you find into `cleanup_notes` for next time.
- Leave the adopted build's stack and the documents branch alone.

Deleting a branch or a database cannot be undone. Do exactly what the owner approved
and report what was removed.
