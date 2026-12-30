#!/usr/bin/env bash
#
# Tests for install.sh. Every run uses a throwaway HOME (and config
# directory) under a temporary directory, so the real ~/.claude is never
# touched.
#
#   bash tests/test-install.sh

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INSTALL="$REPO_DIR/install.sh"

WORK="$(mktemp -d "${TMPDIR:-/tmp}/claude-starter-test.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT

# Belt and braces: even a call that forgets to pass HOME stays in $WORK.
export HOME="$WORK/default-home"
mkdir -p "$HOME"
unset CLAUDE_CONFIG_DIR CLAUDE_CONFIG_HOME

PASS=0
FAIL=0
CURRENT=""

ok() { PASS=$((PASS + 1)); }
fail() {
  FAIL=$((FAIL + 1))
  printf '  FAIL [%s] %s\n' "$CURRENT" "$*"
}
check() { # check <description> <command...>
  local desc="$1"
  shift
  if "$@"; then ok; else fail "$desc"; fi
}
start() {
  CURRENT="$1"
  printf '%s\n' "$1"
}

new_home() {
  local h
  h="$(mktemp -d "$WORK/home.XXXXXX")"
  printf '%s\n' "$h"
}

# run_install <home> [VAR=value ...] -- runs install.sh with a clean config
# environment and the given HOME; output goes to $WORK/out.
run_install() {
  local home="$1"
  shift
  if ! env -u CLAUDE_CONFIG_DIR -u CLAUDE_CONFIG_HOME HOME="$home" "$@" \
    bash "$INSTALL" >"$WORK/out" 2>&1; then
    fail "install.sh exited non-zero: $(tail -n 3 "$WORK/out")"
  fi
}

count_backups() { # count_backups <config dir>
  if [ -d "$1/backups" ]; then
    find "$1/backups" -mindepth 1 -maxdepth 1 -type d | wc -l | tr -d ' '
  else
    echo 0
  fi
}

only_backup() { # path of the single backup directory, if any
  if [ -d "$1/backups" ]; then
    find "$1/backups" -mindepth 1 -maxdepth 1 -type d | head -n 1
  else
    printf '%s\n' "$1/backups/(none)"
  fi
}

same() { cmp -s "$1" "$2"; }
contains() { grep -qF -- "$2" "$1"; }
file_is() { [ "$(cat "$1")" = "$2" ]; }

SKILL=skills/ship/SKILL.md
AGENT=agents/lint.md
COMMAND=commands/changelog.md
for f in "$SKILL" "$AGENT" "$COMMAND" CLAUDE.md; do
  [ -f "$REPO_DIR/$f" ] || { echo "fixture missing from repo: $f" >&2; exit 2; }
done

# ---------------------------------------------------------------------------
start "fresh install into an empty HOME"
H="$(new_home)"
run_install "$H"
C="$H/.claude"
check "skill installed" same "$REPO_DIR/$SKILL" "$C/$SKILL"
check "agent installed" same "$REPO_DIR/$AGENT" "$C/$AGENT"
check "command installed" same "$REPO_DIR/$COMMAND" "$C/$COMMAND"
check "CLAUDE.md installed" same "$REPO_DIR/CLAUDE.md" "$C/CLAUDE.md"
check "every packaged file installed" \
  diff -rq "$REPO_DIR/skills" "$C/skills"
check "no backup directory" [ ! -e "$C/backups" ]
check "reports no backup" contains "$WORK/out" "no backup was made"
check "executable bit kept" [ -x "$C/skills/token-usage/token-usage.py" ]

# ---------------------------------------------------------------------------
start "a user's own skill, agent and command are backed up, not destroyed"
H="$(new_home)"
C="$H/.claude"
mkdir -p "$C/skills/ship" "$C/agents" "$C/commands" "$C/skills/my-private"
printf 'MY OWN\n' >"$C/$SKILL"
printf 'MY OWN AGENT\n' >"$C/$AGENT"
printf 'MY OWN COMMAND\n' >"$C/$COMMAND"
printf 'PRIVATE\n' >"$C/skills/my-private/SKILL.md"
printf 'MY CLAUDE\n' >"$C/CLAUDE.md"
cp "$REPO_DIR/agents/git-safety.md" "$C/agents/git-safety.md"
touch -t 200001010000 "$C/agents/git-safety.md"
touch -t 200101010000 "$WORK/mtime-ref"
run_install "$H"
check "packaged skill now in place" same "$REPO_DIR/$SKILL" "$C/$SKILL"
check "packaged agent now in place" same "$REPO_DIR/$AGENT" "$C/$AGENT"
check "packaged command now in place" same "$REPO_DIR/$COMMAND" "$C/$COMMAND"
check "exactly one backup directory" [ "$(count_backups "$C")" = 1 ]
B="$(only_backup "$C")"
check "backup name is timestamped" \
  bash -c '[[ "$(basename "$1")" =~ ^claude-code-starter-[0-9]{8}-[0-9]{6}$ ]]' _ "$B"
