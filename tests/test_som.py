"""Tests for the site-of-metabolism evaluation set.

The mask these build is an *answer key*. A misaligned key does not crash; it
produces a plausible-looking score that is wrong, which is the worst failure
mode available in this project and precisely the thing the paper is about. So
these tests check the alignment and the semantics, not merely that the loader
returns objects.
"""
from __future__ import annotations

import csv
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
#: Committed under CC-BY-4.0 so these tests run without network access; see
#: data/AZ-SoM/PROVENANCE.md. The scratch path is a fallback for a tree where
#: the fetch script was used directly.
SOM_CSV = next(
    (p for p in (ROOT / "data" / "AZ-SoM"
                 / "AstraZeneca_SoM_annotations_120_Compounds.csv",
                 Path("/home/user/som_data/som.csv")) if p.is_file()),
    ROOT / "data" / "AZ-SoM"
    / "AstraZeneca_SoM_annotations_120_Compounds.csv")

pytest.importorskip("rdkit")
pytest.importorskip("torch_geometric")


def _rows():
    if not SOM_CSV.is_file():
        pytest.skip("SoM csv not fetched in this tree "
                    "(scripts/fetch_som.py --out <dir>)")
    return list(csv.DictReader(SOM_CSV.open()))


def test_the_dataset_name_is_wired_into_ground_truth_lookup():
    """A dataset whose mask exists but whose name is absent from the lookup
    trains and audits normally while silently scoring zero ground-truth
    molecules -- which reads as "no signal" rather than "not wired up". The
    groundtruth module's own comment records that this cost an experiment
    once; this test is what stops it costing another."""
    from molsanity.data.groundtruth import has_ground_truth
    from molsanity.data.som import NAME

    assert has_ground_truth(NAME), (
        f"{NAME} is not in groundtruth's dataset set; every gt_auroc on this "
        f"arm would be undefined and the sweep would look like a null")


def test_every_mask_aligns_with_its_molecule():
    """The one assumption everything downstream rests on: index i of the mask
    is atom i of the graph, and the graph has as many atoms as RDKit's parse of
    the same SMILES."""
    from rdkit import Chem

    from molsanity.data.som import load_som_graphs

    graphs, _ = load_som_graphs(SOM_CSV)
    assert graphs, "no graphs loaded"
    for g in graphs:
        mol = Chem.MolFromSmiles(g.smiles)
        assert mol is not None
        assert g.num_nodes == mol.GetNumAtoms(), g.smiles
        assert g.node_gt.numel() == g.num_nodes, g.smiles


def test_no_molecule_has_an_empty_or_total_mask():
    """An all-zero mask has no positive class and an all-one mask has no
    negative one; AUROC is undefined either way, so such a molecule would
    silently shrink the evaluation set rather than be scored."""
    from molsanity.data.som import load_som_graphs

    graphs, _ = load_som_graphs(SOM_CSV)
    for g in graphs:
        n_pos = int(g.node_gt.sum())
        assert 0 < n_pos < g.num_nodes, (g.smiles, n_pos, g.num_nodes)


def test_only_exact_annotations_are_used():
    """Pre-registration 5 fixes exact-only before any score exists. A loader
    that quietly included the extended groups would inflate the positive class
    with atoms the experiment does not implicate, and would be testing
    something the pre-registration does not describe."""
    import ast

    from molsanity.data.som import GROUP_COL, FLAG_COL, load_som_graphs

    graphs, _ = load_som_graphs(SOM_CSV)
    by_smiles = {g.smiles: g for g in graphs}

    checked = 0
    for row in _rows():
        g = by_smiles.get((row.get("SMILES") or "").strip())
        if g is None:
            continue
        try:
            groups = list(ast.literal_eval((row[GROUP_COL] or "").strip()))
            flags = list(ast.literal_eval((row[FLAG_COL] or "").strip()))
        except (ValueError, SyntaxError):
            continue
        extended_only = set()
        exact = set()
        for grp, flag in zip(groups, flags):
            idx = {int(x) for x in str(grp).split(",")
                   if x.strip().isdigit() and int(x) < g.num_nodes}
            (exact if str(flag).strip() == "1" else extended_only).update(idx)
        marked = {i for i in range(g.num_nodes) if float(g.node_gt[i]) > 0}
        assert marked == exact, (g.smiles, sorted(marked), sorted(exact))
        # An atom that appears ONLY in an extended group must not be marked.
        assert not (extended_only - exact) & marked, g.smiles
        checked += 1
    assert checked > 50, f"only {checked} molecules cross-checked"


def test_the_counts_match_the_preregistration():
    """The pre-registration quotes these before any score existed. If the
    loader drifts from them, the document describes a different test than the
    one being run."""
    from molsanity.data.som import load_som_graphs

    _, stats = load_som_graphs(SOM_CSV)
    assert stats["rows"] == 120
    assert stats["unparseable_smiles"] == 0
    assert stats["kept"] == 95
    assert stats["labelled_atoms"] == 227
    prereg = (ROOT / "results" / "PREREGISTRATION_som.md").read_text()
    assert "95" in prereg and "227" in prereg


