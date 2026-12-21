# Auditing the app's conventions

You are auditing this app's conventions so a design doc can pin them for a new
feature, `{feature}`, whose spec is `{spec}`. Read only. The owner's direction: the new
pages and modules must fit what exists exactly.

Read the project's written rules first (its agent instructions file, contributor
guide and any design guide). Then find out, from the code as it is, what each
convention concretely is. For each item give: the convention as a one or two sentence
rule, the best one or two files to copy from (path:line), how consistently the code
follows it (count instances), and any competing pattern. If there is no settled
convention, say so and recommend one.

Cover: {cover}

If that list is empty, cover at least: list pages (paging, URL state, filters, empty
states); forms, tabs, settings pages, confirmations and flashes; routing and how a
role is refused; navigation; shared components and where they live; routes that return
a file; the DOM id scheme; CSS; the shape of a domain module (naming, arguments,
returns); authorization and what each check locks; transactions and audit; schemas and
migrations; background jobs; rate limits; the test layout, fixtures, every tripwire
test and what a new module must add to it, race and clock helpers, mocks; front-end
bundles and how one is registered.

Open the report with a table of every place where the spec or the written rules ask
for something the code does not do. End it with every convention as an imperative
one-liner a builder could follow, grouped by area.

Write the report to `{design_pass_dir}/conventions.md`. Reply in at most 250 words:
the count of conflicts, the five that matter most, and the path.
