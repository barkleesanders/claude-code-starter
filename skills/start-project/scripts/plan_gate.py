#!/usr/bin/env python3
"""plan_gate.py - no plan, no new project.

  check PLAN.md                 validate a plan
  brief FILE [--root DIR]       a task brief that starts a new project needs a passing plan
  objective TEXT [--root DIR]   same rule for a goal or objective line (`goal set`)
  --self-test                   planted fixtures; every refusal must fire

Exit 0 pass or not applicable, 1 REFUSE, 2 UNMEASURED (unreadable, empty, usage).
Part of the start-project skill. Call it from any dispatcher, hook or CI step that hands out work.
The gate checks shape, not truth: whether a cited standard or reading is real takes a reader.
"""
from __future__ import annotations

import os
import re
import sys
import tempfile

VERB = r"(?:build|create|start|scaffold|bootstrap|make|develop|launch|kick[ -]?off|stand up|spin up|set up)"
NOUN = r"(?:project|app|application|product|website|web ?app|mobile app|saas|extension|game|landing page|cli|dashboard)"
APPISH = r"(?:app|application|website|web ?app|mobile app|saas|extension|game)"
# Only an instruction counts ("Build ...", "please create ...", "we need to make ..."), so "fix the crash when
# users create a new project" and "add a button to start a new project" stay ordinary work.
LEAD = (r"(?:^[\s#>*\-\d.)]*|[,:]\s*|\b(?:and|then|please|let'?s|can you|could you|we(?:'ll| will| need to| should)?|"
        r"i want (?:you )?to|help me|goal:)\s+)")
TAIL = r"(?![\w-])(?![ -]+(?:icon|version|store|page wizard|wizard|section|link|button|release|record|entry|screen|tab|password|secret|token|key|id|certificate)\b)"
NEW_RE = re.compile(
    rf"{LEAD}(?P<verb>{VERB})\s+(?:me\s+)?(?:(?:a|an)\s+(?:brand[- ])?new|brand[- ]new|new)\s+(?:[\w.-]+\s){{0,3}}?(?P<noun>{NOUN}){TAIL}"
    rf"|{LEAD}(?P<verb2>{VERB})\s+me\s+(?:a|an)\s+(?:[\w.-]+\s){{0,3}}?(?:{NOUN}|tool|site|bot){TAIL}"
    rf"|{LEAD}(?P<verb3>{VERB})\s+(?:a|an)\s+(?:[\w.-]+\s){{0,2}}?{APPISH}{TAIL}(?=[^.]*?(?:\bfrom scratch\b|\bthat (?:tracks|lets|helps|manages)\b|\bfor (?:tracking|managing)\b))"
    rf"|\bwe need a new (?:{APPISH}){TAIL}"
    rf"|\b(?:needs|would like|i'?d like|i want|we want(?=\s+(?:a|an)\s+(?:brand[- ])?new\b))\s+(?:a|an)\s+(?:(?!(?:fix|bug|change|in|on|to|the|for|of|from|with)\b)[\w-]+\s){{0,4}}?(?:app|website|web app|site){TAIL}"
    rf"|{LEAD}(?:set up|build|make|create)\s+(?:a|an)\s+(?:website|web app|mobile app|app)\s+for\b"
    r"|\bgreenfield\b(?![- ]+(?:vs|or)\b)(?!\s+(?-i:[A-Z]))", re.I)
NEGATION_RE = re.compile(r"\b(?:no|not|never|don'?t|do not|without|instead of|rather than|avoid)\b(?:\s+[\w-]+){0,2}\s*$", re.I)
# A sentence that opens as repair work is not a new project ("Fix the bug: create a new project fails").
REPAIR_RE = re.compile(r"^[\s#>*\-\d.)]*(?:fix|debug|repair|troubleshoot)\b", re.I)
DECL_RE = re.compile(r"^\s*(?:[-*]\s*)?New-Project:\s*(\S.*)$", re.I | re.M)
TITLE_RE = re.compile(r"^[\s#>*_-]*new (?:project|app)\**\s*:\s*\S.*$", re.I | re.M)
PLACEHOLDER_RE = re.compile(r"\(?\s*(?:tbd|todo|fixme|later|n/?a|none|unknown|pending|soon|fill[ -]in|xxx|not (?:yet|run|tested|measured)|"
                            r"will\b|assumed?\b|\.\.\.)(?![\w/])|<[^>\n]{0,60}>", re.I)
