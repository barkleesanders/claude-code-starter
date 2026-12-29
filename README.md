# Claude Code Starter

A portable, privacy-screened Claude Code configuration with reusable engineering
skills, specialist agents, and slash commands.

## New projects

[`start-project`](skills/start-project/SKILL.md) plans a new project before it is built: researched craft standards, success measures with a baseline, spiked assumptions, blind spots and gates, in a `PLAN.md` that [`plan_gate.py`](skills/start-project/scripts/plan_gate.py) checks.

## Install

```bash
git clone https://github.com/barkleesanders/claude-code-starter.git
cd claude-code-starter
./install.sh
```

The installer copies the curated public files into `~/.claude`. It does not
overwrite an existing `CLAUDE.md` unless you explicitly choose to replace it.

Personal and case-specific skills are intentionally kept in a separate private
repository and are never generated into this public repository.
