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


# A new seed landed beside older ones is comparable with them only if the code
# has not moved the numbers in between. The procedure for measuring that
# existed and was followed by hand for the 2026-12-17 third seeds; nothing
# refused a landing that skipped it. These pin the refusal.

def _control(where: Path, diff: dict, name: str = "reproduction_control.json"):
    where.mkdir(parents=True, exist_ok=True)
    (where / name).write_text(json.dumps(
        {"what": "control", "git_head": "deadbeef", "vs_committed": diff}))


def test_landing_onto_an_arm_with_seeds_refuses_without_a_control(
        tmp_path, monkeypatch, capsys):
    from land_arm import main
    cells = ["D__GINE__IG__scaffold", "D__GPS__IG__scaffold"]
    _landed_arm(tmp_path, monkeypatch, "arm", cells, (0, 1))
    run = _run(tmp_path, cells, seeds=(2,), cfg={**CFG, "seeds": [2]})

    code = main(["--from", str(run), "--name", "arm", "--config", "run.yaml"])

    assert code == 3
    out = capsys.readouterr().out
    assert "REFUSING" in out and "reproduction control" in out
    # and nothing was written
    assert not (tmp_path / "repo" / "results" / "artifacts" / "arm"
                / cells[0] / "seed-2").exists()


def test_a_control_in_the_run_lets_the_landing_through(tmp_path, monkeypatch,
                                                       capsys):
    from land_arm import main
    cells = ["D__GINE__IG__scaffold", "D__GPS__IG__scaffold"]
    dest = _landed_arm(tmp_path, monkeypatch, "arm", cells, (0, 1))
    run = _run(tmp_path, cells, seeds=(2,), cfg={**CFG, "seeds": [2]})
    _control(run, {"n_cells": 2, "n_records": 40, "n_differing": 0})

    code = main(["--from", str(run), "--name", "arm", "--config", "run.yaml"])

    out = capsys.readouterr().out
    assert code == 0, out
    assert "Reproduction control" in out
    assert (dest / cells[0] / "seed-2" / "records.json").exists()


def test_a_control_that_reports_differences_is_still_a_control(
        tmp_path, monkeypatch, capsys):
    """crossed_hard landed with 1,611 differing field-molecules, deliberately.

    The check is that a measurement was made, not that it came out clean; a
    refusal on nonzero would have blocked the GraphMask revalidation landing
    that the measurement existed to describe.
    """
    from land_arm import main
    cells = ["D__GINE__IG__scaffold", "D__GPS__IG__scaffold"]
    _landed_arm(tmp_path, monkeypatch, "arm", cells, (0, 1))
    run = _run(tmp_path, cells, seeds=(2,), cfg={**CFG, "seeds": [2]})
    _control(run, {"n_cells": 24, "n_records": 960, "n_differing": 1611})

    code = main(["--from", str(run), "--name", "arm", "--config", "run.yaml"])

    assert code == 0
    assert "1611 differing" in capsys.readouterr().out


def test_a_control_landed_in_the_arm_also_counts(tmp_path, monkeypatch):
    """Where the 2026-12-17 third seeds put theirs."""
    from land_arm import main
    cells = ["D__GINE__IG__scaffold", "D__GPS__IG__scaffold"]
    dest = _landed_arm(tmp_path, monkeypatch, "arm", cells, (0, 1))
    run = _run(tmp_path, cells, seeds=(2,), cfg={**CFG, "seeds": [2]})
    _control(dest, {"n_cells": 2, "n_records": 40, "n_differing": 0},
             name="reproduction_control_seed2.json")

    assert main(["--from", str(run), "--name", "arm",
                 "--config", "run.yaml"]) == 0


def test_uncontrolled_overrides_it_and_says_so(tmp_path, monkeypatch, capsys):
    from land_arm import main
    cells = ["D__GINE__IG__scaffold", "D__GPS__IG__scaffold"]
    _landed_arm(tmp_path, monkeypatch, "arm", cells, (0, 1))
    run = _run(tmp_path, cells, seeds=(2,), cfg={**CFG, "seeds": [2]})

    code = main(["--from", str(run), "--name", "arm", "--config", "run.yaml",
                 "--uncontrolled"])

    out = capsys.readouterr().out
    assert code == 0
    assert "--uncontrolled given" in out and "LIMITATIONS.md" in out


