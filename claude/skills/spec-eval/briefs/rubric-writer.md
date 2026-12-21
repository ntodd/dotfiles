# Writing rows for a scoring rubric

A feature spec, `{spec}`, is being built by coding agents, each alone. Each build will
be scored row by row against a rubric that is written and frozen before anyone reads a
build, so the scoring cannot drift toward what the builds happen to do. You are writing
one part of that rubric.

Rules:

- Work in `{driver_root}`, read only, except the output file named below.
- **Do not look at any build.** Do not open, list, grep or diff these checkouts or
  their branches:
{builder_worktrees}
  The rubric must be written from the documents alone.
- Do not run the project's build tool, tests or servers.

Your part: {area}

Materials: the spec `{spec}`; the design doc `{design}` if it exists and your part is
drawn from it; the existing rubric in `{rubric_dir}/` if there is one; the previous
version of the spec and the diff from it: {previous}.

If a rubric already exists for your part, keep every row exactly as it is. For each
row, compare the sentence it came from in the previous spec with the current one: mark
the row `kept` if the sentence still says the same thing, and `changed` if it does not
(then write the row to match the current sentence, with the old wording in `note`). Add
a `new` row for each fact the spec gained. Never drop a row without saying why in your
reply.

What makes a good row: one checkable fact about a build, stated so that a reviewer
reading the code can mark it `ok`, `partial`, `contradicts` or `missing` without
judging intent, and so that it can be marked for a build that never saw the document
it came from. Quote names, paths, strings and numbers exactly. One fact per row: split
a sentence that asserts two things. For a row from the testing section, the fact is
"a test asserts exactly this", with the setup the clause names. For a row from a
design doc, add how to check it. Leave out anything that cannot be seen in a branch,
such as a rule about a pull request.

Write CSV to `{out}` with the Write tool: UTF-8, fields quoted where they contain
commas or quotes, no blank lines, header:

`id,area,clause,section,status,note` (add `how_to_check` for rows from a design doc)

Ids are short, stable and unique within your part. `section` is where the sentence
lives in the document.

Then reply in at most 150 words: the row counts by status, the output path, and every
place you found the documents ambiguous or contradicting each other while writing
rows. Those are findings in their own right.
