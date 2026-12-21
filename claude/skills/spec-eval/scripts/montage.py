#!/usr/bin/env python3
"""Lay screenshots from several directories side by side, one image per file name.

    uvx --with pillow python -I montage.py --out DIR label=DIR [label=DIR ...]
        [--map name=other-name ...] [--width 860] [--max-height 1300]

Files are matched by name across the directories. `--map a=b` says the file `a.png` in
later directories is `b.png` in the first one (mockups are often named differently).
A file missing from a directory is left out of that image.
"""
import argparse
import os
import sys

from PIL import Image, ImageDraw


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dirs", nargs="+", metavar="label=DIR")
    ap.add_argument("--out", required=True)
    ap.add_argument("--map", action="append", default=[], metavar="name=other")
    ap.add_argument("--width", type=int, default=860)
    ap.add_argument("--max-height", type=int, default=1300)
    a = ap.parse_args()
    cols = [d.split("=", 1) for d in a.dirs]
    if any(len(c) != 2 for c in cols):
        sys.exit("each directory is given as label=DIR")
    alias = dict(m.split("=", 1) for m in a.map)
    names = sorted({f for _, d in cols[1:] or cols for f in os.listdir(d) if f.lower().endswith(".png")})
    os.makedirs(a.out, exist_ok=True)
    made = 0
    for f in names:
        stem = f[:-4]
        phone = stem.endswith("-phone")
        w = 420 if phone else a.width
        panels = []
        for i, (label, d) in enumerate(cols):
            p = os.path.join(d, (alias.get(stem, stem) + ".png") if i == 0 and len(cols) > 1 else f)
            if not os.path.exists(p):
                continue
            im = Image.open(p).convert("RGB")
            im = im.resize((w, max(1, int(im.height * w / im.width))))
            if im.height > a.max_height:
                im = im.crop((0, 0, w, a.max_height))
            c = Image.new("RGB", (w, im.height + 26), "white")
            c.paste(im, (0, 26))
            ImageDraw.Draw(c).text((6, 6), label.upper(), fill="black")
            panels.append(c)
        if len(panels) < 2:
            continue
        out = Image.new("RGB", (sum(p.width for p in panels) + 8 * (len(panels) - 1), max(p.height for p in panels)), "#888888")
        x = 0
        for p in panels:
            out.paste(p, (x, 0))
            x += p.width + 8
        out.save(os.path.join(a.out, f))
        made += 1
    print(f"{made} images in {a.out}")


if __name__ == "__main__":
    main()
