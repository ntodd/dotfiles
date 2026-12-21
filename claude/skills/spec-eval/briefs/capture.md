# Capturing screenshots of one build

Capture a fixed set of screenshots of `{feature}` from one checkout, so they can be
laid side by side with another build's and with the design mockups. I only need the
image files and a short note. Do not review the code.

Checkout: `{path}` (label `{label}`). Do NOT change tracked files, commit, stash,
switch branches or run a formatter. Scripts go under `{scratch}/work-{label}/`,
screenshots under `{scratch}/shots/{label}/`.

How to get pages with seeded state in this project: {recipe}

If the builder left its own browser-check scripts in the checkout, read them first.

Shots, with exactly these file names: {shots}

Must stay out of every screenshot: {confidential}

Time-box: if one shot resists three attempts, skip it and say so. Run
`git -C {path} status --short` at the start and the end, and say if it changed.

Reply in at most 200 words: files written, files skipped and why, and anything visibly
broken or that raised an error while you drove the pages. Leave the scripts in place
and name the one command that regenerates everything.
