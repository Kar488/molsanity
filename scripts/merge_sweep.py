#!/usr/bin/env python3
"""Merge the audit trees of a sweep that was run as several processes.

The cross-backbone gating sweep was not run as one job. It was split by
backbone, and MPNN was split again by dataset, so its 240 cell directories are
spread over seven run directories in a scratchpad. ``scripts/land_arm.py``
takes one run directory and one config, so the trees have to become one run
before anything can land.

Doing that by hand is a ``cp -r`` per arm, which is exactly the step that
quietly loses a directory or overwrites one arm with another's records. The
checks are what matter here, not the copies:

* **The partitions must be disjoint.** Each was given a different slice of the
  matrix, so a cell directory that appears in two runs means two processes
  computed the same cell. That is not a merge conflict to resolve by picking
  one -- it means the partitioning was wrong, and the merge refuses.
* **The merge must be complete.** The union of what lands has to equal what the
  parent config plans, cell for cell. A sweep that stopped early leaves every
  finished cell intact and simply has no directory for the rest, so counting
  what is on disk cannot detect it; only the planned set can.
* **Nothing is renamed or reinterpreted.** Cell directories keep their names
  and records keep their bytes. This script moves files and merges ledgers; it
  computes no metric and writes no number into any result.

``RESULTS.md`` in the merged run is a provenance record, not a results
document: ``land_arm.py`` requires the file to exist, and what belongs in it is
where each cell came from, so that a landed arm can be traced back to the
process that produced it.

Usage::

    python scripts/merge_sweep.py --out /path/to/merged \\
        --config selection_backbones.yaml \\
        /path/to/bb_gcn /path/to/bb_gat ...
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from collections import defaultdict
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent


def planned_cells(config: Path) -> list[str]:
    """Cell directory names the config asks for, split suffix included.

    Deliberately the same derivation as ``land_arm._planned_cells``: if the two
    disagreed, a merge could satisfy this script and then be refused at
    landing, or worse, pass both while meaning different things.
    """
    cfg = yaml.safe_load(config.read_text(encoding="utf-8"))
    splits = [cfg.get("split", {}).get("kind", "scaffold")]
    splits += [s for s in (cfg.get("extra_splits") or []) if s not in splits]
    out = []
    for cell in cfg.get("cells", []):
        for split in splits:
            out.append(f"{cell['dataset']}__{cell['backbone']}"
                       f"__{cell['attributor']}__{split}")
    return sorted(set(out))


def _cell_dirs(run: Path) -> list[Path]:
    audit = run / "artifacts" / "audit"
    if not audit.is_dir():
        return []
    return sorted(p for p in audit.iterdir() if p.is_dir() and "__" in p.name)


def _digest(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def survey(runs: list[Path]) -> tuple[dict[str, Path], list[str]]:
    """Map each cell name to the run that holds it; report any overlap."""
    owner: dict[str, Path] = {}
    seen: dict[str, list[Path]] = defaultdict(list)
    for run in runs:
        for cell in _cell_dirs(run):
            seen[cell.name].append(run)
            owner.setdefault(cell.name, run)
    clashes = []
    for name, holders in sorted(seen.items()):
        if len(holders) > 1:
            where = ", ".join(str(h) for h in holders)
            clashes.append(f"{name}: computed by more than one run ({where})")
    return owner, clashes


def check(runs: list[Path], config: Path, seeds: list) -> tuple[dict, list[str]]:
    owner, problems = survey(runs)
    have = set(owner)
    want = set(planned_cells(config))

    for name in sorted(want - have):
        problems.append(f"{name}: planned by {config.name}, in no run")
    for name in sorted(have - want):
        problems.append(f"{name}: present on disk, not planned by {config.name}")

    for name in sorted(have & want):
        for seed in seeds:
            recs = owner[name] / "artifacts" / "audit" / name / f"seed-{seed}" / "records.json"
            if not recs.exists():
                problems.append(f"{name}: missing seed-{seed} records")
                continue
            try:
                if not json.loads(recs.read_text(encoding="utf-8")):
                    problems.append(f"{name}/seed-{seed}: empty records")
            except Exception as exc:  # noqa: BLE001
                problems.append(f"{name}/seed-{seed}: unreadable ({exc})")
    return owner, problems


def merge_ledgers(runs: list[Path], out: Path) -> dict:
    """Concatenate the runs' ledgers, tagging each row with its source."""
    rows = []
    for run in runs:
        for name in ("artifacts/ledger.json", "ledger.json",
                     "artifacts/run_ledger.json"):
            p = run / name
            if not p.exists():
                continue
            try:
                blob = json.loads(p.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            got = blob if isinstance(blob, list) else blob.get("cells", [])
            for row in got:
                if isinstance(row, dict):
                    row = dict(row)
                    row.setdefault("source_run", run.name)
                rows.append(row)
            break
    ledger = {"cells": rows}
    (out / "artifacts").mkdir(parents=True, exist_ok=True)
    (out / "artifacts" / "ledger.json").write_text(json.dumps(ledger, indent=2), encoding="utf-8")
    return ledger


def write_provenance(out: Path, owner: dict[str, Path], runs: list[Path],
                     config: Path, seeds: list, failures: list[str]) -> None:
    by_run: dict[str, list[str]] = defaultdict(list)
    for name, run in owner.items():
        by_run[run.name].append(name)

    lines = [
        "# Merged sweep — provenance, not results",
        "",
        "This directory is not a run. It is the audit trees of several runs",
        f"copied into one place so that `scripts/land_arm.py` can check them",
        f"against `{config.name}` as a single arm. No number here was computed",
        "by this merge; every record is a byte copy of the one the original",
        "process wrote.",
        "",
        f"- Config: `{config.name}` ({len(planned_cells(config))} cell "
        f"directories planned, seeds {list(seeds)})",
        f"- Cell directories merged: {len(owner)}",
        f"- Records: {sum(1 for _ in (out / 'artifacts' / 'audit').glob('*/seed-*/records.json'))}",
        "",
        "## Which process produced which cells",
        "",
        "| Source run | Cell directories |",
        "| --- | --- |",
    ]
    for run in runs:
        lines.append(f"| `{run.name}` | {len(by_run.get(run.name, []))} |")
    lines += [
        "",
        "## Ledger",
        "",
        "The runs' ledgers are concatenated into `artifacts/ledger.json`, each",
        "row tagged with the `source_run` that wrote it. Failed cells reported",
        f"by the merged ledger: **{len(failures)}**.",
    ]
    if failures:
        lines += ["", "```"] + failures + ["```"]
    lines.append("")
    (out / "RESULTS.md").write_text("\n".join(lines), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="+", type=Path,
                    help="run directories to merge (each holding artifacts/audit/)")
    ap.add_argument("--out", required=True, type=Path,
                    help="destination run directory to create")
    ap.add_argument("--config", required=True,
                    help="config that plans the whole sweep: a name under "
                         "configs/, or a path to one")
    ap.add_argument("--dry-run", action="store_true",
                    help="check and report; copy nothing")
    ap.add_argument("--allow-partial", action="store_true",
                    help="merge an incomplete sweep, for inspection only; "
                         "land_arm.py will still refuse it without --force")
    args = ap.parse_args(argv)

    config = Path(args.config)
    if not config.exists():
        config = REPO / "configs" / args.config
    if not config.exists():
        print(f"no such config: {args.config}", file=sys.stderr)
        return 2

    runs = [r.resolve() for r in args.runs]
    missing = [r for r in runs if not (r / "artifacts" / "audit").is_dir()]
    if missing:
        for r in missing:
            print(f"no audit directory under {r}", file=sys.stderr)
        return 2

    cfg = yaml.safe_load(config.read_text(encoding="utf-8"))
    seeds = list(cfg.get("seeds", [cfg.get("seed", 0)]))

    owner, problems = check(runs, config, seeds)

    overlaps = [p for p in problems if "computed by more than one run" in p]
    incomplete = [p for p in problems if p not in overlaps]

    print(f"{len(owner)} cell directories across {len(runs)} runs; "
          f"{len(planned_cells(config))} planned by {config.name}")
    for p in problems:
        print(f"  problem: {p}")

    if overlaps:
        print("\nrefusing: the partitions are not disjoint. A cell computed "
              "twice means the split was wrong, and picking one copy would "
              "hide that.", file=sys.stderr)
        return 1
    if incomplete and not args.allow_partial:
        print(f"\nrefusing: {len(incomplete)} problem(s). Pass --allow-partial "
              "to merge anyway for inspection.", file=sys.stderr)
        return 1

    if args.dry_run:
        print("\ndry run: nothing copied")
        return 0

    out = args.out.resolve()
    audit_out = out / "artifacts" / "audit"
    audit_out.mkdir(parents=True, exist_ok=True)
    for name, run in sorted(owner.items()):
        src = run / "artifacts" / "audit" / name
        dst = audit_out / name
        if dst.exists():
            print(f"refusing: {dst} already exists", file=sys.stderr)
            return 1
        shutil.copytree(src, dst)

    shutil.copy2(config, out / config.name)
    ledger = merge_ledgers(runs, out)
    failures = [str(r.get("cell") or r.get("cell_id") or r)
                for r in ledger["cells"]
                if isinstance(r, dict)
                and str(r.get("status", "")).lower() in {"failed", "error"}]
    write_provenance(out, owner, runs, config, seeds, failures)

    n = sum(1 for _ in audit_out.glob("*/seed-*/records.json"))
    print(f"\nmerged into {out}")
    print(f"  {len(owner)} cell directories, {n} records, "
          f"{len(failures)} failed cells in the merged ledger")
    print(f"\nnext: python scripts/land_arm.py --from {out} "
          f"--name selection_backbones --config {config.name} --dry-run")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
