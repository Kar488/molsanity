"""An unfinished run must not be landed as though it were complete.

Every table downstream reads ``results/artifacts/<arm>/`` and not the run log,
so a run that stopped halfway lands silently: each finished cell is intact and
the rest simply have no directory. The check therefore has to compare against
the cells the *config* planned, not against what is on disk.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from land_arm import check, ledger_failures  # noqa: E402


CFG = {
    "seeds": [0, 1],
    "split": {"kind": "scaffold", "frac_train": 0.6, "frac_val": 0.1},
    "cells": [
        {"dataset": "D", "backbone": "GINE", "attributor": "IG"},
        {"dataset": "D", "backbone": "GPS", "attributor": "IG"},
    ],
}


def _run(tmp_path, cells, seeds=(0, 1), cfg=None, results=True):
    run = tmp_path / "run"
    audit = run / "artifacts" / "audit"
    for name in cells:
        for seed in seeds:
            d = audit / name / f"seed-{seed}"
            d.mkdir(parents=True, exist_ok=True)
            (d / "records.json").write_text(json.dumps([{"graph_id": 0}]))
    audit.mkdir(parents=True, exist_ok=True)
    (run / "run.yaml").write_text(yaml.safe_dump(cfg or CFG))
    if results:
        (run / "RESULTS.md").write_text("# results\n")
    return run


def test_a_complete_run_passes(tmp_path):
    run = _run(tmp_path, ["D__GINE__IG__scaffold", "D__GPS__IG__scaffold"])
    ok, problems = check(run, "run.yaml")
    assert ok, problems


def test_a_cell_the_config_planned_but_the_run_never_reached_is_caught(
        tmp_path):
    # The failure that motivated this: the finished half looks perfect.
    run = _run(tmp_path, ["D__GINE__IG__scaffold"])
    ok, problems = check(run, "run.yaml")
    assert not ok
    assert any("D__GPS__IG__scaffold" in p and "planned" in p
               for p in problems)


def test_a_missing_seed_is_caught(tmp_path):
    run = _run(tmp_path, ["D__GINE__IG__scaffold", "D__GPS__IG__scaffold"],
               seeds=(0,))
    ok, problems = check(run, "run.yaml")
    assert not ok
    assert sum("missing seed-1" in p for p in problems) == 2


def test_empty_records_are_not_a_finished_cell(tmp_path):
    run = _run(tmp_path, ["D__GINE__IG__scaffold", "D__GPS__IG__scaffold"])
    (run / "artifacts" / "audit" / "D__GINE__IG__scaffold" / "seed-0"
     / "records.json").write_text("[]")
    ok, problems = check(run, "run.yaml")
    assert not ok
    assert any("empty records" in p for p in problems)


def test_extra_splits_are_part_of_the_planned_set(tmp_path):
    cfg = {**CFG, "extra_splits": ["random"]}
    run = _run(tmp_path, ["D__GINE__IG__scaffold", "D__GPS__IG__scaffold"],
               cfg=cfg)
    ok, problems = check(run, "run.yaml")
    assert not ok
    assert any("D__GINE__IG__random" in p for p in problems)


def test_a_missing_results_file_is_reported(tmp_path):
    run = _run(tmp_path, ["D__GINE__IG__scaffold", "D__GPS__IG__scaffold"],
               results=False)
    ok, problems = check(run, "run.yaml")
    assert not ok
    assert any("RESULTS.md" in p for p in problems)


def test_a_failed_cell_in_the_ledger_is_found(tmp_path):
    run = _run(tmp_path, ["D__GINE__IG__scaffold", "D__GPS__IG__scaffold"])
    (run / "artifacts" / "ledger.json").write_text(json.dumps(
        [{"cell": "D__GPS__IG__scaffold", "status": "failed"},
         {"cell": "D__GINE__IG__scaffold", "status": "ok"}]))
    assert ledger_failures(run) == ["D__GPS__IG__scaffold"]


def test_no_ledger_is_not_a_failure(tmp_path):
    run = _run(tmp_path, ["D__GINE__IG__scaffold", "D__GPS__IG__scaffold"])
    assert ledger_failures(run) == []


# --- Landing a run that covers only some of the arm's seeds -----------------
#
# ``land`` replaced each cell directory wholesale, so landing a seed-2-only run
# onto a two-seed arm deleted seeds 0 and 1 and left a one-seed arm that every
# downstream table read as complete. These pin the per-seed replacement.

def _landed_arm(tmp_path, monkeypatch, name, cells, seeds):
    """Build results/artifacts/<name> under a fake repo root and return it."""
    import land_arm
    repo = tmp_path / "repo"
    monkeypatch.setattr(land_arm, "REPO", repo)
    dest = repo / "results" / "artifacts" / name
    for cell in cells:
        for seed in seeds:
            d = dest / cell / f"seed-{seed}"
            d.mkdir(parents=True, exist_ok=True)
            (d / "records.json").write_text(json.dumps([{"seed": seed}]))
    return dest


def test_landing_one_seed_keeps_the_arms_other_seeds(tmp_path, monkeypatch):
    from land_arm import land
    cells = ["D__GINE__IG__scaffold", "D__GPS__IG__scaffold"]
    dest = _landed_arm(tmp_path, monkeypatch, "arm", cells, (0, 1))
    run = _run(tmp_path, cells, seeds=(2,),
               cfg={**CFG, "seeds": [2]})

    land(run, "arm", "run.yaml", dry=False)

    for cell in cells:
        have = sorted(p.name for p in (dest / cell).iterdir() if p.is_dir())
        assert have == ["seed-0", "seed-1", "seed-2"], (cell, have)
        # The pre-existing seeds keep their own records, not the new run's.
        kept = json.loads((dest / cell / "seed-0" / "records.json").read_text())
        assert kept == [{"seed": 0}]


def test_a_covering_run_still_replaces_the_seeds_it_covers(tmp_path,
                                                           monkeypatch):
    from land_arm import land
    cells = ["D__GINE__IG__scaffold"]
    dest = _landed_arm(tmp_path, monkeypatch, "arm", cells, (0, 1))
    run = _run(tmp_path, cells, seeds=(0, 1, 2),
               cfg={**CFG, "seeds": [0, 1, 2]})

    land(run, "arm", "run.yaml", dry=False)

    recs = json.loads((dest / cells[0] / "seed-0" / "records.json").read_text())
    assert recs == [{"graph_id": 0}], "the run's own seed-0 must win"


def test_orphaned_seeds_are_reported(tmp_path, monkeypatch):
    from land_arm import orphaned_seeds
    cells = ["D__GINE__IG__scaffold", "D__GPS__IG__scaffold"]
    _landed_arm(tmp_path, monkeypatch, "arm", cells, (0, 1))
    run = _run(tmp_path, cells, seeds=(2,), cfg={**CFG, "seeds": [2]})

    assert orphaned_seeds(run, "arm") == {
        "D__GINE__IG__scaffold": ["seed-0", "seed-1"],
        "D__GPS__IG__scaffold": ["seed-0", "seed-1"],
    }


def test_a_covering_run_orphans_nothing(tmp_path, monkeypatch):
    from land_arm import orphaned_seeds
    cells = ["D__GINE__IG__scaffold"]
    _landed_arm(tmp_path, monkeypatch, "arm", cells, (0, 1))
    run = _run(tmp_path, cells, seeds=(0, 1, 2), cfg={**CFG, "seeds": [0, 1, 2]})
    assert orphaned_seeds(run, "arm") == {}
