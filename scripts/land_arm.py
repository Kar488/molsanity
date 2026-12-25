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
* nothing in the run's ledger is marked failed;
* every arm agrees with its block's siblings about the molecules audited and
  the model they were scored against (``audit.consensus_gate``), since neither
  can depend on the attributor and a disagreement means one arm is wrong.

and, when the destination arm already holds seeds, unless a reproduction
control for the landing exists.

``--force`` overrides the completeness check for a deliberately partial
landing, and says so on stdout; it does not override the ledger check, since
a failed cell is a different thing from an unfinished one. ``--uncontrolled``
and ``--uncomparable`` override the reproduction-control and comparability
checks, each separately, for the same reason: these are distinct defects and
one override must not silently carry the others.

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
    cfg = yaml.safe_load(config.read_text(encoding="utf-8"))
    return list(cfg.get("seeds", [cfg.get("seed", 0)]))


def _planned_cells(config: Path) -> list[str]:
    """Cell directory names the config asks for, split suffix included.

    Checking only what is on disk is the wrong test: a run that stopped
    halfway leaves every finished cell intact and simply has no directory for
    the rest, so an on-disk check passes a half-finished arm. The planned set
    is what a complete run means.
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
                if not json.loads(recs.read_text(encoding="utf-8")):
                    problems.append(f"{cell.name}/seed-{seed}: empty records")
            except Exception as exc:  # noqa: BLE001
                problems.append(f"{cell.name}/seed-{seed}: unreadable ({exc})")
    return (not problems), problems


def uncomparable_arms(run: Path) -> list[str]:
    """Arms of this run that were not scored like their block's siblings.

    Two arms reached committed tables having audited a different molecule
    sample against a different predictor, and the tables were built, bolded and
    written up before anyone noticed. Nothing on the way in checked, and the
    check is cheap: within one (dataset, backbone, split, seed) the predicted
    class and the confidence cannot depend on which attributor was used, so a
    disagreement is a defect. Landing is the last point at which a sweep can be
    stopped before every downstream table reads it.
    """
    try:
        from molsanity.audit.consensus_gate import consensus_gate
    except Exception:  # noqa: BLE001 - torch-free, but do not block on an import
        return []
    report = consensus_gate(run / "artifacts" / "audit")
    out = []
    for v in report.flagged:
        seed = "flat" if v.seed is None else f"seed-{v.seed}"
        why = []
        if v.odd_sample:
            why.append(f"{v.n_shared} of {v.n_molecules} molecules shared with "
                       "its block")
        if v.pred_differs:
            why.append(f"{v.pred_differs}/{v.comparable} predicted classes differ")
        if v.conf_differs:
            why.append(f"{v.conf_differs}/{v.comparable} confidences differ "
                       f"(max gap {v.max_conf_gap:.4g})")
        out.append(f"{v.dataset}__{v.backbone}__{v.attributor}__{v.split} "
                   f"{seed}: " + "; ".join(why))
    for p in report.disagreeing_pairs:
        seed = "flat" if p.seed is None else f"seed-{p.seed}"
        out.append(f"{p.dataset}__{p.backbone}__{p.split} {seed}: "
                   f"{p.arms[0]} and {p.arms[1]} disagree "
                   f"({p.pred_differs}/{p.comparable} classes, "
                   f"{p.conf_differs} confidences); with two arms the gate "
                   "cannot say which is wrong")
    return out


_MATRIX_KEY = ("dataset", "backbone", "attributor", "split", "seed")


def _row_cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _merge_matrix(existing: str | None, incoming: str) -> str:
    """The incoming report's rows, over the existing report's other rows.

    Both files are a ``run_all`` report: prose, then one or more markdown
    tables, then a legend. Only rows of a table carrying the full cell key are
    merged; everything else — headings, legend, any table without that key —
    is taken from ``incoming``, because those parts describe the format rather
    than the cells.

    A row is replaced when its (dataset, backbone, attributor, split, seed)
    matches one the incoming report carries. Rows for cells the incoming
    report does not mention are kept verbatim from ``existing``, in their
    original order, so a partial landing adds to the arm's matrix instead of
    truncating it. With no existing report there is nothing to preserve and
    ``incoming`` is returned unchanged.
    """
    if existing is None:
        return incoming

    def keyed_rows(text: str) -> tuple[dict[tuple, str], list[str]]:
        """Row key -> row text, plus the key order seen."""
        rows: dict[tuple, str] = {}
        order: list[str] = []
        header: list[str] | None = None
        for line in text.splitlines():
            if not line.startswith("|"):
                header = None
                continue
            cells = _row_cells(line)
            low = [c.lower() for c in cells]
            if set(_MATRIX_KEY) <= set(low):
                header = low
                continue
            if header is None or all(set(c) <= set("-: ") for c in cells):
                continue
            if len(cells) != len(header):
                continue
            try:
                key = tuple(cells[header.index(k)] for k in _MATRIX_KEY)
            except ValueError:  # pragma: no cover - header lacks a key column
                continue
            rows[key] = line
            order.append(key)
        return rows, order

    new_rows, _ = keyed_rows(incoming)
    old_rows, old_order = keyed_rows(existing)
    if not new_rows or not old_rows:
        return incoming
    # Rows the arm holds for cells this run did not land. Order preserved.
    kept = [old_rows[k] for k in old_order if k not in new_rows]
    if not kept:
        return incoming

    # Splice them in after the incoming report's last matrix row, so the
    # table stays one table and the legend stays below it.
    lines = incoming.splitlines()
    last = max(i for i, ln in enumerate(lines)
               if ln.startswith("|") and _row_cells(ln) and
               tuple(_row_cells(ln)) and ln in set(new_rows.values()))
    out = lines[:last + 1] + kept + lines[last + 1:]
    return "\n".join(out) + ("\n" if incoming.endswith("\n") else "")


def ledger_failures(run: Path) -> list[str]:
    """Cells the run's own ledger marks failed, if it kept one."""
    out: list[str] = []
    for name in ("ledger.json", "artifacts/ledger.json",
                 "artifacts/run_ledger.json"):
        p = run / name
        if not p.exists():
            continue
        try:
            blob = json.loads(p.read_text(encoding="utf-8"))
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


