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

The installer copies the curated skills, agents and commands into your Claude
Code configuration directory:

1. `$CLAUDE_CONFIG_DIR`, when set (the variable Claude Code itself reads);
2. otherwise `$CLAUDE_CONFIG_HOME`, for setups made with earlier versions of
   this installer;
3. otherwise `~/.claude`.

```bash
CLAUDE_CONFIG_DIR=/path/to/config ./install.sh
```

Your own files are never replaced silently:

- If a skill, agent or command file the starter ships already exists with
  different content, the old copy is moved into one timestamped backup
  directory, `<config dir>/backups/claude-code-starter-YYYYmmdd-HHMMSS/`,
  under the same relative path, before the packaged file is copied in. The
  installer prints how many files it backed up and where.
- Files that are already identical are left alone, so running the installer
  again creates no new backup.
- Files the starter does not ship are never touched.
- An existing `CLAUDE.md` is always kept. To take the starter's version,
  move yours aside and run the installer again.

To restore a file, copy it back from the backup directory.

Run the installer's tests, which use temporary home directories only, with
`bash tests/test-install.sh`.

Personal and case-specific skills are intentionally kept in a separate private
repository and are never generated into this public repository.
