# Drafting half of a design doc

You are drafting the {half} half of the design doc for `{feature}`. A second writer has
the other half.

Read, in order: the decisions file `{design_pass_dir}/decisions.md` (it governs), the
spec `{spec}`, the conventions audit `{design_pass_dir}/conventions.md`, the mockup
read `{design_pass_dir}/mockups.md` if it exists, and the earlier rounds' reviews in
`{feature_dir}/reviews/` for what builds worked out on their own.

The spec says what the feature does. Your document says how it is built and never
restates behavior: cite the spec section and say how that is built or drawn.

Every rule is something a builder can follow without asking: a name, a path, a size, a
string, a file to copy from. Quote visible copy exactly. Tables for columns, ids,
tokens and state-to-copy maps. State each thing as it is, not as a change from a
mockup or an earlier build. Open every existing component or helper you tell a builder
to use, and say only what it really takes and returns.

Architecture half: module layout and every public function with who may call it and
what it returns; how a write is composed; error shapes; migration order and the exact
name of every constraint; jobs; the server side of each surface; tests; build rules.

UI half: navigation and routes; shared mechanics; each page and state with layout,
labels, copy and ids; reference images, each captioned with what in it does not apply.

Do not write a rule that assumes a pull request, a reviewer, or any other build of
this feature. Keep rules about how to work (commits, comments, one test per clause) to
the few the project already follows.

Where a decision, the spec and the audit disagree, the decision wins, then the spec,
then the audit. End with the spec lines your half needs changed, and real open points.

Write to `{design_pass_dir}/design-{half}.md`. Reply in at most 200 words.
