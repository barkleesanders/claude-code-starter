---
name: start-project
description: "Plan a new project before building it: research craft standards, set success measures with a baseline, spike the riskiest assumptions, list blind spots and define gates that fail on bad input, all in a PLAN.md that a checker validates. Use for greenfield work such as 'start a new project' or 'build a new app'; skip for changes to an existing project."
---

# Start project: no plan, no build

Craft standards, success measures, blind spots and gates come before the build. Skip only for a change to an
existing project. A new project never skips, however small: a tiny one gets a short plan (one research round, three
standards rows, one measure, one spike, three blind spots, one gate). The output is `PLAN.md` in the project
directory.

## 1. Goal
One sentence: what exists at the end, for whom. Keep the goal apart from the process.

## 2. Craft standards
1. Name the domain, artifact, user, where it ships, and everyone who can reject it (law, platform or store,
   protocol owner, professional body, buyer).
2. Search tiers top down; a higher tier wins, a lower one may add, never waive.
   T1 binding (statute, regulation, platform rules, contract). T2 consensus (ISO, IETF, W3C, NIST, industry body).
   T3 owner or practitioner guide. T4 (blogs, talks, forums, AI summaries, snippets) leads only, never support a gate.
3. VERIFIED = the clause read this run at the issuer's URL, with edition, date, and not superseded. Otherwise say
   UNVERIFIED. An unverified T1 item that could make the build unlawful or rejected blocks the build (owner decides).
4. Keep the binding word: MUST fails the build, SHOULD fails unless a written reason accepts it, MAY never blocks.
   A pass condition is a number or an observable yes/no, never "fast", "secure", "user-friendly".
5. Enough when every rejector has a searched answer and one more round, worded differently and including
   "common violations / failed audit", adds no new MUST. At most 3 rounds, then list the gaps.

## 3. Success measures
One row for the project now; add one per subsystem after design (step 6). Run the read command now to get the
baseline (greenfield: `none (nothing built)`, never invented). Feed the read command a planted bad input
(greenfield: a fake record or an empty stub): a measure that cannot tell bad from good is replaced. The target is
the owner's: without one write `<number> (proposed)`, ask, and keep building unless the owner asked to approve the
plan first.

## 4. Riskiest assumptions: spike them before design
Rank by cost-if-wrong times how unsure. Data, access, quota, price and the real user surface go first. For each:
pass/fail written first, a throwaway run in a scratch directory, then `result:` with what was observed. A read is
not a result. A failed spike changes the goal or design now. Ask the owner only what no run can settle.

## 5. Blind spots
Premortem: "90 days on, this failed. Why?" (if you can, give a fresh agent the goal and spike results, not your reasoning).
Cover no consumer, silent failure, 10x/100x, cost, stale data, one-way doors, no verifier, a gamed measure.
At least 3, each `-> spike | gate | measure | accepted (owner, review date)`.

## 6. Gates and design
Design after the spikes. Build the check that drives the real surface before the features. Every mechanical gate
is shown to FAIL on a planted bad case before its pass counts. Judgment-only rules name an owner, a reason and a
review date.

## PLAN.md (the checker reads exactly this)

```markdown
# Plan: <name>
## Craft standards
- <standard and level> | <source URL or repo path> | check: <command or observation that can fail>
(3 or more rows)
## Success measures
| measure | how to read it | baseline | target | as-of |
|---|---|---|---|---|
| <what> | <command or query> | <today> | <number> | YYYY-MM-DD |
## Riskiest assumptions
- <assumption> | spike: <what was run> | result: <what was observed>
## Blind spots
- <what could go unseen> -> <check or mitigation>
(3 or more rows)
## Gates
Gate: <name> | <command> | sabotage: <planted failure it must refuse>
```

## Check and hand-off

```bash
python3 -I -B ~/.claude/skills/start-project/scripts/plan_gate.py check PLAN.md   # 0 pass, 1 refuse, 2 unreadable
python3 -I -B ~/.claude/skills/start-project/scripts/plan_gate.py --self-test
```

Then `goal set` with a `Plan: PLAN.md` line, one deliverable per measure and gate; `code` builds against the gates;
`ship` re-reads the measures; `debug` adds each correction back as a gate or blind spot.
`goal set` refuses a new-project objective without a passing plan; the lines in `code`, `ship` and `debug` are
written instructions only. The `deepsearch` skill is a good method for step 2.

A brief that hands a new project to another agent carries `Plan: PLAN.md`, or the plan sections inline, or
`Project-Phase: plan` (that run only writes the plan), or `Plan-Exception: <reason>` (the owner's call; an agent
never adds it to get past the check). To refuse the rest mechanically, have your dispatcher, hook or CI step run
`plan_gate.py brief <file>` and stop on any non-zero exit.

Limits: the checker recognizes common wordings of "new project", not every one (a `New-Project: <name>` line is the
reliable trigger), and it tests the shape of a plan, not whether its sources and results are true. Whether a cited
standard says what the row claims takes a reader.

Background: RFC 2119 for MUST/SHOULD/MAY; poteto on planning with evidence
(x.com/poteto/status/2097732320606507506).
