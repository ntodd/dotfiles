# The method

## What a round can find

Three kinds of fault in a spec, each fixed differently:

| Kind | What it looks like in the builds | Fix |
|---|---|---|
| **A wrong premise.** The spec describes the existing code wrongly | The build that follows the spec to the letter has the defect, and the one that noticed doesn't | Read the code, write the true fact into the spec, rewrite the clause |
| **A contradiction.** Two clauses disagree | Every build inherits it, or they split on which clause to believe | Decide, and change both |
| **Silence.** The spec leaves a point open | The builds split | Decide, usually by taking one build's answer |

A fourth thing is not a fault in the spec: **the layer below it.** Once builds agree on
behavior they still differ in how they are built and how pages look. That is a design
doc's job, and it is written after the builds agree, not before.

What a tighter spec does not change: how large each agent builds, how it tests, and
what it adds unasked. Those follow the agent. They are steered by the design doc and
the builder prompt, or not at all.

## Rules

**Running a round**

1. Preflight every build. Record the base commit and the hash of the spec before the
   builder starts, and refuse to start on a mismatch.
2. One prompt, word for word, for every builder and every round.
3. Vary one thing per round. To measure a design doc, one builder gets the spec alone.
4. Builders don't know. A builder works only from its own branch.
5. Branches, not pull requests. Pull requests are for documents.
6. A builder's question is a finding, recorded and not answered.
7. Decide the nudge before the first builder reports: one fixed sentence for "the spec
   is not complete", a cap per builder, every use recorded. A retry after a dropped
   connection or a provider outage is recorded separately and is not a nudge.
8. Check each provider's balance and the machine's disk first.

**Scoring**

9. One rubric, fixed, from the first round. Later rounds add rows only for what the
   spec gained, and mark them new.
10. One reviewer per slice across all builds, not one per build.
11. Reviewers read code. A function named right can do the wrong thing.
12. The driver checks the worst findings itself before reporting them.
13. Score a build that fails its own tests anyway, and record that it failed.
14. Say what was not run.
15. Write the round's rubric while the builds run, from the documents alone. Turning
    documents into checkable rows finds their inconsistencies before a build is read.
16. One score file per slice and build. A program checks every row is there once and
    computes every total.
17. Calibrate: score two or three slices a second time on another model.

**Revising**

18. Sort each finding by kind before fixing any.
19. Ground every statement about existing code with a command, in the first draft and
    in every revision.
20. Sort each rule into its document. The spec is what the feature does. The design
    doc is how it does it. The builder prompt is process.
21. Exclusions are paths, at the top of the spec.
22. Don't reword what works. Where the builds agree with the spec, leave the words.
23. Keep a decision log. The owner's answers are the cost of the process and the part
    that cannot be replayed.

**Designing**

24. Write the design doc after the builds agree on contracts.
25. Audit the app before prescribing its conventions.
26. Mockups are input, not the design. The spec wins. What the mockup has beyond the
    spec becomes issues.
27. Verify what the design doc ships (a template, a checksum) on the version the spec
    pins.
28. Run one builder without the design doc. It is the only way to put a number on what
    the document does.
29. Don't write rules that assume a pull request into a document a trial builder reads.
30. Ask for one test of the real thing behind every mock.

**Adopting a build**

31. Look before choosing. Screenshot every page of every candidate beside the mockups.
32. The chosen build goes up unchanged, and the fixes go on top, as a stack.
33. Sort each finding before fixing it. Some are the document's fault.
34. Re-score the rows the base fell short on against the top of the stack.

## What to measure

Per build, all of it on the dashboard:

| Measure | Where it comes from |
|---|---|
| Conformance | share of rubric rows marked `ok`, per rubric and slice (`aggregate`) |
| Contradictions | rows marked `contradicts` |
| Agreement | share of rows two builds both conform on, and share with the same mark |
| Tests | share of testing rows a test pins exactly |
| Defects | by severity, each with a cause: the spec or the build (`defects.csv`) |
| Scope | paths touched that the spec excludes, binaries, dependency files (`collect`) |
| Size | added lines by area (`collect`) |
| Cost | time, tool calls, tokens, money where the harness logs it (`collect`) |
| Report | did the builder's report say where the spec was silent, and was it right |

Per round: counts of wrong premises, contradictions and silences found; how many of
last round's open points closed; questions the owner answered and how many took the
recommendation; what the reviewers cost.

Two cautions:

- **A different model is a different instrument.** Compare the same builder across
  rounds.
- **Conformance to a row the old spec never stated measures the spec, not the
  builder.** `aggregate` reports kept rows and new or changed rows apart for that
  reason, and `trend` shows the kept rows.

## When to stop

Stop revising the spec and move to the design pass when, for every builder you would
ship:

- conformance is above 90% with contradictions in single figures (`$SE stop-test`);
- no high-severity defect traces to the spec;
- the builds return the same thing for every contract the spec writes out;
- what they still disagree on is how it is built or drawn.

Stop altogether when a round with the design doc brings the remaining disagreements to
a count the owner is content to leave to a reviewer. A further revision that would buy
a point or two is within the calibration's net shift, the distance a total moves when
another reviewer reads it, so a round can't measure it.
