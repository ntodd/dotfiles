#!/usr/bin/env -S python3 -I
"""spec-eval driver tool: the mechanical parts of testing a spec by building it.

Standard library only. It runs isolated (python3 -I), from the driver's checkout:

    ~/.claude/skills/spec-eval/scripts/se.py <command> [options]

Every number the process reports comes from this tool reading files, never from a
reviewer's own count. `se.py --help` lists the commands.
"""
import argparse
import collections
import csv
import datetime as dt
import fcntl
import glob
import hashlib
import json
import os
import re
import shlex
import signal
import shutil
import subprocess
import sys
import tempfile
import time

MARKS = ["ok", "partial", "contradicts", "missing", "unknown"]
NEEDS_WHERE = ("ok", "partial", "contradicts")
GATES = [
    "config", "plan", "spec", "round-start", "decisions", "next-step",
    "design-decisions", "surplus", "base-pick", "worklist", "stack", "cleanup",
]
HINT_WORDS = {
    "eval", "evals", "evaluation", "trial", "trials", "round", "rounds", "bench", "benchmark",
    "score", "scoring", "rubric", "control", "compare", "comparison", "experiment", "candidate",
    "contest", "versus", "vs", "spike", "attempt", "take",
}


def hints(name, extra=()):
    """Words in a branch or worktree name that would tell a builder it is being compared."""
    toks = [t for t in re.split(r"[^a-z0-9]+", name.lower()) if t]
    bad = [t for t in toks if t in HINT_WORDS or re.fullmatch(r"[rv]\d+", t)]
    return bad + [t for t in toks if t in {e.lower() for e in extra if e}]
REPORT_HEADINGS = [
    "## Where the spec was silent",
    "## Disagreements with the spec",
    "## Not built",
    "## Not verified",
    "## How I verified",
]
VARIANT_FILE = {"spec+design": "with-design", "spec": "spec-only"}
SKILL = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
HOME = os.path.expanduser("~")


# --------------------------------------------------------------------------- helpers

def die(msg, code=1):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(code)


def run(cmd, cwd=None, check=True, raw=False):
    p = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)
    if check and p.returncode:
        die(f"{' '.join(cmd)} (in {cwd or os.getcwd()}): {(p.stderr or p.stdout).strip()}")
    return p.stdout if raw else p.stdout.strip()


def porcelain(cwd, *paths):
    """`git status --porcelain` as {path: status}, unstripped so the first line parses."""
    out = run(["git", "status", "--porcelain", "--", *paths] if paths else ["git", "status", "--porcelain"], cwd=cwd, raw=True)
    return {l[3:].strip().strip('"'): l[:2] for l in out.splitlines() if len(l) > 3}


def ok(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True).returncode == 0


def git(*a, cwd=None, check=True):
    return run(["git", *a], cwd=cwd, check=check)


def now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def parse_utc(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha_file(path):
    with open(path, "rb") as f:
        return sha_bytes(f.read())


def blob(ref, path, cwd):
    p = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=cwd, capture_output=True)
    return p.stdout if p.returncode == 0 else None


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        return r.fieldnames or [], list(r)


def write_csv(path, header, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def glob_re(pat):
    out, i = "", 0
    while i < len(pat):
        if pat.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif pat.startswith("**", i):
            out += ".*"
            i += 2
        elif pat[i] == "*":
            out += "[^/]*"
            i += 1
        elif pat[i] == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(pat[i])
            i += 1
    return re.compile("^" + out + "$")


def matches(path, pats):
    for p in pats:
        p = p.rstrip("/")
        if path == p or path.startswith(p + "/") or glob_re(p).match(path):
            return True
    return False


def pct(a, n):
    return f"{100 * a / n:.1f}%" if n else "-"


# --------------------------------------------------------------------------- context

class Ctx:
    def __init__(self, args, need_round=False):
        self.root = git("rev-parse", "--show-toplevel")
        common = git("rev-parse", "--path-format=absolute", "--git-common-dir")
        self.repo_name = os.path.basename(os.path.dirname(common)) or "repo"
        self.cfg_path = self._find_config(getattr(args, "feature", None))
        with open(self.cfg_path) as f:
            self.cfg = json.load(f)
        self.feature = self.cfg["feature"]
        self.fdir = self.cfg.get("feature_dir", f"docs/{self.feature}")
        self.round = getattr(args, "round", None)
        if need_round and self.round is None:
            die("this command needs --round N")

    def _find_config(self, feature):
        if feature:
            cands = glob.glob(os.path.join(self.root, "**", feature, "spec-eval.json"), recursive=True)
        else:
            cands = glob.glob(os.path.join(self.root, "docs", "*", "spec-eval.json"))
        cands = [c for c in cands if "/node_modules/" not in c and "/deps/" not in c]
        if len(cands) != 1:
            die(
                "expected one spec-eval.json, found "
                + (", ".join(cands) or "none")
                + ". Run `se.py init --feature <name>` first, or pass --feature."
            )
        return cands[0]

    def lock(self):
        """One writer at a time per feature. Held until the process exits or unlock()."""
        d = os.path.join(HOME, ".cache", "spec-eval")
        os.makedirs(d, exist_ok=True)
        self._lock = open(os.path.join(d, f".{self.repo_name}.{self.feature}.lock"), "w")
        fcntl.flock(self._lock, fcntl.LOCK_EX)
        return self

    def unlock(self):
        fcntl.flock(self._lock, fcntl.LOCK_UN)

    def abs(self, *p):
        return os.path.join(self.root, self.fdir, *p)

    def rel(self, *p):
        return os.path.join(self.fdir, *p)

    def rdir(self, n=None):
        return self.abs("runs", f"round-{n if n is not None else self.round}")

    def scratch(self, *p):
        d = os.path.join(
            HOME, ".cache", "spec-eval", self.repo_name, self.feature,
            f"round-{self.round}" if self.round is not None else "feature", *p,
        )
        os.makedirs(d, exist_ok=True)
        return d

    def manifest_path(self, n=None):
        return os.path.join(self.rdir(n), "manifest.json")

    def manifest(self, n=None, must=True):
        p = self.manifest_path(n)
        if not os.path.exists(p):
            if must:
                die(f"no manifest at {p}. Run `se.py base --round {n or self.round}` first.")
            return None
        with open(p) as f:
            return json.load(f)

    def save(self, m, n=None):
        p = self.manifest_path(n)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = p + ".tmp"
        with open(tmp, "w") as f:
            json.dump(m, f, indent=1, ensure_ascii=False)
            f.write("\n")
        os.replace(tmp, p)

    def rounds(self):
        out = []
        for d in glob.glob(self.abs("runs", "round-*")):
            m = re.search(r"round-(\d+)$", d)
            if m:
                out.append(int(m.group(1)))
        return sorted(out)

    def gates(self):
        p = self.abs("runs", "gates.json")
        if not os.path.exists(p):
            return []
        with open(p) as f:
            return json.load(f)

    def has_gate(self, name, rnd=None):
        return any(g["gate"] == name and g.get("round") == rnd for g in self.gates())


def build_of(m, label):
    for b in m["builds"]:
        if b["label"] == label:
            return b
    die(f"no build '{label}' in the manifest (have: {', '.join(b['label'] for b in m['builds'])})")


def new_manifest(ctx):
    builds = []
    for b in ctx.cfg.get("builders", []):
        builds.append({
            "label": b["label"], "name": b["name"], "agent": b["agent"],
            "model": b.get("model"), "effort": b.get("effort"),
            "harness": b.get("harness") or harness_of(b["agent"]),
            "gets": b.get("gets", "spec"), "events": [], "nudges": 0,
        })
    nudge = ctx.cfg.get("nudge", {})
    return {
        "feature": ctx.feature, "round": ctx.round, "varies": None,
        "nudge_policy": {"sentence": nudge.get("sentence"), "cap": nudge.get("cap", 3)},
        "builds": builds,
    }


def harness_of(agent):
    a = agent.lower()
    if a.startswith("claude"):
        return "claude"
    if a.startswith("codex"):
        return "codex"
    if a in ("omp", "pi", "oh-my-pi"):
        return "omp"
    return a


# --------------------------------------------------------------------------- init

EXAMPLE = os.path.join(SKILL, "config.example.json")


def cmd_init(args):
    root = git("rev-parse", "--show-toplevel")
    fdir = args.dir or f"docs/{args.feature}"
    path = os.path.join(root, fdir, "spec-eval.json")
    if os.path.exists(path):
        die(f"{path} already exists")
    with open(EXAMPLE) as f:
        cfg = json.load(f)
    cfg["feature"] = args.feature
    cfg["feature_dir"] = fdir
    head = git("symbolic-ref", "--short", "refs/remotes/origin/HEAD", check=False)
    cfg["trunk"] = head.split("/", 1)[1] if "/" in head else "main"
    cfg["base_prefix"] = f"{args.feature}-docs"
    for b in cfg["builders"]:
        b["name"] = b["name"].replace("FEATURE", args.feature)
    orca = os.environ.get("ORCA_CLI_COMMAND")
    if orca:
        cfg["orca"]["cli"] = orca
        common = git("rev-parse", "--path-format=absolute", "--git-common-dir")
        main_root = os.path.dirname(common)
        p = subprocess.run([orca, "repo", "list", "--json"], text=True, capture_output=True)
        try:
            for r in json.loads(p.stdout)["result"]["repos"]:
                if os.path.realpath(r["path"]) == os.path.realpath(main_root):
                    cfg["orca"]["repo"] = f"id:{r['id']}"
        except (ValueError, KeyError):
            pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(cfg, f, indent=1)
        f.write("\n")
    print(f"wrote {path}")
    print("Fill in with the owner: builders, builder_docs, excluded_paths, areas, checks.")
    if not cfg["orca"].get("repo"):
        print("orca.repo is empty: set it from `ORCA repo list --json` (id:<repoId>).")


# --------------------------------------------------------------------------- gates and status

def builders_sig(bs):
    return sorted([b.get("label"), b.get("name"), b.get("agent"), b.get("model") or None, b.get("effort") or None, b.get("gets", "spec")] for b in bs)


def check_gates(ctx, spec_sha, design_sha, builds, need=True):
    """The owner approved an exact spec, design doc and set of builders. Refuse anything else."""
    def last(name):
        gs = [g for g in ctx.gates() if g["gate"] == name and g.get("round") == ctx.round]
        return gs[-1] if gs else None

    sg, rg = last("spec"), last("round-start")
    for name, g in (("spec", sg), ("round-start", rg)):
        if g is None and need:
            die(f"gate '{name}' is not recorded for round {ctx.round}. Stop and ask the owner; record their answer with `se.py gate {name} --round {ctx.round} --answer ...`")
    if sg and "spec_sha256" in sg and (sg["spec_sha256"] != spec_sha or sg.get("design_sha256") != design_sha):
        die(f"the spec or design doc has changed since the owner's 'spec' gate for round {ctx.round}. They read a different text: ask again and record the gate again.")
    if rg and "builders" in rg and rg["builders"] != builders_sig(builds):
        die(f"the builders have changed since the owner's 'round-start' gate for round {ctx.round}. Ask again and record the gate again.")


def cmd_gate(args):
    ctx = Ctx(args)
    if args.list or not args.name:
        for g in ctx.gates():
            r = f" round {g['round']}" if g.get("round") is not None else ""
            print(f"{g['utc']}  {g['gate']}{r}: {g['answer']}")
        return
    if args.name not in GATES:
        die(f"unknown gate '{args.name}'. Gates: {', '.join(GATES)}")
    if not args.answer:
        die("--answer is required: the owner's own words, or a faithful one-line summary of them")
    ctx.lock()
    gs = ctx.gates()
    g = {"gate": args.name, "round": ctx.round, "utc": now(), "answer": args.answer}
    if args.name == "spec":
        sp = blob("HEAD", ctx.rel("spec.md"), ctx.root)
        if sp is None or porcelain(ctx.root, ctx.rel("spec.md"), ctx.rel("design.md")):
            die("commit the spec (and the design doc) first: the gate records the exact text the owner read")
        de = blob("HEAD", ctx.rel("design.md"), ctx.root)
        g["spec_sha256"] = sha_bytes(sp)
        g["design_sha256"] = sha_bytes(de) if de is not None else None
    if args.name == "round-start":
        g["builders"] = builders_sig(ctx.cfg.get("builders", []))
    gs.append(g)
    p = ctx.abs("runs", "gates.json")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".tmp", "w") as f:
        json.dump(gs, f, indent=1, ensure_ascii=False)
        f.write("\n")
    os.replace(p + ".tmp", p)
    print(f"recorded gate {args.name}" + (f" for round {ctx.round}" if ctx.round is not None else ""))