check "old skill saved with its path" file_is "$B/$SKILL" "MY OWN"
check "old agent saved with its path" file_is "$B/$AGENT" "MY OWN AGENT"
check "old command saved with its path" file_is "$B/$COMMAND" "MY OWN COMMAND"
check "backup holds only the 3 changed files" \
  [ "$(find "$B" -type f | wc -l | tr -d ' ')" = 3 ]
check "backup is outside skills/agents/commands" \
  bash -c 'case "$1" in "$2"/skills/*|"$2"/agents/*|"$2"/commands/*) exit 1;; esac' _ "$B" "$C"
check "output gives the count" contains "$WORK/out" "Backed up 3 existing file(s)"
check "output gives the location" contains "$WORK/out" "$B"
check "unrelated user skill untouched" file_is "$C/skills/my-private/SKILL.md" "PRIVATE"
check "existing CLAUDE.md untouched" file_is "$C/CLAUDE.md" "MY CLAUDE"
check "identical file not rewritten" \
  [ "$WORK/mtime-ref" -nt "$C/agents/git-safety.md" ]

start "second run makes no new backup"
run_install "$H"
check "still exactly one backup directory" [ "$(count_backups "$C")" = 1 ]
check "reports no backup" contains "$WORK/out" "no backup was made"
check "reports 0 replaced" contains "$WORK/out" "0 new, 0 replaced"

start "a later change in the same second gets its own backup directory"
printf 'EDITED AGAIN\n' >"$C/$SKILL"
run_install "$H"
printf 'AND AGAIN\n' >"$C/$SKILL"
run_install "$H"
check "three backup directories" [ "$(count_backups "$C")" = 3 ]
check "first edit still kept" \
  bash -c 'grep -rlx "EDITED AGAIN" "$1/backups" >/dev/null' _ "$C"
check "second edit kept" \
  bash -c 'grep -rlx "AND AGAIN" "$1/backups" >/dev/null' _ "$C"

# ---------------------------------------------------------------------------
start "symlinked file: the link is backed up, its target is not modified"
H="$(new_home)"
C="$H/.claude"
mkdir -p "$C/skills/ship" "$H/dotfiles"
printf 'MY OWN\n' >"$H/dotfiles/ship.md"
ln -s "$H/dotfiles/ship.md" "$C/$SKILL"
run_install "$H"
check "real file keeps its content" file_is "$H/dotfiles/ship.md" "MY OWN"
check "packaged skill now a regular file" \
  bash -c '[ -f "$1" ] && [ ! -L "$1" ]' _ "$C/$SKILL"
check "link saved in backup" [ -L "$(only_backup "$C")/$SKILL" ]

start "a file where a skill directory should be is backed up"
H="$(new_home)"
C="$H/.claude"
mkdir -p "$C/skills"
printf 'NOT A DIR\n' >"$C/skills/ship"
run_install "$H"
check "skill directory installed" same "$REPO_DIR/$SKILL" "$C/$SKILL"
check "blocking file saved" file_is "$(only_backup "$C")/skills/ship" "NOT A DIR"

# ---------------------------------------------------------------------------
start "CLAUDE_CONFIG_DIR is honoured"
H="$(new_home)"
ALT="$WORK/alt config"
run_install "$H" CLAUDE_CONFIG_DIR="$ALT"
check "installed into CLAUDE_CONFIG_DIR" same "$REPO_DIR/$SKILL" "$ALT/$SKILL"
check "CLAUDE.md in CLAUDE_CONFIG_DIR" [ -f "$ALT/CLAUDE.md" ]
check "nothing written to ~/.claude" [ ! -e "$H/.claude" ]
check "output names CLAUDE_CONFIG_DIR" contains "$WORK/out" "installed in $ALT"

start "CLAUDE_CONFIG_DIR wins over CLAUDE_CONFIG_HOME"
H="$(new_home)"
run_install "$H" CLAUDE_CONFIG_DIR="$H/dir" CLAUDE_CONFIG_HOME="$H/home"
check "installed into CLAUDE_CONFIG_DIR" [ -f "$H/dir/$SKILL" ]
check "CLAUDE_CONFIG_HOME not used" [ ! -e "$H/home" ]
check "~/.claude not used" [ ! -e "$H/.claude" ]

start "CLAUDE_CONFIG_HOME still works when CLAUDE_CONFIG_DIR is unset"
H="$(new_home)"
run_install "$H" CLAUDE_CONFIG_HOME="$H/legacy"
check "installed into CLAUDE_CONFIG_HOME" [ -f "$H/legacy/$SKILL" ]
check "~/.claude not used" [ ! -e "$H/.claude" ]

start "empty CLAUDE_CONFIG_DIR falls back to ~/.claude"
H="$(new_home)"
run_install "$H" CLAUDE_CONFIG_DIR=
check "installed into ~/.claude" [ -f "$H/.claude/$SKILL" ]

# ---------------------------------------------------------------------------
printf '\n%d passed, %d failed\n' "$PASS" "$FAIL"
[ "$FAIL" -eq 0 ]