SOURCE_RE = re.compile(r"https?://[^\s)|]+|(?:^|[\s`|])(?:~|\.{1,2})?/[\w./-]+|(?:^|[\s`|])[\w./-]+\.(?:md|txt|pdf|json|ya?ml|toml|html|py|[jt]s|sh)\b")
ARROW_RE = re.compile(r"->|\u2192")


def line_value(text: str, key: str) -> str:
    m = re.search(rf"^\s*(?:[-*]\s*)?{key}:[ \t]*(.*)$", text, re.I | re.M)
    return m.group(1).strip() if m else ""


def is_new_project(text: str) -> str:
    """The sentence or line that makes this a new project, or ''."""
    m = DECL_RE.search(text)
    if m and m.group(1).strip().lower() not in ("no", "none", "false"):
        return m.group(0).strip()
    m = TITLE_RE.search(text)
    if m:
        return m.group(0).strip()[:200]
    for line in text.splitlines():
        for sentence in re.split(r"(?<=[.;!?])\s+", line):
            if REPAIR_RE.match(sentence):
                continue
            for hit in NEW_RE.finditer(sentence):
                verb = next((g for g in ("verb", "verb2", "verb3") if hit.group(g)), None)
                before = sentence[: hit.start(verb) if verb else hit.start()]
                if NEGATION_RE.search(before):
                    continue
                # "create a new project in Asana" is a record in a tool, not a new project.
                if verb and hit.group("noun") and hit.group("noun").lower() == "project" \
                        and re.match(r"\s+(?:in|on)\s+(?:the\s+)?(?:[A-Z]|dashboard)", sentence[hit.end():]):
                    continue
                return sentence.strip()[:200]
    return ""


def sections(text: str) -> dict[str, str]:
    out: dict[str, list[str]] = {}
    cur, level = None, 0
    for line in text.splitlines():
        m = re.match(r"^(#{1,4})\s+(.*?)\s*$", line)
        if m:
            name = re.sub(r"^\d+[.)]\s*", "", m.group(2).lower())
            key = next((k for k in ("craft standards", "success measures", "riskiest assumptions",
                                    "blind spots", "gates") if name.startswith(k)), None)
            if key:
                cur, level = key, len(m.group(1))
                out.setdefault(cur, [])
                continue
            if cur and len(m.group(1)) <= level:
                cur = None
        if cur:
            out[cur].append(line)
    return {k: "\n".join(v) for k, v in out.items()}


def rows(body: str) -> list[str]:
    """List items and table data rows (header and divider dropped)."""
    items, table = [], []
    body = re.sub(r"\n[ \t]+(?=(?:\|\s*)?(?:result|check|spike|sabotage):)", " ", body, flags=re.I)
    for line in body.splitlines() + [""]:
        s = line.strip()
        if s.startswith("|"):
            table.append(s)
            continue
        if table:
            items += [r for r in table[1:] if not re.fullmatch(r"[|:\-\s]+", r)]
            table = []
        if re.match(r"^(?:[-*]|\d+\.)\s+\S", s):
            items.append(re.sub(r"^(?:[-*]|\d+\.)\s+", "", s))
        elif re.match(r"^(?:Gate|Blind spot|Spike|Assumption):", s, re.I):
            items.append(s)
    return items


def filled(cell: str) -> bool:
    bare = cell.strip().strip("`*")
    return len(bare) > 0 and not PLACEHOLDER_RE.match(bare)