def cmd_status(args):
    ctx = Ctx(args)
    c = ctx.cfg
    print(f"feature {ctx.feature}  ({ctx.fdir})  config {os.path.relpath(ctx.cfg_path, ctx.root)}")
    print(f"builders: " + (", ".join(f"{b['label']}={b['agent']}/{b.get('gets', 'spec')}" for b in c.get("builders", [])) or "none"))
    for name in ("spec.md", "design.md"):
        p = ctx.abs(name)
        print(f"{name}: " + (sha_file(p)[:16] if os.path.exists(p) else "absent"))
    rub = sorted(glob.glob(ctx.abs("rubric", "*.csv")))
    print("rubric: " + (", ".join(f"{os.path.basename(r)[:-4]} {len(read_csv(r)[1])}" for r in rub) or "none yet"))
    nxt = None
    if not ctx.has_gate("config"):
        nxt = "confirm the config with the owner, then `se.py gate config --answer ...`"
    elif not os.path.exists(ctx.abs("spec.md")):
        nxt = "plan and spec (references/plan-and-spec.md)"
    for n in ctx.rounds():
        m = ctx.manifest(n, must=False)
        if not m:
            print(f"round {n}: directory without a manifest")
            continue
        bs = m["builds"]
        started = sum(1 for b in bs if b.get("dispatch"))
        reported = sum(1 for b in bs if b.get("reported_utc"))
        collected = sum(1 for b in bs if b.get("head"))
        checked = sum(1 for b in bs if b.get("checks"))
        frozen = bool(m.get("rubric", {}).get("frozen_utc"))
        slices = {}
        sp = os.path.join(ctx.rdir(n), "slices.json")
        if os.path.exists(sp):
            with open(sp) as f:
                slices = json.load(f)
        want = len(slices) * len(bs)
        have = sum(
            1 for s in slices for b in bs
            if os.path.exists(os.path.join(ctx.rdir(n), "scores", f"{s}.{b['label']}.csv"))
        )
        totals = os.path.exists(os.path.join(ctx.rdir(n), "totals.json"))
        review = os.path.exists(ctx.abs("reviews", f"round-{n}.md"))
        decisions = os.path.exists(os.path.join(ctx.rdir(n), "decisions.md"))
        gs = [g["gate"] for g in ctx.gates() if g.get("round") == n]
        print(
            f"round {n}: started {started}/{len(bs)}, reported {reported}, collected {collected}, "
            f"checked {checked}; rubric {'frozen' if frozen else 'not frozen'}; "
            f"score files {have}/{want}; totals {'yes' if totals else 'no'}; "
            f"review {'yes' if review else 'no'}; decisions {'yes' if decisions else 'no'}; "
            f"gates: {', '.join(gs) or 'none'}"
        )
        if n == ctx.rounds()[-1] and not nxt:
            if started < len(bs):
                nxt = f"round {n}: start the builders (references/round.md)"
            elif not frozen:
                nxt = f"round {n}: freeze the rubric while the builds run"
            elif reported < len(bs):
                nxt = f"round {n}: builders still out; end your turn, Orca wakes you"
            elif collected < len(bs) or checked < len(bs):
                nxt = f"round {n}: collect and check each build"
            elif not totals:
                nxt = f"round {n}: score (references/score.md)"
            elif not review:
                nxt = f"round {n}: write the review (references/review-decide-revise.md)"
            elif not decisions:
                nxt = f"round {n}: decisions with the owner"
            elif not ctx.has_gate("decisions", n):
                nxt = f"round {n}: gate 'decisions' is not recorded. Walk the owner through the decisions"
            elif not ctx.has_gate("next-step", n):
                nxt = f"round {n}: gate 'next-step' is not recorded. Ask the owner: another round, the design pass, or stop"
            else:
                nxt = f"round {n} is closed: do what the owner chose at its next-step gate"
    if not ctx.rounds() and not nxt:
        nxt = "round 1 (references/round.md); the owner reads the spec first"
    general = [g["gate"] for g in ctx.gates() if g.get("round") is None]
    print("gates without a round: " + (", ".join(general) or "none"))
    print("next: " + (nxt or "see SKILL.md"))


# --------------------------------------------------------------------------- preflight

def cmd_preflight(args):
    ctx = Ctx(args, need_round=True)
    c = ctx.cfg
    res = []

    def add(kind, msg):
        res.append((kind, msg))

    bs = c.get("builders", [])
    if len(bs) < 2:
        add("FAIL", "fewer than two builders: there is nothing to compare")
    labels = [b.get("label") for b in bs]
    names = [b.get("name") for b in bs]
    if len(set(labels)) != len(labels) or len(set(names)) != len(names):
        add("FAIL", "builder labels and names must each be unique")
    for lab in labels:
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", lab or ""):
            add("FAIL", f"label '{lab}' must be lowercase letters, digits and hyphens: it is part of every score file's name")
    for b in bs:
        if not b.get("name") or not b.get("agent") or not b.get("label"):
            add("FAIL", f"builder {b} needs label, name and agent")
            continue
        own = [b["agent"], b["label"]] + re.split(r"[^A-Za-z0-9]+", b.get("model") or "")
        bad = hints(b["name"], [x for x in own if len(x) > 2 and not x.isdigit()])
        if bad:
            add("FAIL", f"worktree name '{b['name']}' carries {', '.join(sorted(set(bad)))}: a builder sees its own branch name, so no hint of a comparison and no agent or model name")
        if b.get("gets", "spec") not in VARIANT_FILE:
            add("FAIL", f"builder {b['label']}: gets must be 'spec' or 'spec+design'")
        if b.get("effort") and not b.get("model"):
            add("FAIL", f"builder {b['label']}: effort needs a model (Orca refuses --effort without --model)")
    if hints(c.get("base_prefix", "")):
        add("FAIL", f"base_prefix '{c.get('base_prefix')}' hints at a comparison")

    spec = ctx.abs("spec.md")
    design = ctx.abs("design.md")
    if not os.path.exists(spec):
        add("FAIL", f"{ctx.rel('spec.md')} does not exist")
    else:
        add("PASS", f"spec sha256 {sha_file(spec)[:16]}")
    gets = {b.get("gets", "spec") for b in bs}
    if "spec+design" in gets and not os.path.exists(design):
        add("FAIL", "a builder gets the design doc and there is no design.md")
    if os.path.exists(design) and gets == {"spec+design"}:
        add("WARN", "every builder gets the design doc: without one spec-only builder its effect cannot be measured")
    docs = c.get("builder_docs", ["spec.md"])
    dirty_docs = [pth for pth in porcelain(ctx.root, ctx.fdir) if matches(pth, [ctx.rel(d) for d in docs])]
    if dirty_docs:
        add("FAIL", "uncommitted changes in documents the builders get: " + "; ".join(dirty_docs)[:200])

    prev = ctx.manifest(ctx.round - 1, must=False) if ctx.round > 1 else None
    if prev and os.path.exists(spec):
        changed = []
        if prev.get("spec_sha256") != sha_file(spec):
            changed.append("the spec")
        d_now = sha_file(design) if os.path.exists(design) else None
        if prev.get("design_sha256") != d_now:
            changed.append("the design doc")
        prev_b = {(b["label"], b["agent"], b.get("model"), b.get("effort")) for b in prev["builds"]}
        now_b = {(b["label"], b["agent"], b.get("model"), b.get("effort")) for b in bs}
        if prev_b != now_b:
            changed.append("the builders")
        if len(changed) > 1:
            add("WARN", f"more than one thing differs from round {ctx.round - 1}: {', '.join(changed)}. Vary one thing per round, or say why not in the manifest")
        elif not changed:
            add("WARN", f"nothing differs from round {ctx.round - 1}")
        else:
            add("PASS", f"varies from round {ctx.round - 1}: {changed[0]}")
    if ctx.round > 1 and not glob.glob(ctx.abs("rubric", "*.csv")):
        add("FAIL", "no rubric: it is fixed from round 1 and later rounds are scored on it")

    trunk = f"origin/{c.get('trunk', 'main')}"
    if ok(["git", "rev-parse", "--verify", "-q", trunk + "^{commit}"], cwd=ctx.root):
        tc = git("rev-parse", trunk, cwd=ctx.root)
        add("PASS", f"{trunk} is {tc[:8]} (fetch first if that is stale)")
        if prev and prev.get("trunk_commit") and prev["trunk_commit"] != tc:
            add("NOTE", f"the trunk has moved since round {ctx.round - 1} ({prev['trunk_commit'][:8]} to {tc[:8]}). That is a second difference between the rounds: say so in the review, or cut this round from the old commit with `base --trunk-ref {prev['trunk_commit'][:12]}`")
        held = [x for x in ("runs", "reviews", "rubric", "spec-eval.json") if git("ls-tree", trunk, "--", ctx.rel(x), cwd=ctx.root)]
        if held:
            add("WARN", f"the trunk already holds this run's records ({', '.join(held)}). The base removes them in a commit a builder can read with `git show`. Keep the records on the documents branch until the run ends")
    else:
        add("FAIL", f"{trunk} does not resolve")

    free = shutil.disk_usage(os.path.dirname(ctx.root)).free / 2**30
    need = c.get("min_free_gb", 20)
    add("PASS" if free >= need else "FAIL", f"{free:.0f} GB free beside the checkout (min_free_gb {need})")

    orca = c.get("orca", {}).get("cli") or os.environ.get("ORCA_CLI_COMMAND")
    if not orca or not shutil.which(orca):
        add("FAIL", "no Orca CLI: set orca.cli in the config or ORCA_CLI_COMMAND")
    if not c.get("orca", {}).get("repo"):
        add("FAIL", "orca.repo is empty (id:<repoId> from `ORCA repo list --json`)")
    wl = git("worktree", "list", "--porcelain", cwd=ctx.root)
    for n in names:
        if n and re.search(rf"/{re.escape(n)}$", wl, re.M):
            add("FAIL", f"a worktree named '{n}' already exists. A builder's name is new each round (its label stays): earlier builds are still needed, so rename, don't remove")
    nudge = c.get("nudge", {})
    if not nudge.get("sentence"):
        add("FAIL", "nudge.sentence is empty: decide it before the first builder reports")
    if not c.get("checks"):
        add("WARN", "no checks configured: the driver cannot run each build's own suite")
    if any("REPLACE" in (ch.get("cmd") or "") for ch in c.get("checks", [])):
        add("FAIL", "a check still holds the placeholder command from the example config")
    if any("FEATURE" in (b.get("name") or "") for b in bs):
        add("FAIL", "a builder still has a placeholder name from the example config")
    if not c.get("excluded_paths"):
        add("WARN", "excluded_paths is empty: copy the spec's must-not-touch list into the config")
    if not ctx.has_gate("spec", ctx.round):
        add("TODO", f"gate 'spec' for round {ctx.round}: the owner reads the spec this round is spent on")
    if not ctx.has_gate("round-start", ctx.round):
        add("TODO", f"gate 'round-start' for round {ctx.round}: the owner confirms builders, ceilings and what varies")
    for agent in sorted({(b["agent"], b.get("model") or "default model") for b in bs if b.get("agent")}):
        add("TODO", f"check by hand: {agent[0]} ({agent[1]}) is signed in, its account has balance, and its permission mode will not stop on a prompt")

    refs = git("for-each-ref", "--format=%(refname:short)", "refs/heads", "refs/remotes", cwd=ctx.root).splitlines()
    loud = sorted({r for r in refs if hints(r.split("/", 1)[-1] if r.startswith("origin/") else r)})
    if loud:
        add("WARN", f"{len(loud)} branch names a builder could list hint at a comparison, e.g. {', '.join(loud[:5])}. Worktrees share refs: rename or delete the ones that belong to this run")
    for kind, msg in res:
        print(f"{kind:5} {msg}")
    if any(k == "FAIL" for k, _ in res):
        sys.exit(1)