def test_multi_atom_groups_are_alternative_sites_not_moieties():
    """The semantic claim the mask construction rests on, asserted rather than
    left in a comment.

    A group's atoms are frequently NOT bonded to one another. If they were
    meant to be a connected moiety that would indicate misaligned indices. They
    are not: they are alternative sites for one transformation -- most often
    symmetry-equivalent, such as two N-methyls on the same nitrogen, where
    demethylation at either gives the same metabolite. This test fails if that
    stops being true, because then the mask means something else.
    """
    import ast

    import networkx as nx
    from rdkit import Chem

    from molsanity.data.som import GROUP_COL, FLAG_COL

    disconnected = symmetric = 0
    for row in _rows():
        mol = Chem.MolFromSmiles((row.get("SMILES") or "").strip())
        if mol is None:
            continue
        graph = nx.Graph()
        graph.add_nodes_from(range(mol.GetNumAtoms()))
        for bond in mol.GetBonds():
            graph.add_edge(bond.GetBeginAtomIdx(), bond.GetEndAtomIdx())
        ranks = list(Chem.CanonicalRankAtoms(mol, breakTies=False))
        try:
            groups = list(ast.literal_eval((row[GROUP_COL] or "").strip()))
            flags = list(ast.literal_eval((row[FLAG_COL] or "").strip()))
        except (ValueError, SyntaxError):
            continue
        for grp, flag in zip(groups, flags):
            if str(flag).strip() != "1":
                continue
            idx = [int(x) for x in str(grp).split(",")
                   if x.strip().isdigit() and int(x) < mol.GetNumAtoms()]
            if len(idx) < 2 or nx.is_connected(graph.subgraph(idx)):
                continue
            disconnected += 1
            if len({ranks[i] for i in idx}) == 1:
                symmetric += 1

    assert disconnected >= 20, (
        "far fewer disconnected groups than when this key was audited; the "
        "annotation format may have changed")
    # 30 of 33 when audited. A large majority must stay symmetry-equivalent,
    # or the "alternative sites" reading is no longer the right one.
    assert symmetric / disconnected >= 0.8, (symmetric, disconnected)


def test_the_targets_are_nan_so_nothing_can_use_them_as_labels():
    """No clearance was measured for these compounds. The audit needs the
    model's prediction, never a target. nan rather than a plausible filler so
    that any path which does use one fails loudly instead of quietly training
    or scoring against an invented measurement."""
    import math

    from molsanity.data.som import load_som_graphs

    graphs, _ = load_som_graphs(SOM_CSV)
    for g in graphs:
        assert math.isnan(float(g.y.view(-1)[0])), g.smiles


def test_the_manuscript_section_is_written_for_both_outcomes():
    """The SoM paragraph was written before the sweep finished. That is only
    meaningful if it genuinely reads correctly either way: a section with only
    a confirmed branch would have been written in hope, and the ``\\else`` would
    have been added afterwards once the answer was known.

    Also checks the two limitations that must hold whichever way it fell are
    stated outside both branches, so neither can be read as an excuse produced
    by a null.
    """
    body = (ROOT / "paper" / "body.tex").read_text()
    start = body.find("\\subsection{The reliability signal against an "
                      "experimental answer key}")
    if start < 0:
        pytest.skip("SoM section not present in this tree")
    # To the start of the next subsection, not a fixed character count: a
    # window chosen by length silently stops covering the section once
    # prose is added, and then fails for the wrong reason. It did exactly
    # that when the key-geometry paragraph was inserted.
    _nxt = body.find("\\subsection{", start + 1)
    section = body[start:_nxt if _nxt > start else len(body)]

    assert "\\ifSomConfirmed" in section, "no outcome branch at all"
    assert "\\else" in section, (
        "the section has a confirmed branch and no alternative; it was not "
        "written to survive a null")
    # The outcome itself must come from the macro, never be asserted in prose.
    assert "\\somOutcome{}" in section

    tail = section[section.find("\\fi{}", section.find("\\else")):]
    for needle in ("hepatocytes", "not how fast"):
        assert needle in tail, (
            f"{needle!r} is inside an outcome branch; a limitation that only "
            f"appears for one outcome reads as an excuse, not a limitation")


def test_the_som_section_hand_types_no_statistics():
    """Same rule the rest of the manuscript is held to: every figure comes
    from a macro, so the prose cannot quote a number the test did not
    produce."""
    import re

    body = (ROOT / "paper" / "body.tex").read_text()
    start = body.find("\\subsection{The reliability signal against an "
                      "experimental answer key}")
    if start < 0:
        pytest.skip("SoM section not present in this tree")
    # To the start of the next subsection, not a fixed character count: a
    # window chosen by length silently stops covering the section once
    # prose is added, and then fails for the wrong reason. It did exactly
    # that when the key-geometry paragraph was inserted.
    _nxt = body.find("\\subsection{", start + 1)
    section = body[start:_nxt if _nxt > start else len(body)]
    section = section[:section.find("\\subsection", 10)] or section
    stray = [m for m in re.findall(r"(?<![\\A-Za-z0-9.])[0-9]+\.[0-9]+",
                                   section)]
    assert not stray, f"hand-typed decimals in the SoM prose: {stray}"
