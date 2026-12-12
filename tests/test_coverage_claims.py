"""The manuscript may not claim coverage the sweep does not have.

Section 4 said the sweep "audits every (dataset, backbone, attributor, split)
combination". It audits 174 of 1050. One backbone carries all seven
attributors; the rest carry one each.

The shape matters more than the ratio: because attributor and backbone are
never varied together, no analysis can separate an attributor effect from a
backbone effect, which is exactly what the paper's thesis would require.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "paper" / "figs"))

from molsanity.benchmark.coverage import coverage  # noqa: E402


def _rows():
    try:
        import msdata as D
    except Exception:  # noqa: BLE001
        pytest.skip("paper results not available")
    CLS, _ = D.load_results()
    if not CLS:
        pytest.skip("no committed results")
    return CLS, D


def test_the_sweep_is_not_a_full_factorial():
    """Pins the fact the prose got wrong, so the sentence cannot come back."""
    CLS, _ = _rows()
    c = coverage(CLS)
    assert not c.is_full_factorial, (
        "the sweep is now a full factorial; the 'every combination' phrasing "
        "would finally be accurate and this test should be updated")
    assert c.fraction < 0.5, (
        f"coverage is {100 * c.fraction:.0f}% of the product; any claim of "
        "completeness must name the cells it holds for")


def test_attributor_and_backbone_are_confounded():
    """The design cannot support a claim about both factors at once."""
    CLS, _ = _rows()
    c = coverage(CLS)
    assert c.confounded(), (
        "more than one backbone now varies the attributor, so a variance "
        "decomposition over the two factors may be identifiable -- the "
        "manuscript's scope can widen, deliberately")
    assert c.backbones_with_all_attributors == ["GINE"], (
        f"attributor comparisons are made at {c.backbones_with_all_attributors}; "
        "every such claim must name that backbone")


def test_the_externally_labelled_arms_carry_only_one_backbone():
    """The arms the paper weights most heavily are the least covered.

    Benzene and FluorideCarbonyl are the only arms whose per-atom rationales
    were authored elsewhere. The manuscript leans on them for exactly that
    reason, and they have no backbone variation at all, so every backbone
    statement rests on a SMARTS proxy and two arms constructed here.
    """
    CLS, D = _rows()
    c = coverage(CLS, D.MOLECULAR_GT)
    external = [a for a in ("Benzene", "FluorideCarbonyl") if a in c.datasets]
    if not external:
        pytest.skip("external arms not in this run")
    for arm in external:
        bbs = c.backbones_by_dataset.get(arm, [])
        assert len(bbs) == 1, (
            f"{arm} now carries {len(bbs)} backbones; backbone claims may "
            "cite it, which they previously could not")