# --------------------------------------------------------------------------- base branches

def cmd_base(args):
    ctx = Ctx(args, need_round=True).lock()
    c = ctx.cfg
    m = ctx.manifest(must=False) or new_manifest(ctx)
    if any(b.get("dispatch") for b in m["builds"]):
        die("builders of this round have already started; the bases are fixed")
    m["builds"] = new_manifest(ctx)["builds"]  # nothing has started, so take the config as it is now
    if args.push and not ctx.has_gate("round-start", ctx.round):
        die(f"gate 'round-start' is not recorded for round {ctx.round}: pushing a base is the first thing a round publishes. Ask the owner first.")
    trunk_ref = args.trunk_ref or f"origin/{c.get('trunk', 'main')}"
    trunk_commit = git("rev-parse", trunk_ref + "^{commit}", cwd=ctx.root)
    src = git("rev-parse", (args.source or "HEAD") + "^{commit}", cwd=ctx.root)
    docs = c.get("builder_docs", ["spec.md"])
    design_only = c.get("design_only", ["design.md"])
    spec_rel, design_rel = ctx.rel("spec.md"), ctx.rel("design.md")
    spec_b = blob(src, spec_rel, ctx.root)
    if spec_b is None:
        die(f"{spec_rel} is not committed at {src[:8]}")
    design_b = blob(src, design_rel, ctx.root)
    if git("status", "--porcelain", "--", *[ctx.rel(d) for d in docs], cwd=ctx.root):
        die("commit the documents the builders get before cutting a base")
    variants = sorted({b["gets"] for b in m["builds"]})
    if "spec+design" in variants and design_b is None:
        die("a builder gets the design doc and design.md is not committed")
    check_gates(ctx, sha_bytes(spec_b), sha_bytes(design_b) if design_b is not None else None, m["builds"], need=False)
    prefix = c.get("base_prefix", f"{ctx.feature}-docs")
    msg = c.get("base_commit_message", "Trim docs")
    bases = {}
    for v in variants:
        keep = [d for d in docs if v == "spec+design" or d not in design_only]
        tmp = tempfile.mkdtemp(prefix="se-base-")
        os.rmdir(tmp)
        git("-c", "core.hooksPath=/dev/null", "worktree", "add", "-q", "--detach", tmp, trunk_commit, cwd=ctx.root)
        try:
            git("rm", "-r", "-q", "--ignore-unmatch", "--", ctx.fdir, cwd=tmp)
            for k in keep:
                if ok(["git", "cat-file", "-e", f"{src}:{ctx.rel(k)}"], cwd=ctx.root):
                    git("-c", "core.hooksPath=/dev/null", "checkout", src, "--", ctx.rel(k), cwd=tmp)
                else:
                    print(f"note: {ctx.rel(k)} is not in {src[:8]}; skipped")
            for p in c.get("also_remove", []):
                git("rm", "-r", "-q", "--ignore-unmatch", "--", p, cwd=tmp)
            if not ok(["git", "diff", "--cached", "--quiet"], cwd=tmp):
                git("-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", msg, cwd=tmp)
            commit = git("rev-parse", "HEAD", cwd=tmp)
            tree = git("ls-tree", "-r", "HEAD", "--", ctx.fdir, cwd=tmp)
            removed = git("diff", "--name-only", "--diff-filter=D", trunk_commit, "HEAD", cwd=tmp).splitlines()
        finally:
            git("worktree", "remove", "--force", tmp, cwd=ctx.root)
        name = f"{prefix}/{trunk_commit[:7]}-{sha_bytes(tree.encode())[:7]}"
        if ok(["git", "rev-parse", "--verify", "-q", f"refs/heads/{name}"], cwd=ctx.root):
            have = git("rev-parse", f"{name}^{{tree}}", cwd=ctx.root)
            if have != git("rev-parse", f"{commit}^{{tree}}", cwd=ctx.root):
                die(f"branch {name} exists with other content")
            commit = git("rev-parse", name, cwd=ctx.root)
        else:
            git("branch", name, commit, cwd=ctx.root)
        pushed = False
        if args.push:
            git("push", "-q", "origin", f"{name}:{name}", cwd=ctx.root)
            git("fetch", "-q", "origin", name, cwd=ctx.root, check=False)
            pushed = True
        bases[v] = {
            "branch": name, "ref": name, "commit": commit,
            "pushed": pushed, "holds": keep, "removed_files": len(removed),
            "removed_top": sorted({"/".join(r.split("/")[:3]) for r in removed})[:20],
        }
        print(f"{v}: {name} at {commit[:8]} ({'pushed' if pushed else 'local'}), holds {', '.join(keep)}")
    m.update({
        "trunk_ref": trunk_ref, "trunk_commit": trunk_commit, "docs_source": src,
        "bases": bases, "spec_sha256": sha_bytes(spec_b),
        "design_sha256": sha_bytes(design_b) if design_b is not None else None,
    })
    for b in m["builds"]:
        b["base"] = bases[b["gets"]]["commit"]
    ctx.save(m)
    print(f"spec sha256 {m['spec_sha256'][:16]}; manifest {os.path.relpath(ctx.manifest_path(), ctx.root)}")


# --------------------------------------------------------------------------- builder prompt

def render_prompt(text, ctx, variant):
    with_design = variant == "spec+design"

    def seg(mo):
        kind, body = mo.group(1), mo.group(2)
        return body if (kind == "design") == with_design else ""

    text = re.sub(r"\[\[(design|nodesign):(.*?)\]\]", seg, text, flags=re.S)
    text = text.replace("{spec}", ctx.rel("spec.md")).replace("{design}", ctx.rel("design.md"))
    return text.strip() + "\n"


def cmd_prompt(args):
    ctx = Ctx(args, need_round=True).lock()
    m = ctx.manifest()
    frozen = ctx.abs("runs", "builder-prompt.txt")
    if not os.path.exists(frozen):
        os.makedirs(os.path.dirname(frozen), exist_ok=True)
        shutil.copy(os.path.join(SKILL, "briefs", "builder.txt"), frozen)
        print(f"froze the builder prompt for this feature at {os.path.relpath(frozen, ctx.root)}")
    with open(frozen) as f:
        tpl = f.read()
    m.setdefault("prompts", {})
    changed = False
    for v in sorted({b["gets"] for b in m["builds"]}):
        text = render_prompt(tpl, ctx, v)
        out = os.path.join(ctx.rdir(), "prompts", VARIANT_FILE[v] + ".md")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w") as f:
            f.write(text)
        m["prompts"][v] = {"file": os.path.relpath(out, ctx.root), "sha256": sha_bytes(text.encode()), "text": text}
        prev = ctx.manifest(ctx.round - 1, must=False) if ctx.round > 1 else None
        pv = (prev or {}).get("prompts", {}).get(v)
        if pv and isinstance(pv, dict) and pv.get("sha256") != m["prompts"][v]["sha256"]:
            changed = True
            print(f"WARN {v}: the prompt differs from round {ctx.round - 1}. One prompt, word for word, every round.")
        print(f"{v}: {os.path.relpath(out, ctx.root)} sha256 {m['prompts'][v]['sha256'][:16]}")
    if changed and not args.accept_change:
        die("prompt changed between rounds. Restore runs/builder-prompt.txt, or rerun with --accept-change and record why", 3)
    m["prompt_changed_from_previous"] = changed
    ctx.save(m)


# --------------------------------------------------------------------------- start

def cmd_start(args):
    ctx = Ctx(args, need_round=True)
    c = ctx.cfg
    m = ctx.manifest()
    if not m.get("bases") or not m.get("prompts"):
        die("run `se.py base` and `se.py prompt` first")
    check_gates(ctx, m["spec_sha256"], m.get("design_sha256"), m["builds"])
    orca = c.get("orca", {}).get("cli") or os.environ.get("ORCA_CLI_COMMAND")
    repo = c.get("orca", {}).get("repo")
    if not orca or not repo:
        die("orca.cli (or ORCA_CLI_COMMAND) and orca.repo are required")
    todo = [b for b in m["builds"] if not b.get("dispatch")]
    if args.only:
        todo = [b for b in todo if b["label"] in args.only.split(",")]
    if not todo:
        die("every builder of this round already has a dispatch")
    d = ctx.scratch("start")
    lines = ["#!/bin/sh", "# Generated by se.py start. Run once. On a failure, read the receipt; never rerun blindly.", f"d={shlex.quote(d)}"]
    title = c.get("orca", {}).get("task_title") or ctx.feature.replace("-", " ").replace("_", " ").capitalize()
    if hints(title):
        die(f"orca.task_title '{title}' hints at a comparison; a builder sees it")
    for i in range(0, len(todo), 4):
        group = todo[i:i + 4]
        for j, b in enumerate(group):
            base = m["bases"][b["gets"]]
            spec_file = os.path.join(ctx.root, m["prompts"][b["gets"]]["file"])
            cmd = [
                orca, "orchestration", "worker-start", "--environment", "local",
                "--spec-file", spec_file, "--task-title", title, "--worktree", "new-top-level", "--repo", repo,
                "--name", b["name"], "--base-branch", base["ref"], "--agent", b["agent"],
            ]
            if b.get("model"):
                cmd += ["--model", b["model"]]
                if b.get("effort"):
                    cmd += ["--effort", b["effort"]]
            if c.get("orca", {}).get("setup"):
                cmd += ["--setup", c["orca"]["setup"]]
            cmd += ["--keep-open"]
            lab = b["label"]
            lines.append(" ".join(shlex.quote(x) for x in cmd) + f' >"$d/{lab}.out" 2>"$d/{lab}.err" & p{i}_{j}=$!')
        for j, b in enumerate(group):
            lines.append(f's=0; wait "$p{i}_{j}" || s=$?; echo "{b["label"]} exit $s"')
    lines.append('for f in "$d"/*.out "$d"/*.err; do echo "== $f"; cat "$f"; done')
    path = os.path.join(d, "start.sh")
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"wrote {path} for: {', '.join(b['label'] for b in todo)}")
    print(f"Read it, run `sh {path}` once, then `se.py record-start --round {ctx.round}` and `se.py verify-start --round {ctx.round}`.")
    print("If an earlier start for any of these ended without a clear receipt, check `ORCA orchestration worker-list --environment local` before running it: never start a builder twice.")


