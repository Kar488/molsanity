#!/usr/bin/env python3
"""Move a finished run's artifacts into ``results/artifacts/<name>/``.

Landing an arm by hand is three copies and a regeneration, which is exactly
the kind of step that gets done slightly differently each time. The parts
worth automating are not the copies but the checks before them: a run that
stopped early, or whose ledger records a failed cell, must not be landed as
though it were complete, because every table downstream reads the directory
and not the log.

Refuses to land unless:

* the run's own ``RESULTS.md`` and config are present;
* every cell directory holds records for every seed the config lists;
* nothing in the run's ledger is marked failed.

``--force`` overrides the completeness check for a deliberately partial
landing, and says so on stdout; it does not override the ledger check, since
a failed cell is a different thing from an unfinished one.

Usage::

    python scripts/land_arm.py --from /path/to/run --name crossed_mm \\
        --config crossed.yaml [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent


def _seeds(config: Path) -> list:
    cfg = yaml.safe_load(config.read_text())
    return list(cfg.get("seeds", [cfg.get("seed", 0)]))


def _planned_cells(config: Path) -> list[str]:
    """Cell directory names the config asks for, split suffix included.

    Checking only what is on disk is the wrong test: a run that stopped
    halfway leaves every finished cell intact and simply has no directory for
    the rest, so an on-disk check passes a half-finished arm. The planned set
    is what a complete run means.
    """
    cfg = yaml.safe_load(config.read_text())
    splits = [cfg.get("split", {}).get("kind", "scaffold")]
    splits += [s for s in (cfg.get("extra_splits") or []) if s not in splits]
    out = []
    for cell in cfg.get("cells", []):
        for split in splits:
            out.append(f"{cell['dataset']}__{cell['backbone']}"
                       f"__{cell['attributor']}__{split}")
    return sorted(set(out))


def _cells(audit_root: Path) -> list[Path]:
    return sorted(p for p in audit_root.iterdir()
                  if p.is_dir() and "__" in p.name)


def check(run: Path, config_name: str) -> tuple[bool, list[str]]:
    """Return ``(ok, problems)`` without touching anything."""
    problems: list[str] = []
    audit = run / "artifacts" / "audit"
    if not audit.is_dir():
        return False, [f"no audit directory under {run}"]

    results = run / "RESULTS.md"
    if not results.exists():
        results = run / "artifacts" / "RESULTS.md"
    if not results.exists():
        problems.append("no RESULTS.md in the run")

    config = run / config_name
    if not config.exists():
        problems.append(f"no {config_name} in the run")

    seeds = _seeds(config) if config.exists() else []
    cells = _cells(audit)
    if not cells:
        problems.append("no cell directories")
    if config.exists():
        have = {c.name for c in cells}
        missing = [c for c in _planned_cells(config) if c not in have]
        for c in missing:
            problems.append(f"{c}: planned by the config, no directory")
    for cell in cells:
        for seed in seeds:
            recs = cell / f"seed-{seed}" / "records.json"
            if not recs.exists():
                problems.append(f"{cell.name}: missing seed-{seed} records")
                continue
            try:
                if not json.loads(recs.read_text()):
                    problems.append(f"{cell.name}/seed-{seed}: empty records")
            except Exception as exc:  # noqa: BLE001
                problems.append(f"{cell.name}/seed-{seed}: unreadable ({exc})")
    return (not problems), problems


def ledger_failures(run: Path) -> list[str]:
    """Cells the run's own ledger marks failed, if it kept one."""
    out: list[str] = []
    for name in ("ledger.json", "artifacts/ledger.json",
                 "artifacts/run_ledger.json"):
        p = run / name
        if not p.exists():
            continue
        try:
            blob = json.loads(p.read_text())
        except Exception:  # noqa: BLE001
            continue
        rows = blob if isinstance(blob, list) else blob.get("cells", [])
        for row in rows:
            if isinstance(row, dict) and str(
                    row.get("status", "")).lower() in {"failed", "error"}:
                out.append(str(row.get("cell") or row.get("cell_id") or row))
    return out


