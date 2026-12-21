# Writing up what the mockup has beyond the spec

Write an issue-ready description, with screenshots, of every feature the mockup of
`{feature}` has that the spec, `{spec}`, does not build. Group small related ideas into
one issue. Keep large features separate. Skip demo aids.

For each, write a file under `{design_pass_dir}/surplus/` with the title on line 1 and
these headings:

- **What it is.**
- **How it works in the mockup**: pages, flow, every control and state, exact copy,
  then endpoints, payload shapes, stored records, rules and calculations, with file
  paths.
- **Where the spec stands**: the clause that leaves it out, and what in the first
  release it would build on.
- **What it would take.**
- **Open questions** (real ones only).

Plain, factual prose. At least one screenshot each, at most six, under 400 KB.

Must stay out of every file and screenshot: {confidential}

Also write `{design_pass_dir}/surplus/INDEX.md`: number, title, size, the clause that
defers it, dependencies between them, and what you judged not worth an issue and why.

Do not file anything. Reply with the index path and the count.