def cmd_record_start(args):
    ctx = Ctx(args, need_round=True).lock()
    m = ctx.manifest()
    d = ctx.scratch("start")
    bad = 0
    for b in m["builds"]:
        out = os.path.join(d, f"{b['label']}.out")
        if b.get("dispatch") or not os.path.exists(out):
            continue
        with open(out) as f:
            text = f.read()
        kv = dict(re.findall(r"(\w+)=(\S+)", text))
        if "dispatchId" not in kv:
            bad += 1
            err = ""
            ep = os.path.join(d, f"{b['label']}.err")
            if os.path.exists(ep):
                with open(ep) as f:
                    err = f.read().strip()
            print(f"FAIL {b['label']}: no dispatch in the receipt. Do what it says, nothing else.\n{text.strip()}\n{err}")
            continue
        b["dispatch"], b["task"] = kv["dispatchId"], kv.get("taskId")
        m["run_id"] = kv.get("runId", m.get("run_id"))
        wm = re.search(r"workspace=(.+?)(?=\s+\w+=|\s*$)", text, re.M)
        ws = wm.group(1).strip() if wm else ""
        b["worktree"] = ws.split("::", 1)[1] if "::" in ws else ws
        b["started_utc"] = dt.datetime.fromtimestamp(os.path.getmtime(out), dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
        if b["worktree"] and os.path.isdir(b["worktree"]):
            b["branch"] = git("rev-parse", "--abbrev-ref", "HEAD", cwd=b["worktree"], check=False)
        print(f"{b['label']}: dispatch {b['dispatch']} worktree {b['worktree']} branch {b.get('branch')}")
    starts = [b["started_utc"] for b in m["builds"] if b.get("started_utc")]
    if starts:
        m["started_utc"] = min(starts)
    ctx.save(m)
    refresh(ctx)
    if bad:
        sys.exit(1)


def cmd_verify_start(args):
    ctx = Ctx(args, need_round=True).lock()
    m = ctx.manifest()
    bad = 0
    for b in m["builds"]:
        wt = b.get("worktree")
        if not wt or not os.path.isdir(wt):
            b["preflight"] = "fail: " + ("no worktree at the recorded path" if b.get("dispatch") else "never started")
            print(f"FAIL {b['label']}: {b['preflight']}")
            bad += 1
            continue
        why = []
        if not ok(["git", "merge-base", "--is-ancestor", b["base"], "HEAD"], cwd=wt):
            why.append(f"not built on its base {b['base'][:8]}")
        sp = os.path.join(wt, ctx.rel("spec.md"))
        if not os.path.exists(sp) or sha_file(sp) != m["spec_sha256"]:
            first = blob(b["base"], ctx.rel("spec.md"), wt)
            if first is None or sha_bytes(first) != m["spec_sha256"]:
                why.append("the spec in its base is not this round's spec")
            else:
                why.append("the spec file in the worktree has been edited since the base")
        has_design = blob(b["base"], ctx.rel("design.md"), wt) is not None
        if has_design != (b["gets"] == "spec+design"):
            why.append("design doc " + ("present for a spec-only builder" if has_design else "missing"))
        elif has_design and sha_bytes(blob(b["base"], ctx.rel("design.md"), wt)) != m["design_sha256"]:
            why.append("the design doc in its base is not this round's")
        leaked = [p for p in ("runs", "reviews", "rubric", "spec-eval.json") if blob(b["base"], ctx.rel(p), wt) is not None or git("ls-tree", b["base"], "--", ctx.rel(p), cwd=wt)]
        if leaked:
            why.append("its base still holds " + ", ".join(leaked))
        b["preflight"] = "pass" if not why else "fail: " + "; ".join(why)
        print(f"{'PASS' if not why else 'FAIL'} {b['label']}: {b['preflight']}")
        bad += bool(why)
    ctx.save(m)
    if bad:
        print("A failed build measures nothing. Stop that worker (orchestration guide, references/recovery-and-cleanup.md) and tell the owner.")
        sys.exit(1)


# --------------------------------------------------------------------------- events

def cmd_event(args):
    ctx = Ctx(args, need_round=True).lock()
    m = ctx.manifest()
    b = build_of(m, args.build)
    cap = (m.get("nudge_policy") or {}).get("cap", 3)
    if args.kind == "nudge":
        if b.get("nudges", 0) >= cap:
            die(f"{args.build} has had {b['nudges']} nudges, the cap. Record what is unbuilt and score it as it stands.")
        b["nudges"] = b.get("nudges", 0) + 1
    ev = {"utc": args.utc or now(), "kind": args.kind, "text": args.text}
    if args.lost_min:
        ev["lost_min"] = args.lost_min
    b.setdefault("events", []).append(ev)
    ctx.save(m)
    refresh(ctx)
    print(f"recorded {args.kind} for {args.build}" + (f" (nudge {b['nudges']} of {cap})" if args.kind == "nudge" else ""))
    if args.kind == "nudge":
        print("Send exactly: " + str((m.get("nudge_policy") or {}).get("sentence")))


# --------------------------------------------------------------------------- session logs

def log_claude(wt, since):
    d = os.path.join(HOME, ".claude", "projects", re.sub(r"[^A-Za-z0-9]", "-", wt))
    top = glob.glob(os.path.join(d, "*.jsonl"))
    files = glob.glob(os.path.join(d, "**", "*.jsonl"), recursive=True)  # subagents log under <session>/subagents/
    if not files:
        return None
    out = {"tool_calls": 0, "input": 0, "cache_read": 0, "cache_write": 0, "output": 0, "sessions": len(top), "subagent_logs": len(files) - len(top), "first": None, "last": None, "models": {}}
    seen = set()
    for fp in files:
        with open(fp, errors="replace") as f:
            for line in f:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                t = r.get("timestamp")
                if isinstance(t, str):
                    out["first"] = min(out["first"] or t, t)
                    out["last"] = max(out["last"] or t, t)
                if r.get("type") != "assistant":
                    continue
                msg = r.get("message") or {}
                content = msg.get("content")
                for c in content if isinstance(content, list) else []:
                    if isinstance(c, dict) and c.get("type") == "tool_use":
                        out["tool_calls"] += 1
                if msg.get("id") in seen:
                    continue
                seen.add(msg.get("id"))
                u = msg.get("usage") or {}
                out["input"] += u.get("input_tokens", 0) or 0
                out["cache_read"] += u.get("cache_read_input_tokens", 0) or 0
                out["cache_write"] += u.get("cache_creation_input_tokens", 0) or 0
                out["output"] += u.get("output_tokens", 0) or 0
                out["models"][msg.get("model")] = out["models"].get(msg.get("model"), 0) + 1
    return out


def log_codex(wt, since):
    out = {"tool_calls": 0, "sessions": 0, "first": None, "last": None, "input": 0, "cache_read": 0, "output": 0, "total": 0}
    floor = (since - dt.timedelta(days=1)).timestamp() if since else 0
    for fp in glob.glob(os.path.join(HOME, ".codex", "sessions", "*", "*", "*", "rollout-*.jsonl")):
        if os.path.getmtime(fp) < floor:
            continue
        with open(fp, errors="replace") as f:
            try:
                head = json.loads(f.readline())
            except ValueError:
                continue
            if head.get("type") != "session_meta" or os.path.realpath((head.get("payload") or {}).get("cwd") or "/nonexistent") != os.path.realpath(wt):
                continue
            out["sessions"] += 1
            t = head.get("timestamp")
            if isinstance(t, str):
                out["first"] = min(out["first"] or t, t)
            usage = None
            for line in f:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                t = r.get("timestamp")
                if isinstance(t, str):
                    out["last"] = max(out["last"] or t, t)
                p = r.get("payload") or {}
                if p.get("type") in ("custom_tool_call", "function_call", "local_shell_call"):
                    out["tool_calls"] += 1
                if p.get("type") == "token_count" and p.get("info"):
                    usage = p["info"].get("total_token_usage") or usage
            if usage:
                out["input"] += usage.get("input_tokens", 0) or 0
                out["cache_read"] += usage.get("cached_input_tokens", 0) or 0
                out["output"] += usage.get("output_tokens", 0) or 0
                out["total"] += usage.get("total_tokens", 0) or 0
    return out if out["sessions"] else None


def log_omp(wt, since):
    base = os.path.join(HOME, ".omp", "agent", "sessions")
    rel = os.path.relpath(wt, HOME)
    flat = re.sub(r"[^A-Za-z0-9]", "-", wt)
    # omp names a session folder for its cwd, wrapped in dashes outside HOME: --var-lib-...--
    cands = ["-" + rel.replace("/", "-"), flat, f"-{flat}--"]
    files = []
    for c in cands:
        files += glob.glob(os.path.join(base, c, "*.jsonl"))
    if not files:
        return None
    out = {"tool_calls": 0, "input": 0, "output": 0, "cache_read": 0, "cache_write": 0, "cost": 0.0, "sessions": len(files), "first": None, "last": None, "models": {}}
    for fp in files:
        with open(fp, errors="replace") as f:
            for line in f:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                t = r.get("timestamp")
                if isinstance(t, str):
                    out["first"] = min(out["first"] or t, t)
                    out["last"] = max(out["last"] or t, t)
                msg = r.get("message") or {}
                if msg.get("role") != "assistant":
                    continue
                out["models"][msg.get("model")] = out["models"].get(msg.get("model"), 0) + 1
                content = msg.get("content")
                for c in content if isinstance(content, list) else []:
                    if isinstance(c, dict) and c.get("type") in ("toolCall", "tool_use", "tool_call"):
                        out["tool_calls"] += 1
                u = msg.get("usage") or {}
                out["input"] += u.get("input", 0) or 0
                out["output"] += u.get("output", 0) or 0
                out["cache_read"] += u.get("cacheRead", 0) or 0
                out["cache_write"] += u.get("cacheWrite", 0) or 0
                cost = u.get("cost")
                if isinstance(cost, dict):
                    out["cost"] += cost.get("total", 0) or 0
                elif isinstance(cost, (int, float)):
                    out["cost"] += cost
    out["cost"] = round(out["cost"], 2)
    return out


LOGS = {"claude": log_claude, "codex": log_codex, "omp": log_omp}


# --------------------------------------------------------------------------- collect

def shape(wt, base, cfg):
    areas = cfg.get("areas", [])
    by = collections.Counter()
    files = collections.Counter()
    added = removed = 0
    binaries, paths = [], []
    for line in git("diff", "--numstat", f"{base}..HEAD", cwd=wt).splitlines():
        a, r, p = line.split("\t", 2)
        if " => " in p:
            p = re.sub(r"\{[^}]* => ([^}]*)\}", r"\1", p).replace("//", "/")
            p = p.split(" => ")[-1]
        paths.append(p)
        if a == "-":
            size = git("cat-file", "-s", f"HEAD:{p}", cwd=wt, check=False)
            binaries.append({"path": p, "bytes": int(size) if size.isdigit() else None})
            a = r = "0"
        area = next((x["name"] for x in areas if matches(p, x["match"])), "other")
        by[area] += int(a)
        files[area] += 1
        added += int(a)
        removed += int(r)
    return {
        "files_changed": len(paths), "lines_added": added, "lines_removed": removed,
        "lines_by_area": dict(sorted(by.items(), key=lambda kv: -kv[1])),
        "files_by_area": dict(files), "binaries": binaries,
        "binaries_over_1mb": [b["path"] for b in binaries if (b["bytes"] or 0) > 2**20],
        "excluded_paths_touched": sorted(p for p in paths if matches(p, cfg.get("excluded_paths", []))),
        "dependency_files": sorted(p for p in paths if matches(p, cfg.get("dependency_files", []))),
    }


def is_pushed(wt, branch):
    """True when origin's branch of the same name is at HEAD. Asks the remote, then falls back to the local tracking ref."""
    full = git("rev-parse", "HEAD", cwd=wt)
    try:
        p = subprocess.run(["git", "ls-remote", "--heads", "origin", branch], cwd=wt, text=True, capture_output=True, timeout=30)
        if p.returncode == 0:
            return any(l.split("\t")[0] == full for l in p.stdout.splitlines())
    except subprocess.TimeoutExpired:
        pass
    return git("rev-parse", "-q", "--verify", f"refs/remotes/origin/{branch}", cwd=wt, check=False) == full


def cmd_collect(args):
    ctx = Ctx(args, need_round=True).lock()
    m = ctx.manifest()
    b = build_of(m, args.build)
    wt = b.get("worktree")
    if not wt or not os.path.isdir(wt):
        die(f"no worktree recorded for {args.build}")
    base = b["base"]
    b["head_full"] = git("rev-parse", "HEAD", cwd=wt)
    b["head"] = b["head_full"][:8]
    b["base_is_ancestor"] = ok(["git", "merge-base", "--is-ancestor", base, "HEAD"], cwd=wt)
    b["commits"] = int(git("rev-list", "--count", f"{base}..HEAD", cwd=wt))
    b["uncommitted_files"] = len(git("status", "--porcelain", cwd=wt).splitlines())
    b["branch"] = git("rev-parse", "--abbrev-ref", "HEAD", cwd=wt)
    b["pushed"] = is_pushed(wt, b["branch"])
    b.update(shape(wt, base, ctx.cfg))
    if args.reported_utc:
        b["reported_utc"], b["reported_from"] = args.reported_utc, "given"
    elif not b.get("reported_utc"):
        if args.report_file:
            b["reported_utc"] = dt.datetime.fromtimestamp(os.path.getmtime(args.report_file), dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
            b["reported_from"] = "the report file's time"
        else:
            b["reported_utc"], b["reported_from"] = now(), "the time collect ran"
    if b.get("started_utc"):
        b["minutes"] = int((parse_utc(b["reported_utc"]) - parse_utc(b["started_utc"])).total_seconds() // 60)
        b["minutes_lost"] = sum(e.get("lost_min", 0) for e in b.get("events", []))
    fn = LOGS.get(b.get("harness"))
    since = parse_utc(b["started_utc"]) if b.get("started_utc") else None
    b["session"] = fn(wt, since) if fn else None
    if b["session"] is None:
        b["session_note"] = f"no session log found for harness '{b.get('harness')}'; record tool calls and tokens by hand"
    else:
        b.pop("session_note", None)
    b["questions"] = [e["text"] for e in b.get("events", []) if e["kind"] == "question"]
    if args.report_file:
        with open(args.report_file) as f:
            rep = f.read()
        out = os.path.join(ctx.rdir(), "reports", f"{b['label']}.md")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w") as f:
            f.write(rep)
        b["report_file"] = os.path.relpath(out, ctx.root)
        b["report_headings_missing"] = [h for h in REPORT_HEADINGS if h.lower() not in rep.lower()]
    ctx.save(m)
    refresh(ctx)
    s = b["session"] or {}
    print(f"{b['label']}: head {b['head']}, {b['commits']} commits, +{b['lines_added']} lines in {b['files_changed']} files, pushed {b['pushed']}, {b.get('minutes', '?')} min, tool calls {s.get('tool_calls', '?')}")
    print("  by area: " + ", ".join(f"{k} {v}" for k, v in b["lines_by_area"].items()))
    print(f"  reported {b['reported_utc']} (from {b.get('reported_from')}). Pass --reported-utc if the builder's final message came at another time.")
    if not b["base_is_ancestor"]:
        print("  WARN the build is no longer on its base (rebased or merged?): its size and scope numbers include other people's work")
    for key, label in (("excluded_paths_touched", "EXCLUDED PATHS TOUCHED"), ("binaries_over_1mb", "BINARIES OVER 1 MB"), ("dependency_files", "dependency files changed"), ("report_headings_missing", "report headings missing")):
        if b.get(key):
            print(f"  {label}: " + ", ".join(b[key][:12]) + (" ..." if len(b[key]) > 12 else ""))
    if b["uncommitted_files"]:
        print(f"  {b['uncommitted_files']} uncommitted files in the worktree: not part of what is scored")
    if b.get("session_note"):
        print("  " + b["session_note"])


def cmd_check(args):
    ctx = Ctx(args, need_round=True)
    m = ctx.manifest()
    b = build_of(m, args.build)
    wt = b.get("worktree")
    if not wt or not os.path.isdir(wt):
        die(f"no worktree recorded for {args.build}: there is nothing to check, and the checks never run anywhere else")
    checks = [ch for ch in ctx.cfg.get("checks", []) if not args.only or ch["name"] in args.only.split(",")]
    if not checks:
        die("no checks to run: see `checks` in the config")
    d = os.path.join(HOME, ".cache", "spec-eval")
    os.makedirs(d, exist_ok=True)
    lock = open(os.path.join(d, ".check.lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        die("another check is running. Builds share a machine and usually a database: run them one at a time.")
    before = porcelain(wt)
    before_diff = sha_bytes(run(["git", "diff", "HEAD"], cwd=wt, raw=True).encode())
    results = {}
    for ch in checks:
        log = os.path.join(ctx.scratch("checks"), f"{b['label']}.{ch['name']}.log")
        t0 = time.time()
        with open(log, "w") as f:
            p = subprocess.Popen(ch["cmd"], shell=True, cwd=wt, stdout=f, stderr=subprocess.STDOUT, start_new_session=True)
            try:
                code = p.wait(timeout=ch.get("timeout_min", 90) * 60)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
                p.wait()
                code = "timeout"
        with open(log, errors="replace") as f:
            tail = [l.rstrip() for l in f.read().splitlines() if l.strip()][-6:]
        results[ch["name"]] = {"cmd": ch["cmd"], "exit": code, "minutes": round((time.time() - t0) / 60, 1), "log": log, "tail": tail, "utc": now()}
        print(f"{b['label']} {ch['name']}: exit {code} in {results[ch['name']]['minutes']} min, log {log}")
        for l in tail:
            print("    " + l[:200])
    after = porcelain(wt)
    after_diff = sha_bytes(run(["git", "diff", "HEAD"], cwd=wt, raw=True).encode())
    newly = sorted(pth for pth in after if pth not in before)
    # The checks can run for an hour. Take the manifest as it is now, not as it was.
    ctx.lock()
    m = ctx.manifest()
    b = build_of(m, args.build)
    b.setdefault("checks", {}).update(results)
    b.pop("checks_dirtied", None)
    if newly:
        b["checks_dirtied"] = newly
        tracked = [pth for pth in newly if after[pth] != "??"]
        print("WARN the checks left files changed that were clean before. Restore exactly these before anyone scores the build:")
        if tracked:
            print("  git -C " + shlex.quote(wt) + " checkout -- " + " ".join(shlex.quote(x) for x in tracked))
        for pth in newly:
            if after[pth] == "??":
                print(f"  untracked, remove by hand if the check made it: {pth}")
    elif after_diff != before_diff:
        b["checks_dirtied"] = ["(files that were already uncommitted changed)"]
        print("WARN files the builder had left uncommitted changed during the checks. They cannot be told apart from the builder's own edits: do not restore anything, and say so in the review.")
    ctx.save(m)
    refresh(ctx)


# --------------------------------------------------------------------------- rubric

def text_col(header):
    return "clause" if "clause" in header else "rule" if "rule" in header else None


def sect_col(header):
    return "section" if "section" in header else "spec_section" if "spec_section" in header else None


def check_rubric(path):
    header, rows = read_csv(path)
    errs = []
    tc = text_col(header)
    if "id" not in header or not tc or not sect_col(header):
        return header, rows, [f"{os.path.basename(path)}: needs columns id, clause (or rule) and section"]
    seen = collections.Counter((r.get("area", ""), r["id"]) for r in rows)
    dup = [k for k, v in seen.items() if v > 1]
    if dup:
        errs.append(f"{os.path.basename(path)}: duplicate ids {dup[:5]}")
    if any(not r["id"].strip() or not r[tc].strip() for r in rows):
        errs.append(f"{os.path.basename(path)}: a row has an empty id or clause")
    if "status" in header:
        bad = sorted({r["status"] for r in rows} - {"kept", "new", "changed", ""})
        if bad:
            errs.append(f"{os.path.basename(path)}: status must be kept, new or changed, found {bad}")
    return header, rows, errs


def cmd_rubric(args):
    ctx = Ctx(args, need_round=args.action == "freeze").lock()
    files = sorted(glob.glob(ctx.abs("rubric", "*.csv")))
    if not files:
        die(f"no rubric files in {ctx.rel('rubric')}/")
    errs = []
    parsed = {}
    for fp in files:
        header, rows, e = check_rubric(fp)
        errs += e
        name = os.path.basename(fp)[:-4]
        parsed[name] = (header, rows)
        areas = collections.Counter(r.get("area") or "-" for r in rows)
        status = collections.Counter(r.get("status") or "-" for r in rows)
        print(f"{name}: {len(rows)} rows; areas {dict(areas)}; status {dict(status)}")
    for e in errs:
        print("FAIL " + e)
    if errs:
        sys.exit(1)
    if args.action == "check":
        return
    m = ctx.manifest()
    if os.path.exists(os.path.join(ctx.rdir(), "scores")) and glob.glob(os.path.join(ctx.rdir(), "scores", "*.csv")):
        die("score files already exist for this round; the rubric cannot be frozen again")
    cap = ctx.cfg.get("reviewers", {}).get("slice_rows", 150)
    slices = {}
    rows_dir = os.path.join(ctx.rdir(), "rows")
    shutil.rmtree(rows_dir, ignore_errors=True)
    hashes = {}
    for name, (header, rows) in parsed.items():
        src = ctx.abs("rubric", name + ".csv")
        dst = os.path.join(ctx.rdir(), "rubric", name + ".csv")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy(src, dst)
        hashes[name] = sha_file(dst)
        groups = collections.OrderedDict()
        for r in rows:
            groups.setdefault(r.get("area") or "", []).append(r)
        for area, grp in groups.items():
            stem = area if (name == "behavior" and area) else f"{name}-{area}" if area else name
            stem = re.sub(r"[^A-Za-z0-9_-]+", "-", stem).strip("-")
            k = max(1, round(len(grp) / cap)) if len(grp) > cap * 1.3 else 1
            size = -(-len(grp) // k)
            for i in range(k):
                part = grp[i * size:(i + 1) * size]
                sname = stem if k == 1 else f"{stem}-{i + 1}"
                if sname in slices:
                    die(f"two slices would be named {sname}; rename an area")
                write_csv(os.path.join(rows_dir, sname + ".csv"), header, [[r.get(h, "") for h in header] for r in part])
                slices[sname] = {"rubric": name, "rows": len(part)}
    with open(os.path.join(ctx.rdir(), "slices.json"), "w") as f:
        json.dump(slices, f, indent=1)
        f.write("\n")
    read_already = [b["label"] for b in m["builds"] if b.get("head")]
    m["rubric"] = {
        "frozen_utc": now(), "files": hashes, "rows": {n: len(r) for n, (_, r) in parsed.items()},
        "slices": len(slices), "frozen_after_collecting": read_already,
    }
    ctx.save(m)
    refresh(ctx)
    print(f"frozen: {sum(len(r) for _, r in parsed.values())} rows in {len(slices)} slices under {os.path.relpath(rows_dir, ctx.root)}")
    for s, v in slices.items():
        print(f"  {s}: {v['rows']} ({v['rubric']})")
    if read_already:
        print("WARN builds were already collected when the rubric was frozen: " + ", ".join(read_already) + ". Say so in the review.")


# --------------------------------------------------------------------------- briefs

def cmd_brief(args):
    ctx = Ctx(args)
    src = os.path.join(SKILL, "briefs", args.name + ".md")
    if not os.path.exists(src):
        names = sorted(os.path.basename(p)[:-3] for p in glob.glob(os.path.join(SKILL, "briefs", "*.md")))
        die(f"no brief '{args.name}'. Have: {', '.join(names)}")
    with open(src) as f:
        text = f.read()
    m = ctx.manifest(must=False) if ctx.round is not None else None
    vals = {
        "feature": ctx.feature, "feature_dir": ctx.fdir, "spec": ctx.rel("spec.md"),
        "design": ctx.rel("design.md"), "driver_root": ctx.root,
        "rubric_dir": ctx.abs("rubric"), "scratch": ctx.scratch(),
        "checks": "; ".join(c["cmd"] for c in ctx.cfg.get("checks", [])) or "the project's test commands",
        "confidential": ctx.cfg.get("confidential") or "nothing marked",
        "recipe": (ctx.cfg.get("screenshots") or {}).get("recipe") or "work it out from the project's test setup, and tell me what you used",
        "mockups": ctx.abs("plan", "demos"), "design_pass_dir": ctx.abs("runs", "design-pass"),
        "cover": "", "previous": "none: this is the first round",
    }
    if ctx.round is not None:
        vals.update({
            "round": str(ctx.round), "round_dir": ctx.rdir(),
            "rows_dir": os.path.join(ctx.rdir(), "rows"), "scores_dir": os.path.join(ctx.rdir(), "scores"),
            "calibration_dir": os.path.join(ctx.rdir(), "calibration"),
        })
    if m:
        rows = ["| label | path | diff base | commit to read | given |", "|---|---|---|---|---|"]
        for b in m["builds"]:
            rows.append(f"| {b['label']} | {b.get('worktree', '(not started)')} | {b.get('base', '')[:12]} | {b.get('head', 'HEAD')} | {b['gets'].replace('+', ' and ')} |")
        vals["builds_table"] = "\n".join(rows)
        vals["builder_worktrees"] = "\n".join(f"- {b.get('worktree') or b['name']}" + (f" (branch {b['branch']})" if b.get("branch") else "") for b in m["builds"])
    for kv in args.set or []:
        k, _, v = kv.partition("=")
        vals[k] = v
    if "shots_dir" not in vals and "label" in vals:
        vals["shots_dir"] = (os.path.join(ctx.rdir(), "screenshots", vals["label"]) if ctx.round is not None
                             else os.path.join(ctx.scratch(), "shots", vals["label"]))
    missing = []

    def sub(mo):
        k = mo.group(1)
        if k in vals:
            return vals[k]
        missing.append(k)
        return mo.group(0)

    text = re.sub(r"\{([a-z_]+)\}", sub, text)
    out = args.out or os.path.join(ctx.scratch("briefs"), args.name + ".md")
    with open(out, "w") as f:
        f.write(text)
    print(out)
    if missing:
        print("fill by hand (or pass --set key=value): " + ", ".join(sorted(set(missing))), file=sys.stderr)


# --------------------------------------------------------------------------- scores

def load_round_rows(ctx):
    sp = os.path.join(ctx.rdir(), "slices.json")
    if not os.path.exists(sp):
        die(f"no slices.json in {ctx.rdir()}; run `se.py rubric freeze --round {ctx.round}`")
    with open(sp) as f:
        slices = json.load(f)
    rows = {}
    for s in slices:
        header, rs = read_csv(os.path.join(ctx.rdir(), "rows", s + ".csv"))
        rows[s] = (header, rs)
    return slices, rows


_lines = {}


def citation_ok(wt, head, where):
    """The cited path:line exists in what the build committed. Paths outside the build never count."""
    mo = re.search(r"([^\s:;,()`]+):(\d+)", where)
    if not mo:
        return False
    rel = mo.group(1)
    if rel.startswith("/") or ".." in rel.split("/"):
        return False
    key = (wt, head, rel)
    if key not in _lines:
        p = subprocess.run(["git", "show", f"{head}:{rel}"], cwd=wt, capture_output=True)
        _lines[key] = p.stdout.count(b"\n") + 1 if p.returncode == 0 else 0
    return 0 < int(mo.group(2)) <= _lines[key]


def load_scores(ctx, m, slices, rows, builds, directory="scores"):
    """Returns marks[(slice, id)][build] = row, and a list of problems."""
    marks = collections.defaultdict(dict)
    problems, warns = [], []
    for s in slices:
        want = [r["id"] for r in rows[s][1]]
        for b in builds:
            p = os.path.join(ctx.rdir(), directory, f"{s}.{b}.csv")
            if not os.path.exists(p):
                if directory == "scores":
                    problems.append(f"{s}.{b}: no score file")
                continue
            header, got = read_csv(p)
            if header[:4] != ["id", "mark", "where", "note"]:
                problems.append(f"{s}.{b}: header must be id,mark,where,note, found {header}")
                continue
            ids = [r["id"] for r in got]
            miss = [i for i in want if i not in set(ids)]
            extra = [i for i in ids if i not in set(want)]
            dup = [i for i, n in collections.Counter(ids).items() if n > 1]
            if miss or extra or dup:
                problems.append(f"{s}.{b}: {len(ids)}/{len(want)} rows; missing {miss[:4]} extra {extra[:4]} twice {dup[:4]}")
            elif ids != want:
                warns.append(f"{s}.{b}: rows out of order")
            bad = [(r["id"], r["mark"]) for r in got if r["mark"] not in MARKS]
            if bad:
                problems.append(f"{s}.{b}: marks not in the list {bad[:4]}")
            nowhere = [r["id"] for r in got if r["mark"] in NEEDS_WHERE and not (r["where"] or "").strip()]
            if nowhere:
                problems.append(f"{s}.{b}: {len(nowhere)} marks with no file and line, e.g. {nowhere[:3]}")
            bd = build_of(m, b)
            wt = bd.get("worktree")
            if wt and os.path.isdir(wt):
                head = bd.get("head_full") or "HEAD"
                badc = [r["id"] for r in got if r["mark"] in NEEDS_WHERE and (r["where"] or "").strip() and not citation_ok(wt, head, r["where"])]
                if badc:
                    warns.append(f"{s}.{b}: {len(badc)} of {len(got)} citations do not resolve to a file and line the build committed, e.g. {badc[:3]}")
            for r in got:
                marks[(s, r["id"])][b] = r
    return marks, problems, warns


def cmd_aggregate(args):
    ctx = Ctx(args, need_round=True).lock()
    m = ctx.manifest()
    slices, rows = load_round_rows(ctx)
    builds = args.builds.split(",") if args.builds else [b["label"] for b in m["builds"]]
    for name, h in (m.get("rubric", {}).get("files") or {}).items():
        p = os.path.join(ctx.rdir(), "rubric", name + ".csv")
        if not os.path.exists(p) or sha_file(p) != h:
            die(f"the frozen rubric {name}.csv has changed since it was frozen")
    marks, problems, warns = load_scores(ctx, m, slices, rows, builds)
    for lab in builds:
        bd = build_of(m, lab)
        wt = bd.get("worktree")
        if wt and os.path.isdir(wt):
            if bd.get("head_full") and git("rev-parse", "HEAD", cwd=wt) != bd["head_full"]:
                warns.append(f"{lab}: its branch has moved since it was collected at {bd['head']}. The marks are for the collected commit: collect again or say which commit was read")
            n_dirty = len(porcelain(wt))
            if n_dirty:
                warns.append(f"{lab}: {n_dirty} uncommitted files in its worktree. Only what is committed is the build")
        if not bd.get("head"):
            warns.append(f"{lab}: scored before it was collected, so its size, scope and commit are not on record")
    for w in warns:
        print("WARN " + w)
    for p in problems:
        print("FAIL " + p)
    if problems and not args.allow_incomplete:
        die(f"{len(problems)} problems. Send each back to the reviewer that owns the slice, then rerun.", 2)
    rubrics = collections.OrderedDict()
    for s, v in slices.items():
        rubrics.setdefault(v["rubric"], []).append(s)
    totals = {"complete": not problems, "builds": builds, "rubrics": {}, "slices": {}, "agreement": {}, "leads": {}}
    for rub, ss in rubrics.items():
        print(f"\n== {rub}")
        tot = {b: collections.Counter() for b in builds}
        kept = {b: collections.Counter() for b in builds}
        newc = {b: collections.Counter() for b in builds}
        for s in ss:
            header, rs = rows[s]
            line = [f"{s:16}"]
            totals["slices"][s] = {}
            for b in builds:
                c = collections.Counter()
                for r in rs:
                    got = marks.get((s, r["id"]), {}).get(b)
                    if not got:
                        continue
                    c[got["mark"]] += 1
                    st = r.get("status", "")
                    if st == "kept":
                        kept[b][got["mark"]] += 1
                    elif st in ("new", "changed"):
                        newc[b][got["mark"]] += 1
                tot[b] += c
                n = sum(c.values())
                totals["slices"][s][b] = dict(c)
                line.append(f"{b} {c['ok']}/{n} {pct(c['ok'], n)}" if n else f"{b} -")
            print("  ".join(line))
        totals["rubrics"][rub] = {}
        for b in builds:
            n = sum(tot[b].values())
            if not n:
                continue
            d = {k: tot[b][k] for k in MARKS if tot[b][k]}
            d["n"] = n
            k, w = sum(kept[b].values()), sum(newc[b].values())
            if k or w:
                d["kept"] = {"ok": kept[b]["ok"], "n": k}
                d["new_or_changed"] = {"ok": newc[b]["ok"], "n": w}
            totals["rubrics"][rub][b] = d
            extra = f"   kept {kept[b]['ok']}/{k} {pct(kept[b]['ok'], k)}, new or changed {newc[b]['ok']}/{w} {pct(newc[b]['ok'], w)}" if (k or w) else ""
            print(f"TOTAL {b}: {tot[b]['ok']}/{n} = {pct(tot[b]['ok'], n)}  partial {tot[b]['partial']} contradicts {tot[b]['contradicts']} missing {tot[b]['missing']} unknown {tot[b]['unknown']}{extra}")
        totals["agreement"][rub] = {}
        for i, a in enumerate(builds):
            for b in builds[i + 1:]:
                keys = [(s, r["id"]) for s in ss for r in rows[s][1] if a in marks.get((s, r["id"]), {}) and b in marks.get((s, r["id"]), {})]
                if not keys:
                    continue
                same = sum(marks[k][a]["mark"] == marks[k][b]["mark"] for k in keys)
                both = sum(marks[k][a]["mark"] == "ok" and marks[k][b]["mark"] == "ok" for k in keys)
                totals["agreement"][rub][f"{a}~{b}"] = {"n": len(keys), "same_mark": same, "both_ok": both}
                print(f"   {a}~{b}: both ok {both}/{len(keys)} {pct(both, len(keys))}; same mark {same}/{len(keys)} {pct(same, len(keys))}")
        totals["leads"][rub] = {}
        for i, a in enumerate(builds):
            for b in builds[i + 1:]:
                ahead_a = ahead_b = tied = 0
                for s in ss:
                    ca, cb = totals["slices"][s].get(a) or {}, totals["slices"][s].get(b) or {}
                    na, nb = sum(ca.values()), sum(cb.values())
                    if not (na and nb):
                        continue
                    x, y = ca.get("ok", 0) * nb, cb.get("ok", 0) * na
                    if x > y:
                        ahead_a += 1
                    elif y > x:
                        ahead_b += 1
                    else:
                        tied += 1
                n_s = ahead_a + ahead_b + tied
                if not n_s:
                    continue
                totals["leads"][rub][f"{a}~{b}"] = {"a": ahead_a, "b": ahead_b, "tied": tied, "n": n_s}
                way = "mixed" if ahead_a and ahead_b else ("level" if not (ahead_a or ahead_b) else f"{a if ahead_a else b} at or ahead in every slice")
                print(f"   {a}~{b} slice by slice: {a} ahead in {ahead_a}, {b} ahead in {ahead_b}, tied {tied}, of {n_s} ({way})")
    out_rows = []
    for s, v in slices.items():
        header, rs = rows[s]
        tc, sc = text_col(header), sect_col(header)
        for r in rs:
            out_rows.append([v["rubric"], s, r["id"], r.get(tc, ""), r.get(sc, ""), r.get("status", "")] + [marks.get((s, r["id"]), {}).get(b, {}).get("mark", "") for b in builds])
    write_csv(os.path.join(ctx.rdir(), "marks.csv"), ["rubric", "slice", "id", "clause", "section", "status"] + builds, out_rows)
    with open(os.path.join(ctx.rdir(), "totals.json"), "w") as f:
        json.dump(totals, f, indent=1)
        f.write("\n")
    m.setdefault("scoring", {})["totals"] = totals["rubrics"]
    m["scoring"]["agreement"] = totals["agreement"]
    m["scoring"]["leads"] = totals["leads"]
    m["scoring"]["aggregated_utc"] = now()
    ctx.save(m)
    refresh(ctx)
    print(f"\nwrote marks.csv ({len(out_rows)} rows) and totals.json in {os.path.relpath(ctx.rdir(), ctx.root)}")


def cmd_calibrate(args):
    ctx = Ctx(args, need_round=True).lock()
    m = ctx.manifest()
    slices, rows = load_round_rows(ctx)
    builds = [b["label"] for b in m["builds"]]
    first, _, _ = load_scores(ctx, m, slices, rows, builds)
    second, problems, _ = load_scores(ctx, m, slices, rows, builds, "calibration")
    for p in problems:
        print("FAIL " + p)
    n = same = stricter = looser = 0
    per = {}
    diffs = []
    for (s, i), bb in second.items():
        for b, r in bb.items():
            a = first.get((s, i), {}).get(b)
            if not a:
                continue
            key = f"{s}.{b}"
            per.setdefault(key, [0, 0, 0, 0])
            per[key][0] += 1
            n += 1
            if a["mark"] == r["mark"]:
                same += 1
                per[key][1] += 1
            else:
                diffs.append((key, i, a["mark"], r["mark"]))
                if a["mark"] == "ok":
                    stricter += 1
                    per[key][2] += 1
                elif r["mark"] == "ok":
                    looser += 1
                    per[key][3] += 1
    if not n:
        die("no calibration files match a score file")
    def shift(lo, st, rows_):
        return 100 * (lo - st) / rows_
    for k, (kn, ks, kst, klo) in per.items():
        print(f"{k}: same mark {ks}/{kn} {pct(ks, kn)}; net shift {shift(klo, kst, kn):+.1f} points (looser {klo}, stricter {kst})")
    print(f"ALL: same mark {same}/{n} {pct(same, n)}; second reviewer stricter on {stricter}, looser on {looser}, other {n - same - stricter - looser}; net shift {shift(looser, stricter, n):+.1f} points")
    print("Same mark says how markable the rubric is. The net shift is how far a total moves when another reviewer reads it: use it for changes between rounds.")
    print("Neither is a margin between builds in one round, since one reviewer marks a slice for every build. For that, read the slice-by-slice leads from aggregate.")
    write_csv(os.path.join(ctx.rdir(), "calibration", "differences.csv"), ["slice.build", "id", "first", "second"], diffs)
    m.setdefault("scoring", {})["calibration"] = {"rows": n, "same_mark": same, "second_stricter": stricter, "second_looser": looser,
                                                 "net_shift_points": round(shift(looser, stricter, n), 2),
                                                 "slices": {k: {"rows": v[0], "same": v[1], "stricter": v[2], "looser": v[3]} for k, v in per.items()}}
    ctx.save(m)
    refresh(ctx)
    if problems:
        sys.exit(2)


def _scored(ctx):
    m = ctx.manifest()
    slices, rows = load_round_rows(ctx)
    marks, _, _ = load_scores(ctx, m, slices, rows, [b["label"] for b in m["builds"]])
    return m, slices, rows, marks


def cmd_short(args):
    ctx = Ctx(args, need_round=True)
    m, slices, rows, marks = _scored(ctx)
    build_of(m, args.build)
    out = []
    for s, v in slices.items():
        header, rs = rows[s]
        tc, sc = text_col(header), sect_col(header)
        for r in rs:
            g = marks.get((s, r["id"]), {}).get(args.build)
            if g and g["mark"] != "ok":
                out.append([v["rubric"], s, r["id"], g["mark"], g["where"], g["note"], r.get(tc, ""), r.get(sc, "")])
    header = ["rubric", "slice", "id", "mark", "where", "note", "clause", "section"]
    if args.out:
        write_csv(args.out, header, out)
        print(f"{len(out)} rows short of ok for {args.build}: {args.out}")
    else:
        w = csv.writer(sys.stdout, lineterminator="\n")
        w.writerow(header)
        w.writerows(out)


def cmd_delta(args):
    ctx = Ctx(args, need_round=True)
    m, slices, rows, marks = _scored(ctx)
    a, b = args.a, args.b
    build_of(m, a), build_of(m, b)
    out = []
    count = collections.Counter()
    for s, v in slices.items():
        header, rs = rows[s]
        tc = text_col(header)
        for r in rs:
            ma = marks.get((s, r["id"]), {}).get(a, {}).get("mark")
            mb = marks.get((s, r["id"]), {}).get(b, {}).get("mark")
            if not ma or not mb or (ma == "ok") == (mb == "ok"):
                continue
            ahead = a if ma == "ok" else b
            count[(v["rubric"], ahead)] += 1
            other = marks[(s, r["id"])][b if ahead == a else a]
            out.append([v["rubric"], s, r["id"], ahead, ma, mb, other["where"], other["note"], r.get(tc, "")])
    for (rub, who), n in sorted(count.items()):
        print(f"{rub}: {who} conforms and the other does not on {n} rows")
    header = ["rubric", "slice", "id", "ahead", a, b, "where_in_the_other", "note", "clause"]
    if args.out:
        write_csv(args.out, header, out)
        print(f"wrote {args.out}")


def cmd_after(args):
    ctx = Ctx(args, need_round=True)
    m, slices, rows, marks = _scored(ctx)
    header, got = read_csv(args.file)
    if not {"slice", "id", "mark"} <= set(header):
        die("the re-score file needs columns slice,id,mark,where,note")
    short = {k for k, bb in marks.items() if bb.get(args.build, {}).get("mark") not in (None, "ok")}
    skipped = sorted(short - {(r["slice"], r["id"]) for r in got})
    trans = collections.Counter()
    left = []
    for r in got:
        before = marks.get((r["slice"], r["id"]), {}).get(args.build, {}).get("mark")
        if before is None:
            print(f"WARN {r['slice']}/{r['id']} is not in the round's marks for {args.build}")
            continue
        trans[(before, r["mark"])] += 1
        if r["mark"] != "ok":
            left.append(f"{r['slice']}/{r['id']}: {r['mark']} {r.get('note', '')}")
    for (x, y), n in sorted(trans.items()):
        print(f"{x} -> {y}: {n}")
    fixed = sum(n for (x, y), n in trans.items() if y == "ok")
    print(f"{fixed} of {len(short)} rows the build was short on are now ok; {len(left)} re-scored and still short; {len(skipped)} not re-scored")
    for k in skipped[:40]:
        print(f"  not re-scored: {k[0]}/{k[1]}")
    for l in left:
        print("  " + l[:160])


def cmd_trend(args):
    ctx = Ctx(args)
    for n in ctx.rounds():
        p = os.path.join(ctx.rdir(n), "totals.json")
        if not os.path.exists(p):
            continue
        with open(p) as f:
            t = json.load(f)
        for rub, bb in t["rubrics"].items():
            for b, d in bb.items():
                k = d.get("kept")
                extra = f"  kept rows {k['ok']}/{k['n']} {pct(k['ok'], k['n'])}" if k and k["n"] else ""
                print(f"round {n}  {rub:10} {b:12} {d.get('ok', 0)}/{d['n']} {pct(d.get('ok', 0), d['n'])}  contradicts {d.get('contradicts', 0)}{extra}")
        cal = (ctx.manifest(n).get("scoring") or {}).get("calibration")
        if cal:
            st, lo, rows_ = cal.get("second_stricter", 0), cal.get("second_looser", 0), cal["rows"]
            print(f"round {n}  calibration: net shift {100 * (lo - st) / rows_:+.1f} points over {rows_} marks (looser {lo}, stricter {st})")
    print("Compare the same builder across rounds, on kept rows. A new row an older spec never stated measures the spec.")
    print("A change no larger than the rounds' net shift is what a different reviewer would have moved it by.")


def cmd_stop_test(args):
    ctx = Ctx(args, need_round=True)
    p = os.path.join(ctx.rdir(), "totals.json")
    if not os.path.exists(p):
        die("no totals.json; run aggregate first")
    with open(p) as f:
        t = json.load(f)
    if not t.get("complete"):
        die("totals.json was written with --allow-incomplete. Finish the scoring and aggregate again before testing whether to stop.")
    beh = t["rubrics"].get("behavior") or next(iter(t["rubrics"].values()))
    passed = True
    for b, d in beh.items():
        conf = 100 * d.get("ok", 0) / d["n"]
        good = conf > 90 and d.get("contradicts", 0) < 10
        passed &= good
        print(f"{'PASS' if good else 'FAIL'} {b}: behavior {conf:.1f}% (needs over 90), contradicts {d.get('contradicts', 0)} (needs single figures)")
    print("Leave out of the test any builder the owner would not ship. Check by reading the review, not here:")
    print("  - no high-severity defect traces to the spec")
    print("  - the builds return the same thing for every contract the spec writes out")
    print("  - what they still disagree on is how it is built or drawn")
    print("numbers: " + ("pass" if passed else "not yet"))


def cmd_cleanup(args):
    ctx = Ctx(args)
    orca = ctx.cfg.get("orca", {}).get("cli") or os.environ.get("ORCA_CLI_COMMAND") or "ORCA"
    print("Nothing here is run for you. Show this list to the owner and get a yes before any of it.\n")
    for n in ctx.rounds():
        m = ctx.manifest(n, must=False)
        if not m:
            continue
        print(f"# round {n}" + (f" (Orca run {m['run_id']})" if m.get("run_id") else ""))
        for b in m["builds"]:
            wt = b.get("worktree")
            alive = bool(wt) and os.path.isdir(wt)
            print(f"- {b['label']}: worktree {wt} ({'present' if alive else 'gone'}), branch {b.get('branch')}, dispatch {b.get('dispatch')}")
            if alive:
                print(f"    {orca} worktree rm --help   # remove it through Orca, not git")
            if b.get("branch"):
                print(f"    git branch -D {shlex.quote(b['branch'])}; git push origin --delete {shlex.quote(b['branch'])}   # or tag it first: git tag {ctx.feature}-r{n}-{b['label']} {b.get('head', '')}")
        for v, base in (m.get("bases") or {}).items():
            print(f"- base ({v}): {base['branch']}" + (" (pushed)" if base.get("pushed") else ""))
            print(f"    git branch -D {shlex.quote(base['branch'])}" + (f"; git push origin --delete {shlex.quote(base['branch'])}" if base.get("pushed") else ""))
    cache = os.path.join(HOME, ".cache", "spec-eval", ctx.repo_name, ctx.feature)
    print(f"- scratch: {cache}")
    if ctx.cfg.get("cleanup_notes"):
        print(f"- project notes: {ctx.cfg['cleanup_notes']}")
    print("\nTag any build worth keeping before its branch goes. Per-worktree databases and build caches outlive a worktree: drop them too.")


# --------------------------------------------------------------------------- dashboard

SEVERITIES = ["critical", "high", "medium", "low"]


def read_defects(ctx, n):
    """runs/round-<n>/defects.csv: build,severity,what,where,cause,confidence."""
    p = os.path.join(ctx.rdir(n), "defects.csv")
    if not os.path.exists(p):
        return None, []
    header, rows = read_csv(p)
    out, bad = {}, []
    for r in rows:
        sev = (r.get("severity") or "").strip().lower()
        if sev not in SEVERITIES:
            bad.append(f"round {n} defects.csv: severity '{r.get('severity')}' is not one of {', '.join(SEVERITIES)}")
            continue
        d = out.setdefault(r.get("build", "").strip(), collections.Counter())
        d[sev] += 1
        if (r.get("cause") or "").strip().lower() == "spec":
            d["from_spec"] += 1
    return out, bad


def session_tokens(s):
    if not s:
        return None, None
    total = s.get("total") or sum(s.get(k, 0) or 0 for k in ("input", "cache_read", "cache_write", "output"))
    return total or None, s.get("output")


IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif")
ROUND_NOTES = [("findings.md", "What the reviewers found"), ("rubric-findings.md", "What the rubric writers found unclear in the spec")]


def shot_title(stem):
    return re.sub(r"^\d+[-_ ]*", "", stem).replace("-", " ").replace("_", " ").strip().capitalize() or stem


def round_screenshots(ctx, n, labels):
    """runs/round-<n>/screenshots/<label>/<shot>.<ext>, the same file names for every build.
    An optional screenshots/shots.json lists [{"name": stem, "title": ..., "note": ...}] in order."""
    root = os.path.join(ctx.rdir(n), "screenshots")
    if not os.path.isdir(root):
        return None
    runs = ctx.abs("runs")
    builds, stems = {}, set()
    for lab in labels:
        d = os.path.join(root, lab)
        if not os.path.isdir(d):
            continue
        files = {}
        for fn in sorted(os.listdir(d)):
            stem, ext = os.path.splitext(fn)
            if ext.lower() in IMAGE_EXTS:
                files[stem] = os.path.relpath(os.path.join(d, fn), runs).replace(os.sep, "/")
        if files:
            builds[lab] = files
            stems |= set(files)
    order = []
    sp = os.path.join(root, "shots.json")
    if not os.path.exists(sp) and (ctx.cfg.get("screenshots") or {}).get("shots_file"):
        sp = ctx.abs(ctx.cfg["screenshots"]["shots_file"])
    if os.path.exists(sp):
        with open(sp) as f:
            for s in json.load(f):
                order.append({"name": s["name"], "title": s.get("title") or shot_title(s["name"]), "note": s.get("note", "")})
    named = {s["name"] for s in order}
    order += [{"name": s, "title": shot_title(s), "note": ""} for s in sorted(stems - named)]
    return {"shots": order, "builds": builds} if builds or order else None


def dashboard_data(ctx):
    builders, rounds, warns = [], [], []
    prev = None
    for n in ctx.rounds():
        m = ctx.manifest(n, must=False)
        if not m:
            continue
        totals = {}
        tp = os.path.join(ctx.rdir(n), "totals.json")
        if os.path.exists(tp):
            with open(tp) as f:
                totals = json.load(f)
        slices = {}
        sp = os.path.join(ctx.rdir(n), "slices.json")
        if os.path.exists(sp):
            with open(sp) as f:
                slices = json.load(f)
        defects, bad = read_defects(ctx, n)
        warns += bad
        varies = m.get("varies")
        if not varies:
            if prev is None:
                varies = "first build of the spec"
            else:
                ch = []
                if prev.get("spec_sha256") != m.get("spec_sha256"):
                    ch.append("the spec was revised")
                if prev.get("design_sha256") != m.get("design_sha256"):
                    ch.append("a design doc was added" if not prev.get("design_sha256") else "the design doc was revised")
                was = {(b["label"], b.get("model")) for b in prev["builds"]}
                if was != {(b["label"], b.get("model")) for b in m["builds"]}:
                    ch.append("the builders changed")
                varies = "; ".join(ch) or "nothing recorded"
        builds = {}
        for b in m["builds"]:
            lab = b["label"]
            cur = next((x for x in builders if x["label"] == lab), None)
            if cur is None:
                cur = {"label": lab, "slot": len(builders) + 1}
                builders.append(cur)
            cur.update({"agent": b.get("agent"), "model": b.get("model"), "effort": b.get("effort"), "harness": b.get("harness")})
            conf = {rub: bb[lab] for rub, bb in (totals.get("rubrics") or {}).items() if lab in bb}
            state = "scored" if conf else "reported" if b.get("head") or b.get("reported_utc") else "building" if b.get("dispatch") else "not started"
            tot, outp = session_tokens(b.get("session"))
            evs = b.get("events", [])
            d = None
            if defects is not None:
                d = dict(defects.get(lab, {}))
            builds[lab] = {
                "state": state, "gets": b.get("gets"), "agent": b.get("agent"), "model": b.get("model"),
                "effort": b.get("effort"), "harness": b.get("harness"), "conformance": conf or None,
                "lines_added": b.get("lines_added"), "lines_by_area": b.get("lines_by_area"),
                "files_changed": b.get("files_changed"), "commits": b.get("commits"),
                "minutes": b.get("minutes"), "minutes_lost": b.get("minutes_lost") or 0,
                "tool_calls": (b.get("session") or {}).get("tool_calls"), "tokens_total": tot, "tokens_output": outp,
                "cost": (b.get("session") or {}).get("cost"),
                "nudges": b.get("nudges", 0), "retries": sum(e["kind"] == "retry" for e in evs),
                "questions": sum(e["kind"] == "question" for e in evs),
                "excluded": b.get("excluded_paths_touched"), "binaries_over_1mb": b.get("binaries_over_1mb"),
                "dependency_files": b.get("dependency_files"), "report_headings_missing": b.get("report_headings_missing"),
                "checks": {k: v.get("exit") for k, v in (b.get("checks") or {}).items()}, "defects": d,
            }
        cal = (m.get("scoring") or {}).get("calibration")
        reports = {}
        for b in m["builds"]:
            rp = os.path.join(ctx.root, b["report_file"]) if b.get("report_file") else None
            if rp and os.path.exists(rp):
                with open(rp) as f:
                    reports[b["label"]] = f.read()
        notes = []
        for name, title in ROUND_NOTES:
            p = os.path.join(ctx.rdir(n), name)
            if os.path.exists(p):
                with open(p) as f:
                    notes.append({"title": title, "text": f.read()})
        rounds.append({
            "n": n, "started_utc": m.get("started_utc") or min([b["started_utc"] for b in m["builds"] if b.get("started_utc")], default=None), "varies": varies,
            "spec_sha256": m.get("spec_sha256"), "design_sha256": m.get("design_sha256"),
            "rubric_rows": (m.get("rubric") or {}).get("rows"), "builds": builds,
            "calibration": {"rows": cal["rows"], "same_mark": cal["same_mark"], "stricter": cal.get("second_stricter", 0), "looser": cal.get("second_looser", 0)} if cal else None,
            "agreement": totals.get("agreement"), "leads": totals.get("leads"),
            "slices": {s: {"rubric": v["rubric"], "builds": (totals.get("slices") or {}).get(s, {})} for s, v in slices.items()} if totals else {},
            "screenshots": round_screenshots(ctx, n, [b["label"] for b in m["builds"]]),
            "reports": reports, "notes": notes,
        })
        prev = m
    return {"feature": ctx.feature, "generated_utc": now(), "builders": builders, "rounds": rounds}, warns


def write_dashboard(ctx, out=None):
    data, warns = dashboard_data(ctx)
    with open(os.path.join(SKILL, "assets", "dashboard.html")) as f:
        tpl = f.read()
    blob_ = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    path = out or ctx.abs("runs", "dashboard.html")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(tpl.replace("/*__DATA__*/null", blob_, 1))
    return path, warns


def refresh(ctx):
    """Called by every command that records something. A dashboard fault never fails the command."""
    try:
        path, warns = write_dashboard(ctx)
        for w in warns:
            print("WARN " + w)
        print(f"dashboard: {os.path.relpath(path, ctx.root)}")
    except Exception as e:  # noqa: BLE001
        print(f"WARN dashboard not refreshed: {e}", file=sys.stderr)


def cmd_dashboard(args):
    ctx = Ctx(args)
    path, warns = write_dashboard(ctx, args.out)
    for w in warns:
        print("WARN " + w)
    print(path)


# --------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(prog="se.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help_, rnd=True):
        p = sub.add_parser(name, help=help_)
        p.add_argument("--feature", help="feature name, when the repo has more than one spec-eval.json")
        if rnd:
            p.add_argument("--round", type=int)
        p.set_defaults(fn=fn)
        return p

    p = add("init", cmd_init, "write docs/<feature>/spec-eval.json", rnd=False)
    p.add_argument("--dir")
    p.usage = "se.py init --feature NAME [--dir docs/NAME]"
    add("status", cmd_status, "where the run stands and what is next", rnd=False)
    p = add("gate", cmd_gate, "record or list the owner's answers at the stops")
    p.add_argument("name", nargs="?")
    p.add_argument("--answer")
    p.add_argument("--list", action="store_true")
    add("preflight", cmd_preflight, "checks before a round is spent")
    p = add("base", cmd_base, "cut the branches the builders start from")
    p.add_argument("--trunk-ref")
    p.add_argument("--source", help="commit that holds the documents the builders get (default HEAD)")
    p.add_argument("--push", action="store_true")
    p = add("prompt", cmd_prompt, "render the builder prompt, word for word, and compare with the last round")
    p.add_argument("--accept-change", action="store_true")
    p = add("start", cmd_start, "write the script that starts the builders as Orca workers")
    p.add_argument("--only")
    add("record-start", cmd_record_start, "read the start receipts into the manifest")
    add("verify-start", cmd_verify_start, "check each worktree is on its base with this round's documents")
    p = add("event", cmd_event, "record a nudge, retry, permission prompt, question or note")
    p.add_argument("--build", required=True)
    p.add_argument("--kind", required=True, choices=["nudge", "retry", "permission", "question", "note"])
    p.add_argument("--text", required=True)
    p.add_argument("--utc")
    p.add_argument("--lost-min", type=int)
    p = add("collect", cmd_collect, "record a finished build: head, size, scope, session data, report")
    p.add_argument("--build", required=True)
    p.add_argument("--report-file")
    p.add_argument("--reported-utc")
    p = add("check", cmd_check, "run the project's checks in one build's worktree")
    p.add_argument("--build", required=True)
    p.add_argument("--only")
    p = add("rubric", cmd_rubric, "check the rubric, or freeze it for a round and cut the slices")
    p.add_argument("action", choices=["check", "freeze"])
    p = add("brief", cmd_brief, "render an agent brief with this run's paths filled in")
    p.add_argument("name")
    p.add_argument("--out")
    p.add_argument("--set", action="append", metavar="key=value")
    p = add("aggregate", cmd_aggregate, "validate every score file and compute every total")
    p.add_argument("--builds")
    p.add_argument("--allow-incomplete", action="store_true")
    add("calibrate", cmd_calibrate, "compare the second reviewer's marks with the first's")
    p = add("short", cmd_short, "rows a build is short of ok on, with the reviewer's file, line and note")
    p.add_argument("--build", required=True)
    p.add_argument("--out")
    p = add("delta", cmd_delta, "rows where one build conforms and another does not, each way")
    p.add_argument("a")
    p.add_argument("b")
    p.add_argument("--out")
    p = add("after", cmd_after, "compare a re-score of the fixed build with its marks in the round")
    p.add_argument("--build", required=True)
    p.add_argument("--file", required=True)
    add("trend", cmd_trend, "conformance by builder across rounds", rnd=False)
    add("stop-test", cmd_stop_test, "the numeric half of the test for leaving the spec alone")
    p = add("dashboard", cmd_dashboard, "rewrite runs/dashboard.html from the manifests and score files", rnd=False)
    p.add_argument("--out")
    add("cleanup", cmd_cleanup, "list what a run left behind, with the commands; runs nothing", rnd=False)

    signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    args = ap.parse_args()
    if args.cmd == "init" and not args.feature:
        die("init needs --feature")
    args.fn(args)


if __name__ == "__main__":
    main()
