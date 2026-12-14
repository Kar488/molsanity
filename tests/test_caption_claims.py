"""A caption must assert only what the numbers under it support.

Table captions in this manuscript carry the verdict, and the verdict used to
be typed by hand: "the orderings are negatively correlated at both seeds and
the best attributor differs in every case" sat in the crossed table's caption
as literal text. It was true of the one arm that existed. Nothing about adding
a second arm, or re-running the first with a third seed, would have changed
the sentence.

These tests pin the derivation instead, including the cases that are awkward
for the paper -- a ranking that *does* transport, and a mixture.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import NamedTuple

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "paper" / "figs"))

pytest.importorskip("numpy")


class _T(NamedTuple):
    """Just enough of a Transport for the claim to be derived from.

    ``seed``, ``values_a`` and ``values_b`` are here because the claim grew a
    tie statement: it now reads the observed per-attributor scores to say
    whether the exact null it quotes was the tie-free one. The defaults keep
    the existing cases tie-free, which is what they were written to describe.
    """

    rho: float
    best_a: str
    best_b: str
    seed: int = 0
    values_a: dict = {"IG": 0.9, "Saliency": 0.8, "GNN": 0.7}
    values_b: dict = {"IG": 0.6, "Saliency": 0.5, "GNN": 0.4}

    @property
    def inverts(self) -> bool:
        return self.rho < 0

    @property
    def same_best(self) -> bool:
        return self.best_a == self.best_b


def _claim(ts):
    import make_tables as M

    return M._crossed_claim(ts)


def test_all_negative_and_all_differing_is_stated_as_such():
    c = _claim([_T(-0.4, "IG", "GNN"), _T(-0.8, "GNN", "Saliency")])
    assert "negatively correlated at every seed" in c
    assert "differs in every case" in c


def test_a_transporting_ranking_is_not_dressed_up_as_a_failure():
    """The outcome that would undercut the section, stated plainly."""
    c = _claim([_T(+0.9, "IG", "IG"), _T(+0.7, "IG", "IG")])
    assert "not negatively correlated" in c
    # The claim is agreement BETWEEN backbones at each seed. It deliberately
    # does not say "the same at every seed", which a reader takes as the
    # winner being stable full stop -- on the replication arm the winner
    # differs between seeds within one backbone, and the body says so.
    assert "agrees across backbones at each seed" in c
    assert "the same at every seed" not in c
    assert "differs in every case" not in c


def test_a_mixture_is_counted_not_rounded_to_the_convenient_end():
    c = _claim([_T(-0.6, "IG", "GNN"), _T(+0.5, "IG", "IG")])
    assert "1 of 2 seeds" in c
    assert "every seed" not in c
    assert "every case" not in c


def test_no_results_yields_no_claim():
    assert _claim([]) == ""


def test_the_claim_never_names_a_significance_it_did_not_test():
    """rho alone is in evidence here; p is reported in the table body."""
    c = _claim([_T(-0.4, "IG", "GNN")])
    for word in ("significant", "p <", "p<", "reliably"):
        assert word not in c.lower()
