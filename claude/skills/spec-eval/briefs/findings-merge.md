# Merging the slice reports of one round

Reviewers each scored one slice of a rubric across several builds of `{spec}` and
wrote a report beside their score files. Merge those reports into one findings file.
Do not re-score anything and do not open the builds.

Read every `{scores_dir}/*.md`, `{round_dir}/shape.md` if it exists, and the builders'
reports in `{round_dir}/reports/`.

Write `{round_dir}/findings.md` with these sections:

1. **Defects**, one table: build | severity | what | path:line | how sure | reported
   by (slice). Merge duplicates and note when two reviewers found the same thing
   independently.
2. **Where the builds differ and the documents do not decide**: the question, each
   build's answer, the slices that raised it.
3. **What every build did that the documents do not say.**
4. **Problems in the documents**, each with the quoted sentence, sorted as: a wrong
   statement about the existing code; two sentences that disagree; a point left open;
   a testing clause that cannot be tested as written; an instruction a builder could
   not follow.
5. **Rows that could not be marked as written.**
6. **Earlier findings revisited.**
7. **What each builder's report raised**, and whether the reviewers bear it out.

Also write `{round_dir}/defects.csv` from section 1, header
`build,severity,what,where,cause,confidence`. `severity` is one of critical, high,
medium, low. `cause` is `spec` when the build did what the document told it and the
document was wrong, otherwise `build`.

Keep every file and line. Do not add findings of your own, and do not drop one because
it looks minor. Reply in at most 200 words: counts per section and the five findings
you would check first.
