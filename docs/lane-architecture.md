# Lane architecture delta (generic public edition)

A reusable section for the generic engineering/research skills (`code`,
`ship`, `goal`, `deepsearch`, `debug`, `autoresearch`). It describes roles,
not any one person's machines: adopters map each role to their own
infrastructure. Product names below (Daytona, Artifacts-style branch repos,
Workers Builds) are examples of a role, not requirements — any equivalent
that preserves the properties works.

## Role map

| Role | Example instantiation | Property that matters |
| --- | --- | --- |
| Orchestrator host | A small always-on cloud VM ("the Oracle" in some setups) | Coordinates everything; holds no build state |
| Pooled model seats | Several model accounts/tokens behind one router | Rotation + failover; no single seat is a queue |
| Ephemeral sandboxes | Daytona-style throwaway cloud sandboxes | Parallel, disposable, minutes to create |
| Artifact repo | A branch-per-task git remote | Checkpoint/transport for work in progress |
| Cloud builds | Workers Builds-style push-to-deploy | Push a branch, the platform builds and deploys |
| Cold archive storage | A network share / object storage ("the Share") | Backup and offload only; never in a hot path |
| Local workstation | A desktop/mini-class machine ("the Mini") | Immovable steps only (see test below) |

## The rules

### 1. Orchestrator + pooled seats for everything

One orchestrator coordinates all work — planning, coding agents, audits,
research fan-out, shipping — and draws on a shared pool of model seats with
rotation and failover. Seats are accounts/tokens, so the same pool (and the
same limits) serves every host; a second host does not double capacity.
When a seat hits a limit or fails, switch seat/lane in the same pass.
Never wait on one seat, and never treat a pool-wide gateway error as dead
credentials without checking the seats directly.

### 2. Parallel by default

Every multi-item task fans out in parallel by default, without waiting to be
asked: independent items each get their own lane (sandbox, seat, model)
simultaneously, and the coordinator only integrates. Serial execution is the
exception and carries the burden of proof — name the real dependency or
shared-state constraint, item by item. Report wall-clock time from
concurrency plus critical path; agent-hours are work volume, not elapsed
duration, and are never presented as a schedule.

### 3. Question the machine in the path

Before optimizing inside a lane, ask: (1) what single machine, queue, or
seat serializes this? (2) Is there a cloud-native/parallel path that
removes it? (3) What is the measured time of each? A queue, a disk waiter,
a copy-relocation step, or a "wait for X to finish" step is a design defect
until the parallel path is proven worse with numbers. Speed claims are
measured, not aspirational: quote the lane timings you actually observed.

### 4. Coding and deploys run in sandboxes, end to end

The whole flow — checkout, install, build, test gates, merge transport,
migration, deploy, live verification — runs in ephemeral sandboxes on
artifact-repo branches, in parallel where independent. Deploys default to
cloud builds wired straight to the artifact repo: push, and the platform
builds and deploys (tens of seconds in the reference setup). Sandboxes are
the fallback for gates and non-platform targets. Right-size sandboxes and
stop idle ones; oversized idle sandboxes burn budget quietly.

### 5. Cold storage stays cold

Shared/network storage is archive, backup, and offload only. No coding
workdir, checkout, install, build, gate, deploy transport, session
relocation, or hot-path log/state file lives there — network filesystems
turn every one of those into a serial bottleneck. Moving a session means
checkpointing to an artifact branch, ending it, and restarting in a
sandbox; copying a worktree across a share is not a migration path.

### 6. The local workstation is immovable-only

The local machine keeps only steps that provably cannot move: a GUI browser
session, a credential that cannot leave the machine, a hardware-attached
device, or a send path that demonstrably works better locally (named, with
evidence, per lane). Everything else runs in the cloud lanes. A local
disk/load refusal is a lane defect: reroute to a sandbox in the same pass,
never queue behind the local machine or ask a human to free disk.

### 7. Watcher at assignment

Every work-assigning message gets its watcher/check-in created in the same
turn, in the conversation where the work was asked for. The watcher reports
milestones, repeated blockers, and completion with evidence; stays silent
on no-change; and removes itself when done. Work completed synchronously in
the same turn is the only exception. Nobody should have to ask "is it
done?" — the watch exists before the question can. Background work is
registered at launch on a mechanism that survives restarts, and after any
outage the registered work is swept and verified before new work starts.
Interrupted work is outcome-unknown until verified against the system of
record, then reported unprompted.

### 8. Evidence and freshness

- A rule is not shipped until it is published to every consumer and
  pull-verified there; a stale local copy silently re-serializes work.
- Before relying on a skill whose local copy could be stale, hash-check it
  against the registry; on mismatch, follow the registry version and heal
  the local copy. Registry unreachable: proceed locally, note freshness
  unverified, never block on it.
- "Shipped" means tested in the deployed environment, with the proof named.
  Declared-shipped is not proof-complete; proof-owed items stay named.
- Counts carry unit, scope, and as-of date from a census of that exact
  matter. A spot check is never reported as an audit, and absence claims
  state the scope searched.

## Where this delta lands, per skill

| Skill | Insertion |
| --- | --- |
| `code` | Rules 1–6 as the default execution design; fan-out stated in every brief |
| `ship` | Rules 4–6 as the deploy design; local refusal = reroute same pass |
| `goal` | Rules 2, 3, 7 in decomposition: parallel lanes, bottleneck test, watcher at assignment |
| `deepsearch` | Rules 1–3, 8: parallel research lanes, measured lane times, scoped counts |
| `debug` | Rule 3 first: is the bug a serial bottleneck in disguise? Rule 8 evidence bar |
| `autoresearch` | Rules 1–2, 7–8: parallel experiment lanes, watched runs, census before claims |

## Adoption checklist

1. Name your orchestrator host, seat pool, sandbox provider, artifact repo,
   cloud-build service, cold archive, and local workstation — one line each.
2. Measure the old lane and the new lane on the same task; keep the numbers.
3. Wire cloud builds to the artifact repo and prove push-to-live once.
4. Move one real coding task end to end into a sandbox; delete the local
   worktree path from the brief template so it cannot creep back.
5. Add the watcher-at-assignment step to your task-intake template.
6. Publish the updated skills to every consumer and pull-verify each copy.
