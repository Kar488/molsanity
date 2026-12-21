"""What the package does and does not do with edge attributions.

R1.4 asked for edge attributions. Three adapters here are edge-native --
attention, GraphMask and PGExplainer -- and each computes an edge mask, so it is
tempting to record the comment as partly addressed. It is not, and an earlier
draft of LIMITATIONS.md said otherwise before the claim was checked against the
code.

What actually happens: each adapter projects its edge mask onto endpoint atoms
to produce the node attributions the audit consumes, and the edge vector is
carried on the ``Attribution`` object and then read by nothing. The persisted
per-molecule record carries derived metrics only.

These tests pin that state of affairs in both directions. If an edge attribution
ever does reach a metric or a record, the relevant test fails with a message
saying which document now overstates the opposite -- so the claim and the code
cannot drift apart in either direction.
"""
from __future__ import annotations

import re
from dataclasses import fields
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "molsanity"
LIMITATIONS = ROOT / "LIMITATIONS.md"
REVIEWS = ROOT / "paper" / "REVIEWS.md"


def test_no_metric_consumes_an_edge_attribution_as_an_edge():
    """Searched over the package outside the adapters themselves.

    If this fails, an edge mask has found a consumer, which is progress --
    update the "edge half of R1.4 is still open" paragraph in LIMITATIONS.md
    and the R1.4 row in paper/REVIEWS.md to match.
    """
    pat = re.compile(r"\b(?:attr|attribution|a|res|r)\.edge_attr\b|"
                     r"\bedge_attr_signed\b")
    hits = []
    for path in PKG.rglob("*.py"):
        rel = path.relative_to(ROOT).as_posix()
        if rel.startswith("molsanity/attributors/"):
            continue
        for i, line in enumerate(path.read_text().splitlines(), 1):
            if pat.search(line) and not line.lstrip().startswith("#"):
                hits.append(f"{rel}:{i}: {line.strip()}")
    assert not hits, (
        "an edge attribution now has a consumer outside the adapters:\n  "
        + "\n  ".join(hits)
        + "\nThis is progress on R1.4 -- update the edge-attribution paragraph "
          "in LIMITATIONS.md and the R1.4 row in paper/REVIEWS.md, which both "
          "currently say no metric consumes one."
    )


def test_the_persisted_record_carries_no_attribution_arrays():
    """Neither node nor edge attributions are retained per molecule.

    If this fails, the schema has gained an attribution field. That requires an
    AUDIT_SCHEMA_VERSION bump (or it silently serves stale cached cells), and
    the documents named in the message need updating.
    """
    from molsanity.audit.run import MoleculeAuditRecord

    names = {f.name for f in fields(MoleculeAuditRecord)}
    offenders = sorted(n for n in names
                       if n in {"node_attr", "edge_attr", "node_attr_signed",
                                "edge_attr_signed"})
    assert not offenders, (
        f"MoleculeAuditRecord now persists {offenders}. Bump AUDIT_SCHEMA_VERSION so "
        "cached cells are not served against the new schema, and update "
        "LIMITATIONS.md, which says no such field exists."
    )


def test_the_edge_native_adapters_all_project_onto_endpoints_the_same_way():
    """A difference between them must be a difference in the coefficients.

    All three sum an incident edge's importance onto both of its endpoints. If
    one of them ever uses a different projection, the three stop being
    comparable and a difference between their scores no longer isolates the
    coefficients.
    """
    import inspect

    from molsanity.attributors.attention import AttentionAttributor
    from molsanity.attributors.graph_mask import GraphMaskAttributor

    for cls in (AttentionAttributor, GraphMaskAttributor):
        src = inspect.getsource(cls.attribute)
        assert "node_attr[ei[0, k]] += em[k]" in src, (
            f"{cls.__name__} no longer sums incident-edge importance onto the "
            "source endpoint; the edge-native adapters are no longer comparable"
        )
        assert "node_attr[ei[1, k]] += em[k]" in src, (
            f"{cls.__name__} no longer sums onto the target endpoint"
        )


@pytest.mark.skipif(not LIMITATIONS.exists(), reason="LIMITATIONS.md missing")
def test_limitations_states_the_edge_half_is_open():
    """The honest version has to be the one on disk."""
    txt = LIMITATIONS.read_text()
    assert "edge half of R1.4 is still open" in txt, (
        "LIMITATIONS.md no longer states plainly that the edge half of R1.4 "
        "is open"
    )
    assert "read by nothing" in txt or "consumer of" in txt, (
        "LIMITATIONS.md no longer says what becomes of the edge mask"
    )
    # The earlier, wrong formulation must not come back.
    assert "its edge mask is persisted" not in txt, (
        "LIMITATIONS.md again claims the edge mask is persisted; it is not"
    )


@pytest.mark.skipif(not REVIEWS.exists(), reason="REVIEWS.md missing")
def test_the_reviews_row_does_not_claim_edge_support():
    txt = REVIEWS.read_text()
    assert "computed and persisted by the three edge-native adapters" not in txt, (
        "the R1.4 row again claims edge attributions are persisted"
    )