def test_a_first_landing_needs_no_control(tmp_path, monkeypatch):
    """There is nothing for the new seeds to be comparable with yet."""
    import land_arm
    from land_arm import main
    monkeypatch.setattr(land_arm, "REPO", tmp_path / "repo")
    cells = ["D__GINE__IG__scaffold", "D__GPS__IG__scaffold"]
    run = _run(tmp_path, cells)

    assert main(["--from", str(run), "--name", "arm",
                 "--config", "run.yaml"]) == 0


def test_an_empty_control_does_not_count(tmp_path, monkeypatch):
    """A diff over no cells reads as a perfect reproduction and is not one."""
    from land_arm import main
    cells = ["D__GINE__IG__scaffold", "D__GPS__IG__scaffold"]
    _landed_arm(tmp_path, monkeypatch, "arm", cells, (0, 1))
    run = _run(tmp_path, cells, seeds=(2,), cfg={**CFG, "seeds": [2]})
    _control(run, {"n_cells": 0, "n_records": 0, "n_differing": 0})

    assert main(["--from", str(run), "--name", "arm",
                 "--config", "run.yaml"]) == 3


def test_the_committed_third_seed_controls_are_recognised():
    """The real artifacts, not a fixture, satisfy the check they describe."""
    from land_arm import _diff_block
    repo = Path(__file__).resolve().parents[1]
    found = sorted((repo / "results" / "artifacts").glob(
        "*/reproduction_control*.json"))
    if not found:
        pytest.skip("no committed reproduction controls in this tree")
    for p in found:
        block = _diff_block(json.loads(p.read_text()))
        assert block is not None, f"{p} carries no diff block"
        assert block.get("n_cells"), f"{p} reports no cells"


def test_seeds_lands_only_the_named_seed(tmp_path, monkeypatch, capsys):
    """A controlled landing re-runs every seed but usually lands only the new.

    The control is only a control because the run recomputed the seeds that
    already exist. Copying those recomputed cells in as well would replace
    numbers the manuscript already reports, which is a separate decision from
    adding a replicate.
    """
    from land_arm import main
    cells = ["D__GINE__IG__scaffold", "D__GPS__IG__scaffold"]
    dest = _landed_arm(tmp_path, monkeypatch, "arm", cells, (0, 1))
    before = (dest / cells[0] / "seed-0" / "records.json").read_text()
    run = _run(tmp_path, cells, seeds=(0, 1, 2),
               cfg={**CFG, "seeds": [0, 1, 2]})
    for cell in cells:
        for seed in (0, 1, 2):
            (run / "artifacts" / "audit" / cell / f"seed-{seed}"
             / "records.json").write_text(json.dumps([{"graph_id": 99}]))
    _control(run, {"n_cells": 4, "n_records": 80, "n_differing": 0})

    code = main(["--from", str(run), "--name", "arm", "--config", "run.yaml",
                 "--seeds", "2"])

    out = capsys.readouterr().out
    assert code == 0, out
    assert (dest / cells[0] / "seed-2" / "records.json").exists(), out
    assert (dest / cells[0] / "seed-0" / "records.json").read_text() == before, (
        "the recomputed seed-0 overwrote the committed one")


def test_seeds_refuses_a_seed_the_run_does_not_hold(tmp_path, monkeypatch,
                                                    capsys):
    from land_arm import main
    cells = ["D__GINE__IG__scaffold", "D__GPS__IG__scaffold"]
    dest = _landed_arm(tmp_path, monkeypatch, "arm", cells, (0, 1))
    run = _run(tmp_path, cells, seeds=(0, 1), cfg={**CFG, "seeds": [0, 1]})
    _control(run, {"n_cells": 4, "n_records": 80, "n_differing": 0})

    code = main(["--from", str(run), "--name", "arm", "--config", "run.yaml",
                 "--seeds", "7"])

    out = capsys.readouterr().out
    assert code == 4, out
    assert "REFUSING" in out and "[7]" in out
    assert not (dest / cells[0] / "seed-7").exists()


def test_a_per_seed_landing_does_not_restate_the_arms_results(
        tmp_path, monkeypatch, capsys):
    """RESULTS.md describes the run's own cells, not the cells being landed."""
    from land_arm import main
    cells = ["D__GINE__IG__scaffold", "D__GPS__IG__scaffold"]
    dest = _landed_arm(tmp_path, monkeypatch, "arm", cells, (0, 1))
    (dest / "RESULTS.md").write_text("# the committed arm\n")
    run = _run(tmp_path, cells, seeds=(0, 1, 2),
               cfg={**CFG, "seeds": [0, 1, 2]})
    (run / "RESULTS.md").write_text("# the run\n")
    _control(run, {"n_cells": 4, "n_records": 80, "n_differing": 0})

    code = main(["--from", str(run), "--name", "arm", "--config", "run.yaml",
                 "--seeds", "2"])

    assert code == 0, capsys.readouterr().out
    assert (dest / "RESULTS.md").read_text() == "# the committed arm\n"