CONTROL_GLOB = "reproduction_control*.json"


def landed_seeds(name: str) -> list[str]:
    """Seed directories the destination arm already holds, if it exists."""
    dest = REPO / "results" / "artifacts" / name
    if not dest.is_dir():
        return []
    return sorted({p.parent.name
                   for p in dest.glob("*/seed-*/records.json")})


def _diff_block(blob) -> dict | None:
    """The field-by-field diff inside a reproduction-control artifact.

    ``reproduction_diff`` returns the counts at the top level, but the
    artifacts written around it wrap them under a key (``vs_committed``) beside
    the git head and the date, so look one level down too rather than fixing
    one spelling.
    """
    if not isinstance(blob, dict):
        return None
    if "n_differing" in blob and "n_cells" in blob:
        return blob
    for value in blob.values():
        found = _diff_block(value)
        if found is not None:
            return found
    return None


def reproduction_controls(run: Path, name: str) -> list[tuple[Path, dict]]:
    """Reproduction controls covering this landing, with their diff counts.

    A new seed landed beside older ones is only comparable with them if the
    code has not moved the numbers in between, and the only thing that measures
    that is recomputing an old seed and diffing it (``reproduction_diff``). The
    control is looked for in the run, where it belongs -- it has to be computed
    before landing overwrites what it compares against -- and in the
    destination, where the 2026-12-17 third seeds put theirs.

    A control that reports differences is still a control: ``crossed_hard``
    landed with 1,611 differing field-molecules, all four GraphMask cells,
    deliberately. What must not happen is landing with no measurement at all.
    """
    dest = REPO / "results" / "artifacts" / name
    out: list[tuple[Path, dict]] = []
    for root in (run, dest):
        if not root.is_dir():
            continue
        for p in sorted(root.glob(CONTROL_GLOB)):
            try:
                blob = json.loads(p.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            counts = _diff_block(blob)
            if counts is not None and counts.get("n_cells"):
                out.append((p, counts))
    return out


def land(run: Path, name: str, config_name: str, dry: bool,
         only_seeds: list[int] | None = None,
         config_as: str | None = None) -> int:
    """Copy the run's cells into the arm, optionally one seed at a time.

    ``only_seeds`` exists because a controlled landing re-runs an arm at
    *all* of its seeds -- that is what makes the control a control -- but
    usually wants to land only the new one. Copying the recomputed earlier
    seeds too would quietly replace numbers the manuscript already reports,
    which is a different decision from adding a replicate and should be made
    deliberately rather than as a side effect. Omit it to copy every seed.

    ``config_as`` names the config in the destination. A run that adds a seed
    carries a config that lists every seed, so landing it under the existing
    name would make one file describe a directory it no longer matches; land
    it alongside instead, as ``config_seed2.yaml`` already is.
    """
    dest = REPO / "results" / "artifacts" / name
    audit = run / "artifacts" / "audit"
    wanted = (None if only_seeds is None
              else {f"seed-{s}" for s in only_seeds})
    moved = 0
    for cell in _cells(audit):
        target = dest / cell.name
        children = [c for c in cell.iterdir()
                    if wanted is None or not c.is_dir()
                    or not c.name.startswith("seed-") or c.name in wanted]
        if wanted is not None and not any(
                c.is_dir() and c.name in wanted for c in children):
            continue
        print(f"  {'would copy' if dry else 'copy'} {cell.name}"
              + ("" if wanted is None else f" ({', '.join(sorted(wanted))})"))
        if not dry:
            # Replace per seed directory, not per cell, so a run that covers
            # only some of the arm's seeds adds to it instead of truncating it.
            target.mkdir(parents=True, exist_ok=True)
            for child in children:
                sub = target / child.name
                if child.is_dir():
                    if sub.exists():
                        shutil.rmtree(sub)
                    shutil.copytree(child, sub)
                else:
                    shutil.copy2(child, sub)
        moved += 1
    # The run's RESULTS.md is computed over the run's own cells, which on a
    # per-seed landing include recomputed earlier seeds this landing leaves
    # behind, so it must not replace the arm's own report. It still has to
    # land, because the arm's test AUC per (backbone, seed) is parsed from
    # these reports and a seed whose report never arrives has no AUC at all --
    # silently. It goes in beside the others as RESULTS_seed<N>.md, the name
    # predictive_quality() already reads, which is also why a landing of
    # several seeds at once has no report name to use and keeps the default.
    report_as = "RESULTS.md"
    if wanted is not None:
        if len(only_seeds or []) != 1:
            raise SystemExit(
                "a per-seed landing of more than one seed has no report name: "
                "land them one seed at a time, or land the whole run")
        report_as = f"RESULTS_seed{only_seeds[0]}.md"
    extras = [(run / "RESULTS.md", report_as),
              (run / "artifacts" / "RESULTS.md", report_as),
              (run / config_name, config_as or config_name)]
    for src, as_name in extras:
        if src.exists():
            merged = None
            # Only a landing onto an arm that already holds a report can merge.
            # On a first landing there is nothing to merge with, and saying
            # "merged by cell" there would misdescribe the provenance of the
            # one file every downstream table parses.
            if as_name == "RESULTS.md" and (dest / as_name).exists():
                # A run that covers only part of the arm has a RESULTS.md
                # covering only that part, and copying it over the arm's own
                # report deletes the rows for every cell the run did not
                # touch. That happened once: landing a 28-cell MUTAG/MolMotif
                # reproduction onto the 70-cell selection arm cut its matrix
                # from 212 rows to 74 and took Benzene, FluorideCarbonyl and
                # MolMotifHard out of every downstream table that parses it.
                # The records were intact, so nothing but this report said
                # anything was wrong. Merge by cell instead: the run's rows
                # replace the arm's for the cells it landed, and the arm keeps
                # the rest.
                merged = _merge_matrix((dest / as_name).read_text(encoding="utf-8"),
                                       src.read_text(encoding="utf-8"))
            print(f"  {'would copy' if dry else 'copy'} {as_name}"
                  + ("" if merged is None else " (merged by cell)"))
            if not dry:
                dest.mkdir(parents=True, exist_ok=True)
                if merged is None:
                    shutil.copy2(src, dest / as_name)
                else:
                    (dest / as_name).write_text(merged, encoding="utf-8")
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
    ap.add_argument("--uncomparable", action="store_true",
                    help="land despite an arm that was scored on different "
                         "molecules or against a different predictor from its "
                         "block; prints that it did so")
    ap.add_argument("--uncontrolled", action="store_true",
                    help="land onto an arm that already holds seeds without a "
                         "reproduction control; prints that it did so")
    ap.add_argument("--seeds", default=None,
                    help="comma-separated seeds to copy, e.g. '3'. The run "
                         "must still be complete at every seed its config "
                         "lists -- that is what the reproduction control "
                         "measures -- but only these are written into the "
                         "arm. Default: all of them.")
    ap.add_argument("--config-as", dest="config_as", default=None,
                    help="name the run's config takes in the arm, e.g. "
                         "config_seed3.yaml, so it does not overwrite a "
                         "config that describes the seeds already there")
    args = ap.parse_args(argv)

    run = Path(args.run).resolve()
    ok, problems = check(run, args.config)
    failures = ledger_failures(run)
    uncomparable = uncomparable_arms(run)

    if failures:
        print("REFUSING: the run's ledger marks these cells failed:")
        for f in failures:
            print(f"  {f}")
        return 2
    if uncomparable and not args.uncomparable:
        print("REFUSING: these arms were not scored like their block's "
              "siblings, so their within-block numbers are not comparable:")
        for u in uncomparable:
            print(f"  {u}")
        print("\n  A shared molecule set and a shared predictor are "
              "preconditions of every within-block comparison downstream --\n"
              "  the bolded winner, the selection test, the Faber partition. "
              "Re-run the arm against the frozen\n  predictor and the shared "
              "sample, or pass --uncomparable to land it anyway and say so in "
              "LIMITATIONS.md.")
        return 3
    if uncomparable:
        print(f"--uncomparable given: landing {len(uncomparable)} arm(s) that "
              "are not comparable with their block. Say so in the commit "
              "message and in LIMITATIONS.md.")
        for u in uncomparable:
            print(f"  {u}")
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

    already = landed_seeds(args.name)
    if already:
        controls = reproduction_controls(run, args.name)
        if controls:
            for path, counts in controls:
                try:
                    where = path.relative_to(REPO)
                except ValueError:
                    where = path
                print(f"Reproduction control: {where} -- "
                      f"{counts['n_differing']} differing field-molecule(s) "
                      f"over {counts.get('n_records', '?')} record(s) in "
                      f"{counts['n_cells']} cell(s).")
        elif args.uncontrolled:
            print(f"--uncontrolled given: results/artifacts/{args.name} "
                  f"already holds {', '.join(already)} and this landing has "
                  f"no reproduction control, so the landed seeds cannot be "
                  f"told apart from a code change. Say so in the commit "
                  f"message and in LIMITATIONS.md.")
        else:
            print(f"REFUSING: results/artifacts/{args.name} already holds "
                  f"{', '.join(already)}, and no reproduction control for "
                  f"this landing was found in the run or the arm.")
            print("  A seed landed beside older ones is comparable with them "
                  "only if the code has not moved the numbers in between.")
            print("  Re-run the arm at ALL of its seeds, diff the ones that "
                  "already exist against the committed cells with")
            print("  molsanity.benchmark.crossed.reproduction_diff, and write "
                  f"the result to {run.name}/reproduction_control.json "
                  "before landing.")
            print("\nPass --uncontrolled to land without one.")
            return 3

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
    only = None
    if args.seeds is not None:
        only = [int(s) for s in args.seeds.split(",") if s.strip() != ""]
        have = {int(p.name.split("-")[1])
                for cell in _cells(run / "artifacts" / "audit")
                for p in cell.iterdir()
                if p.is_dir() and p.name.startswith("seed-")}
        absent = sorted(set(only) - have)
        if absent:
            print(f"REFUSING: --seeds names {absent}, which the run does not "
                  f"hold; it has {sorted(have)}.")
            return 4
    n = land(run, args.name, args.config, args.dry_run, only, args.config_as)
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
