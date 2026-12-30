#!/usr/bin/env bash
#
# Install the starter's skills, agents and commands into the Claude Code
# configuration directory.
#
# Target directory, first match wins:
#   1. $CLAUDE_CONFIG_DIR   (the variable Claude Code itself reads)
#   2. $CLAUDE_CONFIG_HOME  (kept for setups made with older versions of this installer)
#   3. $HOME/.claude
#
# Files are never replaced silently. When a packaged skill, agent or command
# file already exists in the target with different content, the existing copy
# is moved into one timestamped backup directory,
#   <target>/backups/claude-code-starter-YYYYmmdd-HHMMSS/
# under the same relative path, before the packaged file is copied in.
# Identical files are left untouched, so running the installer again creates
# no backup. Files the starter does not ship are never touched, and an
# existing CLAUDE.md is never replaced.

set -euo pipefail

SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ -n "${CLAUDE_CONFIG_DIR:-}" ]; then
  TARGET_DIR="$CLAUDE_CONFIG_DIR"
elif [ -n "${CLAUDE_CONFIG_HOME:-}" ]; then
  TARGET_DIR="$CLAUDE_CONFIG_HOME"
else
  TARGET_DIR="$HOME/.claude"
fi

SECTIONS=(skills agents commands)
BACKUP_DIR=""
installed=0
updated=0
unchanged=0
backed_up=0

# Create the backup directory on first use, so a run that changes nothing
# leaves no empty backup behind. A numeric suffix keeps two runs in the same
# second from sharing a directory.
ensure_backup_dir() {
  if [ -n "$BACKUP_DIR" ]; then
    return
  fi
  local base candidate n
  base="$TARGET_DIR/backups/claude-code-starter-$(date +%Y%m%d-%H%M%S)"
  candidate="$base"
  n=2
  while [ -e "$candidate" ] || [ -L "$candidate" ]; do
    candidate="$base-$n"
    n=$((n + 1))
  done
  mkdir -p "$candidate"
  BACKUP_DIR="$candidate"
}

# Move whatever is at <target>/<rel> (file, symlink or directory) into the
# backup directory under the same relative path.
backup_path() {
  local rel="$1"
  ensure_backup_dir
  mkdir -p "$(dirname "$BACKUP_DIR/$rel")"
  mv "$TARGET_DIR/$rel" "$BACKUP_DIR/$rel"
  backed_up=$((backed_up + 1))
}

# Make sure every parent of <target>/<rel> is a directory. Anything else in
# the way is backed up, never deleted.
ensure_parent_dirs() {
  local rel="$1" parent="" part
  local -a parts
  IFS='/' read -r -a parts <<<"$(dirname "$rel")"
  for part in "${parts[@]}"; do
    parent="${parent:+$parent/}$part"
    if [ -d "$TARGET_DIR/$parent" ]; then
      continue
    fi
    if [ -e "$TARGET_DIR/$parent" ] || [ -L "$TARGET_DIR/$parent" ]; then
      backup_path "$parent"
    fi
    mkdir -p "$TARGET_DIR/$parent"
  done
}

install_file() {
  local rel="$1"
  local src="$SOURCE_DIR/$rel"
  local dest="$TARGET_DIR/$rel"

  ensure_parent_dirs "$rel"

  if [ -f "$dest" ] && cmp -s "$src" "$dest"; then
    unchanged=$((unchanged + 1))
    return
  fi

  if [ -e "$dest" ] || [ -L "$dest" ]; then
    backup_path "$rel"
    updated=$((updated + 1))
  else
    installed=$((installed + 1))
  fi
  cp -p "$src" "$dest"
}

mkdir -p "$TARGET_DIR"

for section in "${SECTIONS[@]}"; do
  if [ ! -d "$SOURCE_DIR/$section" ]; then
    continue
  fi
  while IFS= read -r -d '' src; do
    install_file "${src#"$SOURCE_DIR"/}"
  done < <(find "$SOURCE_DIR/$section" -type f -print0 | sort -z)
done

if [ ! -e "$TARGET_DIR/CLAUDE.md" ] && [ ! -L "$TARGET_DIR/CLAUDE.md" ]; then
  cp "$SOURCE_DIR/CLAUDE.md" "$TARGET_DIR/CLAUDE.md"
  claude_md="installed"
else
  claude_md="already present, left unchanged"
fi

printf 'Claude Code Starter installed in %s\n' "$TARGET_DIR"
printf '  %d new, %d replaced, %d already up to date; CLAUDE.md %s\n' \
  "$installed" "$updated" "$unchanged" "$claude_md"
if [ "$backed_up" -gt 0 ]; then
  printf 'Backed up %d existing file(s) that differed to %s\n' \
    "$backed_up" "$BACKUP_DIR"
else
  printf 'No existing files differed, so no backup was made.\n'
fi