def test_config_as_lands_the_config_beside_the_existing_one(
        tmp_path, monkeypatch, capsys):
    from land_arm import main
    cells = ["D__GINE__IG__scaffold", "D__GPS__IG__scaffold"]
    dest = _landed_arm(tmp_path, monkeypatch, "arm", cells, (0, 1))
    (dest / "run.yaml").write_text(yaml.safe_dump(CFG))
    run = _run(tmp_path, cells, seeds=(0, 1, 2),
               cfg={**CFG, "seeds": [0, 1, 2]})
    _control(run, {"n_cells": 4, "n_records": 80, "n_differing": 0})

    code = main(["--from", str(run), "--name", "arm", "--config", "run.yaml",
                 "--seeds", "2", "--config-as", "config_seed2.yaml"])

    assert code == 0, capsys.readouterr().out
    assert (dest / "config_seed2.yaml").exists()
    assert yaml.safe_load((dest / "run.yaml").read_text())["seeds"] == [0, 1], (
        "the landing overwrote the config that describes the seeds already "
        "there")


# --- comparability, checked on the way in --------------------------------

def _family_run(tmp_path, odd_records=None):
    """A run whose one family has four attributor arms on the same molecules."""
    run = tmp_path / "run"
    audit = run / "artifacts" / "audit"
    arms = ["IG", "Saliency", "GuidedBackprop", "GNNExplainer"]
    cfg = {"seeds": [0],
           "split": {"kind": "scaffold"},
           "cells": [{"dataset": "D", "backbone": "GINE", "attributor": a}
                     for a in arms]}
    clean = [{"graph_id": i, "pred": i % 2, "confidence": 0.8} for i in range(6)]
    for a in arms:
        d = audit / f"D__GINE__{a}__scaffold" / "seed-0"
        d.mkdir(parents=True, exist_ok=True)
        recs = (odd_records if (odd_records is not None and a == "GNNExplainer")
                else clean)
        (d / "records.json").write_text(json.dumps(recs))
    (run / "run.yaml").write_text(yaml.safe_dump(cfg))
    (run / "RESULTS.md").write_text("# results\n")
    return run


def test_a_comparable_run_is_not_flagged(tmp_path):
    from land_arm import uncomparable_arms

    assert uncomparable_arms(_family_run(tmp_path)) == []


def test_an_arm_scored_against_a_different_predictor_blocks_the_landing(
        tmp_path):
    # The defect that reached committed tables twice: every metric still
    # computes, so nothing but this check stands between it and every
    # downstream table.
    from land_arm import main, uncomparable_arms

    run = _family_run(tmp_path, odd_records=[
        {"graph_id": i, "pred": (i + 1) % 2, "confidence": 0.2}
        for i in range(6)])
    (found,) = uncomparable_arms(run)
    assert "GNNExplainer" in found and "predicted classes differ" in found
    assert main(["--from", str(run), "--name", "x", "--config", "run.yaml",
                 "--dry-run"]) == 3


def test_an_arm_on_a_different_molecule_sample_blocks_the_landing(tmp_path):
    from land_arm import uncomparable_arms

    run = _family_run(tmp_path, odd_records=[
        {"graph_id": i, "pred": i % 2, "confidence": 0.8} for i in range(4, 10)])
    (found,) = uncomparable_arms(run)
    assert "molecules shared with its block" in found


def test_the_override_is_separate_from_force(tmp_path, capsys):
    # --force is for an unfinished run and --uncomparable for an incomparable
    # one. One must not carry the other, or an override given for a known
    # partial landing would silently admit a defect nobody looked at.
    from land_arm import main

    run = _family_run(tmp_path, odd_records=[
        {"graph_id": i, "pred": (i + 1) % 2, "confidence": 0.2}
        for i in range(6)])
    assert main(["--from", str(run), "--name", "x", "--config", "run.yaml",
                 "--force", "--dry-run"]) == 3
    capsys.readouterr()
    main(["--from", str(run), "--name", "x", "--config", "run.yaml",
          "--uncomparable", "--dry-run"])
    assert "--uncomparable given" in capsys.readouterr().out


