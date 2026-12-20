"""The sweep merge must refuse the two failures that would land silently.

A merge of several runs' audit trees has exactly two ways to be wrong that no
downstream check would catch:

* two partitions computed the same cell, and the merge picked one copy, so the
  arm that was overwritten is simply gone from the record; and
* the sweep stopped early, and the merge is a complete-looking directory with
  cells missing.

Both are silent: the merged tree is well-formed either way, every table
downstream reads the directory rather than the logs, and the counts look
plausible. These tests pin the refusals, not the copying.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "merge_sweep.py"

SEEDS = [0, 1]


def _config(tmp_path: Path, cells: list[tuple[str, str, str]]) -> Path:
    """A config planning ``cells`` as (dataset, backbone, attributor)."""
    cfg = {
        "seeds": SEEDS,
        "split": {"kind": "scaffold"},
        "extra_splits": ["random"],
        "cells": [{"dataset": d, "backbone": b, "attributor": a}
                  for d, b, a in cells],
    }
    p = tmp_path / "plan.yaml"
    p.write_text(yaml.safe_dump(cfg))
    return p


def _run_dir(tmp_path: Path, name: str, cells: list[str],
             seeds: list | None = None, ledger: list | None = None) -> Path:
    """A run directory holding ``cells`` (full directory names)."""
    run = tmp_path / name
    audit = run / "artifacts" / "audit"
    for cell in cells:
        for seed in (SEEDS if seeds is None else seeds):
            d = audit / cell / f"seed-{seed}"
            d.mkdir(parents=True, exist_ok=True)
            (d / "records.json").write_text(json.dumps(
                [{"smiles": "CCO", "cell": cell, "seed": seed}]))
    if ledger is not None:
        (run / "artifacts").mkdir(parents=True, exist_ok=True)
        (run / "artifacts" / "ledger.json").write_text(
            json.dumps({"cells": ledger}))
    return run


def _merge(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True, text=True, cwd=str(REPO))


def _both_splits(*names: str) -> list[str]:
    return [f"{n}__{s}" for n in names for s in ("scaffold", "random")]


def test_disjoint_partitions_merge_into_one_tree(tmp_path):
    cfg = _config(tmp_path, [("D1", "GCN", "IG"), ("D2", "GAT", "IG")])
    a = _run_dir(tmp_path, "run_a", _both_splits("D1__GCN__IG"))
    b = _run_dir(tmp_path, "run_b", _both_splits("D2__GAT__IG"))
    out = tmp_path / "merged"

    r = _merge("--out", str(out), "--config", str(cfg), str(a), str(b))
    assert r.returncode == 0, r.stderr

    audit = out / "artifacts" / "audit"
    assert sorted(p.name for p in audit.iterdir()) == sorted(
        _both_splits("D1__GCN__IG", "D2__GAT__IG"))
    # Every planned (cell, seed) is present and non-empty.
    found = list(audit.glob("*/seed-*/records.json"))
    assert len(found) == 4 * len(SEEDS)
    assert all(json.loads(p.read_text()) for p in found)
    # The config travels with the run, so landing checks the same plan.
    assert (out / cfg.name).exists()


def test_a_cell_computed_by_two_runs_is_refused(tmp_path):
    """The failure that would otherwise be invisible: one arm overwritten."""
    cfg = _config(tmp_path, [("D1", "GCN", "IG")])
    cells = _both_splits("D1__GCN__IG")
    a = _run_dir(tmp_path, "run_a", cells)
    b = _run_dir(tmp_path, "run_b", cells)
    out = tmp_path / "merged"

    r = _merge("--out", str(out), "--config", str(cfg), str(a), str(b))
    assert r.returncode == 1
    assert "more than one run" in r.stdout + r.stderr
    assert not out.exists(), "refused merges must copy nothing"


def test_an_overlap_is_refused_even_with_allow_partial(tmp_path):
    """--allow-partial forgives an unfinished sweep, never a double-computed cell.

    The two defects are different: one is work not done yet, the other is a
    wrong partitioning. One flag must not wave through both.
    """
    cfg = _config(tmp_path, [("D1", "GCN", "IG"), ("D2", "GAT", "IG")])
    cells = _both_splits("D1__GCN__IG")
    a = _run_dir(tmp_path, "run_a", cells)
    b = _run_dir(tmp_path, "run_b", cells)
    out = tmp_path / "merged"

    r = _merge("--out", str(out), "--config", str(cfg), "--allow-partial",
               str(a), str(b))
    assert r.returncode == 1
    assert "more than one run" in r.stdout + r.stderr
    assert not out.exists()


def test_an_incomplete_sweep_is_refused_by_default(tmp_path):
    cfg = _config(tmp_path, [("D1", "GCN", "IG"), ("D2", "GAT", "IG")])
    a = _run_dir(tmp_path, "run_a", _both_splits("D1__GCN__IG"))
    out = tmp_path / "merged"

    r = _merge("--out", str(out), "--config", str(cfg), str(a))
    assert r.returncode == 1
    assert "in no run" in r.stdout
    assert not out.exists()

    r = _merge("--out", str(out), "--config", str(cfg), "--allow-partial",
               str(a))
    assert r.returncode == 0, r.stderr
    assert (out / "artifacts" / "audit" / "D1__GCN__IG__scaffold").is_dir()


def test_a_missing_seed_is_a_problem_not_a_pass(tmp_path):
    """A cell present but short of seeds is incomplete, not complete."""
    cfg = _config(tmp_path, [("D1", "GCN", "IG")])
    a = _run_dir(tmp_path, "run_a", _both_splits("D1__GCN__IG"), seeds=[0])
    out = tmp_path / "merged"

    r = _merge("--out", str(out), "--config", str(cfg), str(a))
    assert r.returncode == 1
    assert "missing seed-1 records" in r.stdout


def test_an_empty_records_file_is_a_problem(tmp_path):
    cfg = _config(tmp_path, [("D1", "GCN", "IG")])
    a = _run_dir(tmp_path, "run_a", _both_splits("D1__GCN__IG"))
    (a / "artifacts" / "audit" / "D1__GCN__IG__scaffold" / "seed-0"
     / "records.json").write_text("[]")
    out = tmp_path / "merged"

    r = _merge("--out", str(out), "--config", str(cfg), str(a))
    assert r.returncode == 1
    assert "empty records" in r.stdout


def test_a_cell_not_in_the_plan_is_reported(tmp_path):
    """An extra directory is as much a defect as a missing one.

    It means the run computed something the config does not describe, so the
    landed arm would carry a cell no plan accounts for.
    """
    cfg = _config(tmp_path, [("D1", "GCN", "IG")])
    a = _run_dir(tmp_path, "run_a",
                 _both_splits("D1__GCN__IG", "D9__GCN__IG"))
    out = tmp_path / "merged"

    r = _merge("--out", str(out), "--config", str(cfg), str(a))
    assert r.returncode == 1
    assert "not planned by" in r.stdout


def test_the_merged_ledger_tags_each_row_with_its_source(tmp_path):
    cfg = _config(tmp_path, [("D1", "GCN", "IG"), ("D2", "GAT", "IG")])
    a = _run_dir(tmp_path, "run_a", _both_splits("D1__GCN__IG"),
                 ledger=[{"cell": "D1__GCN__IG", "status": "done"}])
    b = _run_dir(tmp_path, "run_b", _both_splits("D2__GAT__IG"),
                 ledger=[{"cell": "D2__GAT__IG", "status": "done"}])
    out = tmp_path / "merged"

    assert _merge("--out", str(out), "--config", str(cfg),
                  str(a), str(b)).returncode == 0
    rows = json.loads((out / "artifacts" / "ledger.json").read_text())["cells"]
    assert {r["source_run"] for r in rows} == {"run_a", "run_b"}


def test_a_failed_cell_in_a_source_ledger_survives_the_merge(tmp_path):
    """land_arm.py reads the merged ledger, so a failure must not be dropped."""
    cfg = _config(tmp_path, [("D1", "GCN", "IG")])
    a = _run_dir(tmp_path, "run_a", _both_splits("D1__GCN__IG"),
                 ledger=[{"cell": "D1__GCN__IG", "status": "failed"}])
    out = tmp_path / "merged"

    r = _merge("--out", str(out), "--config", str(cfg), str(a))
    assert r.returncode == 0, r.stderr
    rows = json.loads((out / "artifacts" / "ledger.json").read_text())["cells"]
    assert any(str(row.get("status")).lower() == "failed" for row in rows)
    assert "**1**" in (out / "RESULTS.md").read_text()


def test_the_provenance_file_says_it_is_not_results(tmp_path):
    """RESULTS.md exists because landing requires it; it must not read as a claim."""
    cfg = _config(tmp_path, [("D1", "GCN", "IG"), ("D2", "GAT", "IG")])
    a = _run_dir(tmp_path, "run_a", _both_splits("D1__GCN__IG"))
    b = _run_dir(tmp_path, "run_b", _both_splits("D2__GAT__IG"))
    out = tmp_path / "merged"

    assert _merge("--out", str(out), "--config", str(cfg),
                  str(a), str(b)).returncode == 0
    text = (out / "RESULTS.md").read_text()
    assert "provenance, not results" in text
    assert "run_a" in text and "run_b" in text


def test_the_dry_run_copies_nothing(tmp_path):
    cfg = _config(tmp_path, [("D1", "GCN", "IG")])
    a = _run_dir(tmp_path, "run_a", _both_splits("D1__GCN__IG"))
    out = tmp_path / "merged"

    r = _merge("--out", str(out), "--config", str(cfg), "--dry-run", str(a))
    assert r.returncode == 0, r.stderr
    assert not out.exists()


def test_the_plan_matches_land_arms_own_derivation(tmp_path):
    """The two must agree, or a merge could pass here and be refused there.

    Both derive cell directory names from the same config fields. If one ever
    gained a split source the other lacked, a sweep could satisfy this script
    and then fail at landing -- or, worse, satisfy both while meaning
    different things.
    """
    sys.path.insert(0, str(REPO / "scripts"))
    import land_arm  # noqa: PLC0415
    import merge_sweep  # noqa: PLC0415

    cfg = _config(tmp_path, [("D1", "GCN", "IG"), ("D2", "GAT", "Saliency")])
    assert merge_sweep.planned_cells(cfg) == land_arm._planned_cells(cfg)


def test_the_real_sweep_config_plans_what_the_partitions_cover():
    """The live case: the seven partition configs must tile the parent exactly.

    This is the assumption the whole split rests on -- that partitioning by
    backbone, and MPNN again by dataset, neither drops a cell nor computes one
    twice.
    """
    sys.path.insert(0, str(REPO / "scripts"))
    import merge_sweep  # noqa: PLC0415

    parent = REPO / "configs" / "selection_backbones.yaml"
    parts = ["selection_bb_gcn", "selection_bb_gat", "selection_bb_attentivefp",
             "selection_bb_mpnn", "selection_bb_mpnn_molmotif",
             "selection_bb_mpnn_benzene", "selection_bb_mpnn_fluoride",
             "selection_bb_mpnn_mmhard"]
    missing = [p for p in parts if not (REPO / "configs" / f"{p}.yaml").exists()]
    if missing or not parent.exists():
        pytest.skip(f"sweep configs absent: {missing or parent.name}")

    want = set(merge_sweep.planned_cells(parent))
    union: set[str] = set()
    for p in parts:
        union |= set(merge_sweep.planned_cells(REPO / "configs" / f"{p}.yaml"))
    assert union == want, (
        f"{len(want - union)} planned cells covered by no partition, "
        f"{len(union - want)} covered that the parent does not plan")