def check_plan(text: str) -> list[str]:
    bad: list[str] = []
    s = sections(text)
    for name in ("craft standards", "success measures", "riskiest assumptions", "blind spots", "gates"):
        if name not in s:
            bad.append(f"section-missing: '## {name.title()}'")

    if "craft standards" in s:
        good = [r for r in rows(s["craft standards"]) if SOURCE_RE.search(r) and re.search(r"\bcheck:", r, re.I)
                and filled(re.split(r"\bcheck:", r, flags=re.I)[1])
                and not PLACEHOLDER_RE.match(re.split(r"\bcheck:", r, flags=re.I)[1].strip())]
        if len(good) < 3:
            bad.append(f"standards-thin: {len(good)} of 3 required rows '- <standard> | <source URL or path> | check: <how verified>'")

    if "success measures" in s:
        good = []
        for r in rows(s["success measures"]):
            cells = [c.strip() for c in r.strip("|").split("|")]
            # measure | how to read | baseline | target | as-of
            if (len(cells) >= 5 and all(filled(c) for i, c in enumerate(cells[:5])
                                        if not (i == 2 and c.lower() == "none (nothing built)")) and re.search(r"\d", cells[3])
                    and re.search(r"\d{4}-\d{2}-\d{2}", cells[4])):
                good.append(r)
        if not good:
            bad.append("measure-missing: need a row 'measure | how to read it | baseline | target (with a number) | as-of YYYY-MM-DD'")

    if "riskiest assumptions" in s:
        good = [r for r in rows(s["riskiest assumptions"])
                if (m := re.search(r"\bspike:\s*(.+?)\bresult:\s*(.+)$", r, re.I))
                and filled(m.group(1)) and filled(m.group(2))]
        if not good:
            bad.append("spike-missing: need '- <assumption> | spike: <what was run> | result: <what was observed>'")

    if "blind spots" in s:
        good = [r for r in rows(s["blind spots"])
                if ARROW_RE.search(r) and filled(ARROW_RE.split(r, maxsplit=1)[1])]
        if len(good) < 3:
            bad.append(f"blindspots-thin: {len(good)} of 3 required rows '- <what could go unseen> -> <check or mitigation>'")

    if "gates" in s:
        good = []
        for r in rows(s["gates"]):
            table = r.startswith("|")
            m = re.match(r"(?:Gate:\s*)?(.+?)\|(.+?)\|\s*(sabotage:\s*)?(.+)$", r.strip().strip("|"), re.I)
            if m and (table or m.group(3)) and all(filled(g) for g in (m.group(1), m.group(2), m.group(4))):
                good.append(r)
        if not good:
            bad.append("gate-missing: need 'Gate: <name> | <command> | sabotage: <planted failure it must refuse>'")
    return bad


def read(path: str) -> str:
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    if not text.strip():
        raise OSError("empty file")
    return text


def judge(text: str, root: str, what: str) -> int:
    why = is_new_project(text)
    if not why:
        return 0
    phase = line_value(text, "Project-Phase").lower()
    if re.fullmatch(r"plan(?:ning)?(?:[- ]only)?\s*(?:\([^)]*\))?\.?", phase):
        print("plan-gate: PASS (Project-Phase: plan; this run writes the plan and builds nothing)")
        return 0
    exc = line_value(text, "Plan-Exception")
    if len(exc.split()) >= 4 and not PLACEHOLDER_RE.match(exc) and "<" not in exc:
        print(f"plan-gate: EXCEPTION recorded: {exc}")
        return 0
    ref = line_value(text, "Plan").strip("`")
    ref = ref.split()[0] if ref else ""
    if ref:
        path = os.path.join(root, os.path.expanduser(ref))
        try:
            bad = check_plan(read(path))
        except OSError as e:
            bad = [f"plan-unreadable: {ref} ({e})"]
    else:
        bad = check_plan(text)
        if any(b.startswith("section-missing") for b in bad):
            bad = ["no-plan: no 'Plan: <path>' line and no inline plan sections"] + bad
    if not bad:
        print("plan-gate: PASS (plan checked)")
        return 0
    print(f"plan-gate: REFUSE new-project {what} without a passing plan. Matched: {why}")
    for b in bad:
        print(f"  {b}")
    print("  fix: run /start-project, write PLAN.md, add 'Plan: PLAN.md'; or 'Project-Phase: plan' to dispatch the planning itself.")
    return 1


