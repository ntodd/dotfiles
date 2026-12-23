# The review, the owner's decisions, and the revision

## 1. Write the review

Write `docs/<feature>/reviews/round-N.md` yourself, from `findings.md`, the slice
reports, `totals.json`, the manifest, the rubric writers' notes and the builders'
reports. Compute, do not estimate: every number comes from `$SE aggregate`,
`$SE trend`, `$SE calibrate` or the manifest.

Open with a table of the builds (builder, what it was given, lines added, its own
checks) and short answers: did conformance improve, did the builds agree more, what
did not change, why one build is larger, and where each build leads and trails, from
`totals.json`, the slice-by-slice leads `$SE aggregate` prints, and `defects.csv`.

Don't name a base in a round review. The builds measure the spec, and the next round
builds from a revision. A base is picked in the pick phase, with the screenshots and
`$SE delta`, at the `base-pick` gate. A claim that goes against the numbers, such as
one reviewer's read of how a build is laid out, names its source and says why it
outweighs them.

Then sort every finding about the documents into exactly one of these, each with an id:

- **W. A wrong premise.** The spec describes the existing code wrongly. Table: what the
  spec says, what the code does, what happened in each build.
- **K. A contradiction.** Two clauses disagree.
- **U. Undecided.** The spec is silent or vague and the builds split. Table: the
  question, each build's answer. Star the ones a person using the product would see.
- **N. Agreed and unstated.** Every build did it and the spec doesn't say it.
- **T. Testing.** Clauses that cannot be tested as written, tests that cannot fail,
  checks satisfied by adding a name to a list, infrastructure the spec doesn't name.
- **R. Instructions to the builder.** What was followed, what was not, where the spec
  invited work it meant to exclude.

Then: defects by build with severity and location; size and scope (what each build's
extra lines are, and every path it touched that the spec excludes); what each
builder's report got right and missed; how many of last round's open points are
closed, narrowed or open; the calibration's agreement and net shift; and what was not
run.

End with what the next version of the spec needs, in the order you would walk it, and
the result of the stop test with your recommendation: another round, the design pass,
or stop.

State as fact only what a reviewer verified by reading or you checked yourself.

## 2. Decide with the owner

**Stop: gate `decisions`.** This is the step that cannot be automated, so make it
cheap.

Ask only what is the owner's to decide: what a person using the product would see,
what costs money or time, and matters of taste. For everything else take
the answer one of the builds already got right, and list those at the end for a veto.

- Ask in rounds of four multiple-choice questions.
- For each: say what the builds did, give two to four options with what each costs,
  and put the one you recommend first, marked.
- Make each question stand on its own.
- When an answer is free text, follow it, and ask one follow-up if it is ambiguous.

Sort every rule into the document it belongs in before writing it down: the spec
(behavior, contracts, decisions, scope and exclusions), the design doc (how it is
built, layouts, names, UI and test conventions), or the builder prompt (process). The
prompt is frozen for the run, so a rule that belongs there is written down for the
next run and changes nothing in this one.

Write `runs/round-N/decisions.md`: every question, the options, the answer and the
date, then the calls you made without asking. Record the gate with a one-line summary.

Where the owner does not take the recommendation, the answer usually carries something
you could not have known. Write that down too.

Then **stop: gate `next-step`.** Show the stop test and the dashboard and ask: another
round on a revised spec, the design pass, or stop here.

## 3. Revise the spec

In this order:

1. **Wrong premises.** For each, open the code, write the true fact into the section
   that says what exists today, and rewrite every clause that rested on the old one.
   Verify each fact with a command before you write it.
2. **Contradictions.** Apply the decision, and change both clauses.
3. **Undecided points.** Write the decision where a builder will meet it, and add it to
   the decisions section with the date.
4. **Agreements.** Write in what every build did unasked.
5. **The testing section.** Give each clause a setup where the outcome alone wouldn't
   show it. Split a clause that tests two things. Add a clause for each new decision.
6. **Scope.** Keep the list of what a build must not touch at the top, as paths.

Change contracts only where a decision says so. Where the builds already agree with
the spec, leave the words alone: a reworded sentence is a changed rubric row, and it
can no longer be compared across rounds.

Keep to what the feature does. Move anything about how it is built into notes for the
design doc.

Update the status line with the version, the date and what changed. Check the result
for references that no longer resolve. Update `excluded_paths` in the config if the
spec's list changed. List every call you made without asking.

Open the revision as a pull request with the round's records (through `humanizer`).
Then **stop: gate `spec` for round N+1.** The owner reads the revision before the next
round is spent on it.

## Comparing rounds

Every round is scored on the one rubric, so earlier builds are never scored again.
Compare a builder with itself on the rows marked `kept` (`$SE trend`, and the
dashboard's "only rows unchanged" switch). Rows that are `new` or `changed` have no
earlier mark, and conformance on them measures the spec as much as the builder: report
the two groups apart.