def orphaned_seeds(run: Path, name: str) -> dict[str, list[str]]:
    """Seeds the landed arm holds that this run would delete.

    ``land`` used to replace each cell directory wholesale, which is correct
    for a run that covers the arm and silently destructive for one that does
    not: landing a seed-2-only run onto a two-seed arm removed seeds 0 and 1
    and left a one-seed arm that every downstream table read as complete. The
    procedure note in TASKS.md worked around it by telling the next person to
    copy the seed directories by hand. This reports it instead.
    """
    dest = REPO / "results" / "artifacts" / name
    audit = run / "artifacts" / "audit"
    out: dict[str, list[str]] = {}
    if not dest.is_dir() or not audit.is_dir():
        return out
    for cell in _cells(audit):
        target = dest / cell.name
        if not target.is_dir():
            continue
        have = {p.name for p in cell.iterdir()
                if p.is_dir() and p.name.startswith("seed-")}
        there = {p.name for p in target.iterdir()
                 if p.is_dir() and p.name.startswith("seed-")}
        lost = sorted(there - have)
        if lost:
            out[cell.name] = lost
    return out


def land(run: Path, name: str, config_name: str, dry: bool) -> int:
    dest = REPO / "results" / "artifacts" / name
    audit = run / "artifacts" / "audit"
    moved = 0
    for cell in _cells(audit):
        target = dest / cell.name
        print(f"  {'would copy' if dry else 'copy'} {cell.name}")
        if not dry:
            # Replace per seed directory, not per cell, so a run that covers
            # only some of the arm's seeds adds to it instead of truncating it.
            target.mkdir(parents=True, exist_ok=True)
            for child in cell.iterdir():
                sub = target / child.name
                if child.is_dir():
                    if sub.exists():
                        shutil.rmtree(sub)
                    shutil.copytree(child, sub)
                else:
                    shutil.copy2(child, sub)
        moved += 1
    for src, as_name in ((run / "RESULTS.md", "RESULTS.md"),
                         (run / "artifacts" / "RESULTS.md", "RESULTS.md"),
                         (run / config_name, config_name)):
        if src.exists():
            print(f"  {'would copy' if dry else 'copy'} {as_name}")
            if not dry:
                dest.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest / as_name)
    return moved


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--from", dest="run", required=True)
    ap.add_argument("--name", required=True,
                    help="directory name under results/artifacts/")
    ap.add_argument("--config", default="crossed.yaml")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true",
                    help="land despite missing cells (never despite a failed "
                         "cell); prints that it did so")
    args = ap.parse_args(argv)

    run = Path(args.run).resolve()
    ok, problems = check(run, args.config)
    failures = ledger_failures(run)

    if failures:
        print("REFUSING: the run's ledger marks these cells failed:")
        for f in failures:
            print(f"  {f}")
        return 2
    if not ok:
        print(f"{'WARNING' if args.force else 'REFUSING'}: "
              f"{len(problems)} problem(s):")
        for p in problems[:20]:
            print(f"  {p}")
        if len(problems) > 20:
            print(f"  ... and {len(problems) - 20} more")
        if not args.force:
            print("\nPass --force to land a deliberately partial arm.")
            return 1
        print("\n--force given: landing a PARTIAL arm. Say so in the commit "
              "message and in LIMITATIONS.md.")

    kept = orphaned_seeds(run, args.name)
    if kept:
        seen = sorted({s for v in kept.values() for s in v})
        print(f"NOTE: {len(kept)} cell(s) in the landed arm hold seed(s) "
              f"{', '.join(seen)} that this run does not cover. They are "
              f"kept, not replaced, so the arm will hold more seeds than "
              f"{args.config} lists. Land that config alongside the existing "
              f"one (as crossed/config_seed2.yaml does) rather than letting a "
              f"single config misdescribe the directory.")

    print(f"Landing {run} -> results/artifacts/{args.name}")
    n = land(run, args.name, args.config, args.dry_run)
    print(f"{n} cell(s).")
    if args.dry_run:
        print("Dry run; nothing written.")
        return 0
    print("\nNext, in this order:")
    print("  PYTHONPATH=. python paper/figs/make_tables.py")
    print("  PYTHONPATH=. python paper/figs/make_figures.py")
    print("  python paper/make_submission_abstract.py")
    print("  python -m pytest tests/test_macros_resolve.py "
          "tests/test_paper_checks.py tests/test_caption_claims.py "
          "tests/test_supplementary.py -q")
    return 0


if __name__ == "__main__":
    sys.exit(main())
