# inflight/ — not results. A crash snapshot of a run still in progress.

`backbone_sweep_audit.tar.gz` is a copy of the per-molecule audit records of
the cross-backbone gating sweep **while it was still running**. It exists for
one reason: the only durable storage this session has is a pushed commit.

## Why it exists

The sweep runs in the container's scratchpad. On 2026-12-19 the container
restarted mid-run and killed all six worker processes. The scratchpad happened
to survive that restart, but nothing guarantees it: the environment's own
notes say a reboot or routine cleanup can clear it, and that anything worth
keeping must be committed and pushed. At the time of the snapshot the
scratchpad held about five hours of CPU time that existed nowhere else.

This is the same mistake the M-JEPA work was told not to repeat — results left
on a machine's temporary disk — so it is not repeated here.

## What it is NOT

- **Not a records root.** `molsanity.audit.consensus_gate.census()` iterates
  the *directories* under `results/artifacts/`. This is a single file, outside
  `results/` entirely, so nothing discovers it, counts it in the census, or
  reads it into a table.
- **Not landed, and not a result.** No number in `RESULTS.md`, no macro in
  `paper/generated/macros.tex` and no figure derives from it. Landing happens
  through `scripts/land_arm.py`, which refuses an incomplete run, and has not
  been run for this sweep.
- **Not a resume point.** It holds `artifacts/audit/` only, not the trained
  checkpoints or the `.done` markers the stage cache keys on. Restoring it
  recovers the *records* for analysis; it does not let the sweep carry on from
  where it stopped. Checkpoints were left out deliberately — they are the bulk
  of the bytes and `.pt` files are gitignored anyway.

## Contents

One `bb_<arm>/artifacts/audit/` tree per worker, as laid out in the scratchpad:
`bb_{gcn,gat,attentivefp,mpnn,mpnn_benzene,mpnn_fluoride,mpnn_mmhard}`. The
MPNN arm is split by dataset across four directories; see `TASKS.md`.

Refreshed 2026-12-20: 564 `records.json` of a planned 720. GCN is complete at
180/180, and MPNN's MUTAG and MolMotif partitions finished clean
(`done: 36, failed: 0` each). Every arm's ledger reports **0 failed cells** —
the 18 stale `error_*AttentiveFP__PGExplainer*.log` files in the scratchpad all
predate the embedding fix, and each of those six cells now has a record.

The snapshot is refreshed when enough new work accumulates to be worth a
15 MB blob, not on every check: the scratchpad survived the one restart that
has happened, so this insures against a wipe that has not yet occurred, and a
snapshot per hour would bloat the repository for no gain.

## Delete it

Once the arms land through `scripts/land_arm.py`, this directory is redundant
and should be removed in the same commit that lands them.