# --- the arm's matrix must survive a partial landing -------------------------
#
# This section exists because of a real loss, not a hypothetical one. Landing a
# 28-cell MUTAG/MolMotif reproduction onto the 70-cell `selection` arm copied
# the run's RESULTS.md over the arm's own and cut its matrix from 212 rows to
# 74, removing every Benzene, FluorideCarbonyl and MolMotifHard row from the
# one file that several downstream tables parse for per-checkpoint test AUC.
# The records on disk were untouched, so nothing else in the repository
# noticed. These tests pin the merge that replaced the copy.

from land_arm import _merge_matrix, _row_cells, _MATRIX_KEY  # noqa: E402

_HEAD = ("| dataset | backbone | attributor | split | seed | auc | gt_auroc |\n"
         "| --- | --- | --- | --- | --- | --- | --- |")


def _matrix(rows, note="## Classification audit matrix"):
    body = "\n".join(
        f"| {d} | {b} | {a} | {s} | {seed} | {auc} | {gt} |"
        for d, b, a, s, seed, auc, gt in rows)
    return f"# RESULTS.md\n\n{note}\n\n{_HEAD}\n{body}\n\n### Metric legend\n"


def _keys(text):
    out, hdr = [], None
    for ln in text.splitlines():
        if not ln.startswith("|"):
            hdr = None
            continue
        c = _row_cells(ln)
        low = [x.lower() for x in c]
        if set(_MATRIX_KEY) <= set(low):
            hdr = low
            continue
        if hdr is None or all(set(x) <= set("-: ") for x in c):
            continue
        out.append(tuple(c[hdr.index(k)] for k in _MATRIX_KEY))
    return out


ARM = [("MUTAG", "GINE", "IG", "scaffold", "0", "0.90", "0.70"),
       ("Benzene", "GINE", "IG", "scaffold", "0", "0.95", "0.60"),
       ("MolMotifHard", "GINE", "IG", "scaffold", "0", "0.80", "0.55")]
RUN = [("MUTAG", "GINE", "IG", "scaffold", "0", "0.91", "0.71")]


def test_a_partial_landing_keeps_the_arms_other_rows():
    merged = _merge_matrix(_matrix(ARM), _matrix(RUN))
    keys = _keys(merged)
    assert len(keys) == 3
    assert ("Benzene", "GINE", "IG", "scaffold", "0") in keys
    assert ("MolMotifHard", "GINE", "IG", "scaffold", "0") in keys


def test_the_landed_cells_take_the_runs_values():
    merged = _merge_matrix(_matrix(ARM), _matrix(RUN))
    row = [ln for ln in merged.splitlines()
           if ln.startswith("| MUTAG ")]
    assert len(row) == 1, row
    assert "0.91" in row[0] and "0.90" not in row[0]


def test_an_untouched_row_is_byte_identical():
    merged = _merge_matrix(_matrix(ARM), _matrix(RUN))
    kept = [ln for ln in merged.splitlines() if ln.startswith("| Benzene ")]
    orig = [ln for ln in _matrix(ARM).splitlines()
            if ln.startswith("| Benzene ")]
    assert kept == orig


def test_a_full_landing_is_left_alone():
    """When the run covers every cell the arm holds there is nothing to keep,
    and the run's report must land verbatim rather than through the merge."""
    full = _matrix(ARM)
    assert _merge_matrix(_matrix(ARM), full) == full


def test_a_first_landing_has_no_arm_to_merge_with():
    assert _merge_matrix(None, _matrix(RUN)) == _matrix(RUN)


def test_the_legend_stays_below_the_table():
    merged = _merge_matrix(_matrix(ARM), _matrix(RUN))
    last_row = max(i for i, ln in enumerate(merged.splitlines())
                   if ln.startswith("| ") and "---" not in ln
                   and "dataset" not in ln)
    legend = next(i for i, ln in enumerate(merged.splitlines())
                  if ln.startswith("### Metric legend"))
    assert last_row < legend


def test_a_seed_is_part_of_the_key():
    """Two seeds of one cell are different rows; landing one must not drop
    the other."""
    arm = _matrix(ARM + [("MUTAG", "GINE", "IG", "scaffold", "1",
                          "0.88", "0.68")])
    merged = _merge_matrix(arm, _matrix(RUN))
    keys = _keys(merged)
    assert ("MUTAG", "GINE", "IG", "scaffold", "1") in keys
    assert len(keys) == 4


def test_a_report_with_no_matrix_is_passed_through():
    """A report whose tables carry no cell key has nothing to merge on, and
    guessing would be worse than copying."""
    plain = "# RESULTS.md\n\n| a | b |\n| --- | --- |\n| 1 | 2 |\n"
    assert _merge_matrix(_matrix(ARM), plain) == plain