GOOD_PLAN = """# Plan
## Craft standards
- Accessible names on controls | https://www.w3.org/TR/WCAG22/ | check: axe run has 0 violations
- Errors are typed | docs/standards/errors.md | check: lint rule no-throw-literal
- Secrets out of the tree | https://owasp.org/www-project-top-ten/ | check: gitleaks exits 0
## Success measures
| measure | how to read it | baseline | target | as-of |
|---|---|---|---|---|
| signup completion | analytics funnel query | 0% (not live) | 40% | 2026-12-29 |
## Riskiest assumptions
- the API allows bulk reads | spike: 100 calls with a test key | result: 100/100 ok in 12 s
## Blind spots
- provider outage -> retry queue with a dead-letter alert
- abuse signups -> rate limit per IP, test with 50 requests
- data loss on migration -> restore drill before launch
## Gates
Gate: tests | npm test | sabotage: break one assertion, gate must exit 1
"""


def self_test() -> int:
    fails: list[str] = []

    def expect(label: str, cond: bool) -> None:
        if not cond:
            fails.append(label)

    expect("good plan passes", not check_plan(GOOD_PLAN))
    for code, old, new in (
        ("standards-thin", "https://www.w3.org/TR/WCAG22/", "from memory"),
        ("standards-thin", "check: gitleaks exits 0", "check: TBD"),
        ("measure-missing", "| 40% |", "| TBD |"),
        ("measure-missing", "2026-12-29", "soon"),
        ("spike-missing", "result: 100/100 ok in 12 s", "result: pending"),
        ("blindspots-thin", "-> restore drill before launch", "-> later"),
        ("gate-missing", "sabotage: break one assertion, gate must exit 1", "sabotage: TODO"),
        ("section-missing", "## Gates", "## Other"),
    ):
        got = check_plan(GOOD_PLAN.replace(old, new))
        expect(f"{code} on {new!r}: {got}", any(g.startswith(code) for g in got))
    for code, old, new in (
        ("standards-thin", "check: gitleaks exits 0", "check: none"),
        ("standards-thin", "docs/standards/errors.md", "input/output"),
        ("spike-missing", "spike: 100 calls with a test key | ", ""),
        ("spike-missing", "result: 100/100 ok in 12 s", "result: will run next week"),
        ("gate-missing", "sabotage: break one assertion, gate must exit 1", "sabotage: none"),
    ):
        expect(f"{code} on {new!r}", any(g.startswith(code) for g in check_plan(GOOD_PLAN.replace(old, new))))
    for old, new in (("## Gates", "## 6. Gates"), ("outage -> retry", "outage \u2192 retry"),
                     ("docs/standards/errors.md", "STANDARDS.md"), (" | result: 100/100", "\n  result: 100/100"),
                     ("Gate: tests | npm test | sabotage: break one assertion, gate must exit 1",
                      "| gate | command | sabotage |\n|---|---|---|\n| tests | npm test | break one assertion |")):
        expect(f"accepts {new!r}: {check_plan(GOOD_PLAN.replace(old, new))}", not check_plan(GOOD_PLAN.replace(old, new)))
    expect("greenfield baseline accepted", not check_plan(GOOD_PLAN.replace("0% (not live)", "none (nothing built)")))
    for text in ("Our food bank needs a volunteer shift signup site, please set it up.",
                 "Set up a website for the neighborhood tool library so members can reserve tools.",
                 "I'd like an iPhone app that reminds my dad to take his meds."):
        expect(f"detect {text!r}", bool(is_new_project(text)))
    expect("ignore section", not is_new_project("Set up a new landing page section for the spring drive on our existing website."))
    for text in ("build me a tiny web app that tracks my houseplant watering", "Build me a web app for tracking plants",
                 "Build an app from scratch that syncs notes.", "Bootstrap a new app", "Set up a new Next.js app",
                 "We need a new app", "**New project**: ledger", "No frameworks: build a new web app",
                 "With no backend, build a new app", "Create a new CLI tool for me, a new cli"):
        expect(f"detect {text!r}", bool(is_new_project(text)))
    for text in ("Fix the crash when users create a new project in the dashboard", "Add a button to start a new project",
                 "Make the new app icon larger", "Launch the new app version to TestFlight",
                 "Create a new project in Asana", "Fix the greenfield-vs-brownfield toggle",
                 "Review the Greenfield Park parcel records", "### Fix new project wizard",
                 "Fix the bug: create a new project fails with 500", "The client needs a fix in the app",
                 "We want a faster website", "Set up a new app secret in CI", "Create a new app password for SMTP"):
        expect(f"ignore {text!r}", not is_new_project(text))
    for text in ("We want a new website.", "Fix the intake notes. Then build a new app.", "Build a new app for tenants.", "Greenfield rewrite of intake.", "New-Project: ledger",
                 "Please create a brand new website for the clinic.", "# New project: billing"):
        expect(f"detect {text!r}", bool(is_new_project(text)))
    for text in ("Fix the login bug.", "Do not rebuild this from scratch.", "Never create a new project for this.",
                 "Extend the Worker rather than start a new service.", "Add a new column to the app.",
                 "New-Project: no"):
        expect(f"ignore {text!r}", not is_new_project(text))
    with tempfile.TemporaryDirectory() as d:
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            expect("brief without plan refused", judge("Build a new app.", d, "brief") == 1)
            expect("missing plan file refused", judge("Build a new app.\nPlan: PLAN.md", d, "brief") == 1)
            expect("plan phase passes", judge("Build a new app.\nProject-Phase: plan", d, "brief") == 0)
            expect("phase prose refused", judge("Build a new app.\nProject-Phase: planning done, now build", d, "brief") == 1)
            expect("unfilled exception refused", judge("Build a new app.\nPlan-Exception: <reason why it is skipped>", d, "brief") == 1)
            expect("thin exception refused", judge("Build a new app.\nPlan-Exception: ok", d, "brief") == 1)
            with open(os.path.join(d, "PLAN.md"), "w") as f:
                f.write(GOOD_PLAN)
            expect("good plan file passes", judge("Build a new app.\nPlan: PLAN.md", d, "brief") == 0)
    for f in fails:
        print("FAIL", f)
    print(f"plan_gate self-test: {'FAIL' if fails else 'PASS'} ({len(fails)} failures)")
    return 1 if fails else 0


