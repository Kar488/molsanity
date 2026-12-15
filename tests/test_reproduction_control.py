"""The reproduction control must stay a control, and must stay measured.

``results/artifacts/crossed_repro/`` re-runs the primary crossed arm's seeds 0
and 1 under later code from a byte-identical configuration. Three ways that can
go wrong, and one test each:

1. **It gets counted as data.** Its cells duplicate cells the published arm
   already holds, on the same dataset. ``crossed_arms_by_dataset()`` groups by
   dataset, so the moment the directory landed, discovery put every one of
   those cells in the MUTAG group twice -- and ``schema_provenance()`` counted
   it as a fourth arm, turning "2 of the 3 arms were written entirely under one
   schema" into "3 of the 3" in a sentence that goes on to say this one was
   not. The marker file is what prevents both.

2. **The diff silently compares nothing.** ``reproduction_diff()`` returned
   every count at zero, with an empty ``missing``, when handed a root whose
   layout did not line up -- indistinguishable from a perfect reproduction, and
   the first real call hit exactly that. It now raises.

3. **The claim drifts from the artifacts.** The manuscript says the
   non-GraphMask cells come back identical. That is a measurement, so it is
   re-measured here rather than trusted.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from molsanity.benchmark.crossed import (CONTROL_MARKER, control_roots,
                                         crossed_arms_by_dataset,
                                         discover_crossed_roots,
                                         reproduction_diff, schema_provenance)

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "results" / "artifacts"
MACROS = ROOT / "paper" / "generated" / "macros.tex"


def _control() -> Path:
    roots = control_roots(ARTIFACTS)
    if not roots:
        pytest.skip("no reproduction control on disk")
    return roots[0]


def test_a_control_is_not_discovered_as_an_arm():
    control = _control()
    assert control not in discover_crossed_roots(ARTIFACTS), (
        f"{control.name} carries {CONTROL_MARKER} but is still discovered as a "
        "crossed arm; its cells would be counted twice on their dataset.")


def test_the_published_arm_holds_each_cell_once():
    """Guards the actual damage: duplicated cells inside a dataset group.

    Deliberately does **not** go through ``_control()``. This is the test that
    has to fire when the marker is missing, and a fixture that skips when no
    marker is found would skip in precisely that case -- which is how it
    behaved when first written: deleting the marker turned the whole file into
    skips instead of one red test.
    """
    if not ARTIFACTS.is_dir():
        pytest.skip("no artifacts on disk")
    groups = crossed_arms_by_dataset(ARTIFACTS)
    if not groups:
        pytest.skip("no crossed arms on disk")
    for dataset, arms in groups.items():
        keys = [(a.backbone, a.attributor, a.split, a.seed) for a in arms]
        dupes = sorted({k for k in keys if keys.count(k) > 1})
        assert not dupes, (
            f"{dataset} holds {len(dupes)} duplicated cell(s), e.g. {dupes[:3]}"
            f" -- most likely a reproduction control is being discovered as an "
            f"arm. Controls carry a {CONTROL_MARKER} file; check it is still "
            "there.")


def test_a_control_is_not_counted_among_the_arms_by_schema_provenance():
    control = _control()
    assert control.name not in schema_provenance(ARTIFACTS), (
        f"{control.name} appears in schema_provenance(), which the manuscript "
        "quotes as a count of the design's arms.")


def test_the_diff_refuses_a_root_that_lines_up_with_nothing(tmp_path):
    """The failure that reads like success."""
    empty = tmp_path / "nothing"
    empty.mkdir()
    with pytest.raises(FileNotFoundError):
        reproduction_diff(ARTIFACTS / "crossed", empty)


def test_the_diff_still_reports_zero_for_a_genuine_match():
    """And the refusal must not swallow the real zero it looks like."""
    control = _control()
    d = reproduction_diff(control, control)
    assert d["n_cells"] > 0 and d["n_differing"] == 0, d


def test_the_non_graphmask_cells_reproduce_exactly():
    control = _control()
    committed = ARTIFACTS / "crossed"
    if not committed.is_dir():
        pytest.skip("the primary crossed arm is not on disk")
    d = reproduction_diff(committed, control)
    clean = {k: v for k, v in d["cells"].items() if "GraphMask" not in k[0]}
    assert clean, "the control reproduced no non-GraphMask cell"
    differing = {k: v for k, v in clean.items() if v}
    assert not differing, (
        f"{len(differing)} non-GraphMask cell(s) do not reproduce: "
        f"{sorted(differing.items())[:3]}. The manuscript states that they do, "
        "so either the claim or the artifacts must change.")


def test_the_graphmask_cells_match_the_revalidation_overlay():
    control = _control()
    rev = ARTIFACTS / "gm_revalidation" / "crossed"
    if not rev.is_dir():
        pytest.skip("no revalidation overlay for this arm")
    d = reproduction_diff(rev, control)
    assert d["n_cells"] and d["n_differing"] == 0, (
        f"the control's GraphMask cells differ from the overlay in "
        f"{d['n_differing']} field-molecule(s) over {d['n_cells']} cells; the "
        "manuscript says the overlay is reproducible from its configuration.")


@pytest.mark.parametrize("name,getter", [
    ("reproNCellsClean",
     lambda d: len([1 for k in d["cells"] if "GraphMask" not in k[0]])),
    ("reproNDiffClean",
     lambda d: sum(v for k, v in d["cells"].items()
                   if "GraphMask" not in k[0])),
    ("reproNCellsGm",
     lambda d: len([1 for k in d["cells"] if "GraphMask" in k[0]])),
    ("reproNDiffGm",
     lambda d: sum(v for k, v in d["cells"].items() if "GraphMask" in k[0])),
    ("reproNCells", lambda d: d["n_cells"]),
    ("reproNRecords", lambda d: d["n_records"]),
    ("reproNFields", lambda d: d["n_fields"]),
])
def test_the_quoted_macro_equals_the_measurement(name, getter):
    if not MACROS.exists():
        pytest.skip("macros.tex has not been generated")
    macros = MACROS.read_text()
    if "\\HasReprotrue" not in macros:
        pytest.skip("the build found no reproduction control")
    control = _control()
    d = reproduction_diff(ARTIFACTS / "crossed", control)
    m = re.search(r"\\newcommand\{\\" + name + r"\}\{(\d+)\}", macros)
    assert m, f"\\{name} is not defined in macros.tex"
    assert int(m.group(1)) == getter(d), (
        f"\\{name} is {m.group(1)} but the artifacts give {getter(d)}. "
        "Re-run paper/figs/make_tables.py.")
