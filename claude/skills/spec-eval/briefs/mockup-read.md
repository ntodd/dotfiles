# Turning a mockup into written design input

You are turning a working mockup of `{feature}` into written design input. The
document you feed will be followed by builders who never see the mockup.

The mockup is at `{mockups}`. It predates the spec, `{spec}`. Where they disagree, the
spec wins. It covers things the spec leaves for later: note them once and move on.

Must stay internal, out of every screenshot and every line you write: {confidential}

Read the code that builds each page, and take screenshots of every page and state into
`{design_pass_dir}/shots/`. Run the mockup only in a way that cannot touch the app or
its data. Then write `{design_pass_dir}/mockups.md`:

1. An inventory: each page or view, in scope, partly, or out of scope and by which
   clause of the spec.
2. Its design language as tokens, and each token against the app's own: same, close,
   or new.
3. One section per in-scope surface: layout, every column and field with its exact
   label, every button, badges, empty and loading states, what saves when. Then three
   lists: take from the mockup; spec wins (cite the clause, say what to do instead);
   mockup is silent (the spec requires it and the mockup has nothing).
4. The spec surfaces the mockup lacks, and which mockup patterns to design them from.
5. Structure worth copying, and logic that contradicts the spec and must not be
   copied.
6. Decisions for the owner: every place where the mockup, the spec's wording and the
   app's design system give visibly different results. Options, cost, a
   recommendation.

Reply in at most 250 words: counts for the inventory, the decisions that matter most,
and the path.