def main(argv: list[str]) -> int:
    if argv == ["--self-test"]:
        return self_test()
    root = None
    if "--root" in argv:
        i = argv.index("--root")
        if i + 1 >= len(argv):
            print("plan-gate: UNMEASURED --root needs a value")
            return 2
        root = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    if len(argv) != 2 or argv[0] not in ("check", "brief", "objective"):
        print("usage: plan_gate.py check PLAN.md | brief FILE [--root DIR] | objective TEXT [--root DIR] | --self-test")
        return 2
    cmd, arg = argv
    try:
        if cmd == "objective":
            root = root or os.getcwd()
            # An objective is often one line, so the phase marker may sit inside it.
            if re.search(r"\bProject-Phase:\s*plan(?:ning)?\s*(?:$|[.;])", arg, re.I):
                arg += "\nProject-Phase: plan"
            # A plan already in the project directory counts for an objective.
            if not line_value(arg, "Plan") and os.path.isfile(os.path.join(root, "PLAN.md")):
                arg += "\nPlan: PLAN.md"
            return judge(arg, root, "objective")
        text = read(arg)
        if cmd == "brief":
            return judge(text, root or os.path.dirname(os.path.abspath(arg)), "brief")
    except OSError as e:
        print(f"plan-gate: UNMEASURED {e}")
        return 2
    bad = check_plan(text)
    for b in bad:
        print(f"plan-gate: REFUSE {b}")
    if not bad:
        print("plan-gate: PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
