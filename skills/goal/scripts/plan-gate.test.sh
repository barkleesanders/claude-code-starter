#!/usr/bin/env bash
# `goal set` refuses a new project without a plan (real entry point, throwaway HOME).
# PLAN_GATE_SKILLS=<dir holding goal/ and start-project/> overrides the tree under test.
set -u
SK="${PLAN_GATE_SKILLS:-$(cd "$(dirname "$0")/../.." && pwd)}"
G="$SK/goal/scripts/goal.sh"; PG="$SK/start-project/scripts/plan_gate.py"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
export HOME="$T/home"; mkdir -p "$HOME" "$T/p"; cd "$T/p" || exit 2
export CLAUDE_GOAL_NO_BD=1
fail=0
want() { local label="$1" rc="$2"; shift 2; "$@" >"$T/out" 2>&1; local got=$?
  [ "$got" = "$rc" ] && echo "ok $label" || { echo "FAIL $label (rc=$got want $rc): $(tail -3 "$T/out")"; fail=1; }; }
want "new project without plan refused" 3 bash "$G" set "Build a new app for tenants"
want "no goal written on refusal" 1 bash -c "ls '$HOME'/.claude/state/goal/*.json 2>/dev/null | grep -q ."
want "ordinary objective sets" 0 bash "$G" set "Fix the login bug"
want "planning goal sets" 0 bash "$G" set "Build a new app. Project-Phase: plan"
python3 -I -B -c 'import runpy,sys; open("PLAN.md","w").write(runpy.run_path(sys.argv[1])["GOOD_PLAN"])' "$PG"
want "new project with passing plan sets" 0 bash "$G" set "Build a new app for tenants"
printf '## Gates\nTBD\n' > PLAN.md
want "broken plan refused" 3 bash "$G" set "Build a new app for tenants"
exit $fail
