"""The fingerprint-clustering split: the alternative grouping rule asked for in
review, and the properties that make it a grouping rule rather than a shuffle.

The claim it exists to support is narrow and these tests hold it to exactly
that. The Murcko rule groups by shared ring system; Butina clustering on ECFP4
groups by whole-molecule similarity. Neither dominates: the fixture below is
built so that each rule groups a series the other leaves apart, and the tests
assert both directions. Both rules then partition their groups by the *same*
assignment rule, so any difference in the resulting folds is a difference in
grouping and nothing else.
"""
from __future__ import annotations

import pytest

from molsanity.data import splits as S


# --- fixtures ---------------------------------------------------------------

def _graphs(smiles_list):
    """PyG graphs carrying their own SMILES, which is what ``mol_from_data``
    reads. Built the way the OpenADMET loader builds them."""
    from torch_geometric.utils import from_smiles

    out = []
    for smi in smiles_list:
        g = from_smiles(smi)
        g.smiles = smi
        out.append(g)
    return out


#: A drug-sized congeneric series (25 heavy atoms, one varying para
#: substituent). Shared Murcko core AND pairwise ECFP4 similarity 0.77-0.78, so
#: **both** rules group it.
DRUGLIKE = ["O=C(Nc1ccc(%s)cc1)c1ccc(S(=O)(=O)N2CCOCC2)cc1" % r
            for r in ("C", "CC", "Cl", "F", "OC")]
#: n-alkanol homologues. No ring system at all, so Murcko gives each its own
#: acyclic bucket; their Morgan radius-2 environments are identical, so the
#: fingerprint rule groups all five. **Only the fingerprint rule groups it.**
ALKANOLS = ["CCCCCCO", "CCCCCCCO", "CCCCCCCCO", "CCCCCCCCCO", "CCCCCCCCCCO"]
#: A small biaryl acid series (16 heavy atoms). Shared biphenyl Murcko core, but
#: one substituent on a molecule this size drops ECFP4 similarity to ~0.60,
#: below the 0.65 threshold. **Only the Murcko rule groups it.**
SMALL_BIARYL = ["OC(=O)c1ccc(-c2ccc(%s)cc2)cc1" % r
                for r in ("C", "CC", "Cl", "F", "OC")]
SINGLETONS = ["C1CC2CCC1C2", "O=S(=O)(N)c1ccc(N)cc1",
              "C1=CC2=CC=CC3=C2C(=C1)C=C3"]

#: Index blocks, in the order they are concatenated.
BLOCKS = {
    "druglike": range(0, 5),
    "alkanols": range(5, 10),
    "small_biaryl": range(10, 15),
    "singletons": range(15, 18),
}
ALL_SMILES = DRUGLIKE + ALKANOLS + SMALL_BIARYL + SINGLETONS


@pytest.fixture(scope="module")
def mixed():
    return _graphs(ALL_SMILES)


def _fold_of(sp):
    out = {}
    for name, fold in (("train", sp.train), ("val", sp.val), ("test", sp.test)):
        for i in fold:
            out[i] = name
    return out


def _clusters(sp_graphs):
    """The fingerprint rule's groups, recomputed, so a test can assert on the
    grouping itself and not only on the folds it produced."""
    from rdkit import DataStructs
    from rdkit.ML.Cluster import Butina

    fps = S._morgan_fingerprints(sp_graphs)
    d: list[float] = []
    for i in range(1, len(fps)):
        d.extend(1.0 - s for s in
                 DataStructs.BulkTanimotoSimilarity(fps[i], fps[:i]))
    return [sorted(c) for c in
            Butina.ClusterData(d, len(fps), S.FP_CUTOFF, isDistData=True)]


# --- the partition is a partition ------------------------------------------

def test_every_molecule_lands_in_exactly_one_fold(mixed):
    sp = S.fingerprint_split(mixed, frac_train=0.6, frac_val=0.2)
    assert sorted(sp.train + sp.val + sp.test) == list(range(len(ALL_SMILES))), \
        "a molecule was lost or duplicated"
    assert sp.kind == "fingerprint"


def test_the_partition_is_deterministic(mixed):
    a = S.fingerprint_split(mixed, frac_train=0.6, frac_val=0.2)
    b = S.fingerprint_split(mixed, frac_train=0.6, frac_val=0.2)
    assert (a.train, a.val, a.test) == (b.train, b.val, b.test)
    assert S.split_digest(a) == S.split_digest(b)


def test_the_seed_is_accepted_and_changes_nothing(mixed):
    """Documented behaviour, not an accident: Butina has nothing to randomise.
    If this starts failing, the docstring has become a lie."""
    a = S.fingerprint_split(mixed, frac_train=0.6, frac_val=0.2, seed=0)
    b = S.fingerprint_split(mixed, frac_train=0.6, frac_val=0.2, seed=12345)
    assert (a.train, a.val, a.test) == (b.train, b.val, b.test)


# --- it groups what it claims to group --------------------------------------

def test_a_druglike_congeneric_series_stays_in_one_cluster(mixed):
    """The central claim. Five molecules differing by one para substituent on a
    25-heavy-atom core are one chemical series and must not be split across the
    train/test boundary."""
    cl = _clusters(mixed)
    want = sorted(BLOCKS["druglike"])
    assert want in cl, f"the drug-sized series did not cluster; clusters={cl}"


def test_that_series_also_stays_in_one_fold(mixed):
    sp = S.fingerprint_split(mixed, frac_train=0.6, frac_val=0.2)
    folds = {_fold_of(sp)[i] for i in BLOCKS["druglike"]}
    assert len(folds) == 1, f"series split across folds {sorted(folds)}"


def test_unrelated_series_do_not_merge(mixed):
    """Grouping has to separate as well as join, or it is one big cluster."""
    cl = _clusters(mixed)
    for c in cl:
        blocks = {name for name, rng in BLOCKS.items()
                  if any(i in rng for i in c)}
        assert len(blocks) == 1, f"cluster {c} spans {sorted(blocks)}"


def test_it_reports_its_clusters_in_the_grouping_fields(mixed):
    sp = S.fingerprint_split(mixed, frac_train=0.6, frac_val=0.2)
    assert sp.n_scaffolds == len(_clusters(mixed))
    assert sp.n_scaffolds < len(ALL_SMILES), "every molecule in its own cluster"
    # The drug-like five and the alkanol five are the multi-member clusters.
    assert sp.frac_grouped == pytest.approx(10 / len(ALL_SMILES))
    assert sp.degenerate is False


def test_a_dataset_of_unrelated_molecules_is_flagged_degenerate():
    """The same honesty guard the scaffold split carries. Clustering does not
    rescue a dataset with no chemical series in it, and must not pretend to."""
    graphs = _graphs(["C", "CCO", "c1ccccc1", "O=C=O", "C1CC1N",
                      "FC(F)(F)S(=O)(=O)O", "c1ccc2[nH]ccc2c1", "ClP(Cl)Cl",
                      "C#N", "[Na+].[Cl-]"])
    sp = S.fingerprint_split(graphs, frac_train=0.6, frac_val=0.2)
    assert sp.degenerate is True
    assert sp.frac_grouped < 0.10


# --- a different rule, not a better one -------------------------------------

def test_each_rule_groups_a_series_the_other_leaves_apart(mixed):
    """Neither rule dominates, and the paper must not claim one does.

    * The n-alkanols have no ring system, so Murcko puts each in its own bucket;
      their Morgan environments are identical, so the fingerprint rule groups
      all five.
    * The small biaryl acids share a biphenyl core, so Murcko groups all five;
      on a 16-heavy-atom molecule one substituent takes ECFP4 similarity to
      ~0.60, below the 0.65 threshold, so the fingerprint rule does not.
    """
    from collections import defaultdict

    fp_cl = _clusters(mixed)
    scaf = defaultdict(list)
    for i in range(len(mixed)):
        s = S._murcko_scaffold_smiles(mixed[i])
        scaf[s if s else f"__acyclic_{i}"].append(i)
    scaf_groups = [sorted(g) for g in scaf.values()]

    alk, bi = sorted(BLOCKS["alkanols"]), sorted(BLOCKS["small_biaryl"])
    assert alk in fp_cl, "fingerprints should group the alkanol homologues"
    assert alk not in scaf_groups, "Murcko should not group the alkanols"
    assert bi in scaf_groups, "Murcko should group the biaryl series"
    assert bi not in fp_cl, "fingerprints should not group the small biaryls"


def test_the_two_rules_produce_different_folds(mixed):
    scaf = S.scaffold_split(mixed, frac_train=0.6, frac_val=0.2)
    fp = S.fingerprint_split(mixed, frac_train=0.6, frac_val=0.2)
    assert (scaf.train, scaf.val, scaf.test) != (fp.train, fp.val, fp.test)
    assert S.split_digest(scaf) != S.split_digest(fp)


def test_alkanol_homologues_have_identical_fingerprints():
    """Pins the mechanism the cutoff comment claims, so that comment cannot
    quietly become wrong. Radius-2 environments repeat along a chain, so no
    cutoff separates these -- it is not a threshold choice."""
    from rdkit import DataStructs

    fps = S._morgan_fingerprints(_graphs(ALKANOLS))
    for f in fps[1:]:
        assert DataStructs.TanimotoSimilarity(fps[0], f) == 1.0


def test_the_threshold_is_size_dependent():
    """The other disclosed consequence: the same chemical change clusters on a
    large molecule and does not on a small one."""
    from rdkit import DataStructs

    big = S._morgan_fingerprints(_graphs(DRUGLIKE))
    small = S._morgan_fingerprints(_graphs(SMALL_BIARYL))
    sim_big = min(DataStructs.TanimotoSimilarity(big[0], f) for f in big[1:])
    sim_small = min(DataStructs.TanimotoSimilarity(small[0], f)
                    for f in small[1:])
    assert sim_big >= 1.0 - S.FP_CUTOFF, sim_big
    assert sim_small < 1.0 - S.FP_CUTOFF, sim_small


# --- the same assignment rule as the scaffold split -------------------------

def test_assign_groups_reproduces_the_scaffold_assignment(mixed):
    """``_assign_groups`` is lifted from ``scaffold_split``, which is left
    untouched. This is what keeps the two from drifting: the helper, fed the
    scaffold split's own groups, must produce the scaffold split's own folds."""
    from collections import defaultdict

    frac_train, frac_val = 0.6, 0.2
    buckets: dict[str, list[int]] = defaultdict(list)
    for i in range(len(mixed)):
        s = S._murcko_scaffold_smiles(mixed[i])
        buckets[s if s else f"__acyclic_{i}"].append(i)
    groups = sorted(buckets.values(), key=lambda g: (-len(g), min(g)))

    tr, va, te = S._assign_groups(groups, len(mixed), frac_train, frac_val)
    ref = S.scaffold_split(mixed, frac_train=frac_train, frac_val=frac_val)
    assert (sorted(tr), sorted(va), sorted(te)) == (ref.train, ref.val, ref.test)


# --- wiring -----------------------------------------------------------------

def test_make_split_dispatches_the_new_kind(mixed):
    # The exact kwargs run_all.run_cell passes, so the pipeline can drive it.
    sp = S.make_split(mixed, kind="fingerprint", frac_train=0.6, frac_val=0.2,
                      seed=0, labels=None)
    assert sp.kind == "fingerprint"


def test_the_cache_key_carries_a_fingerprint_split_version():
    from molsanity.run_all import FINGERPRINT_SPLIT_VERSION, stage_config

    cell = {"dataset": "OpenADMET-KSOL", "backbone": "GINE",
            "attributor": "Saliency"}
    cfg = {"model": {}, "train": {}, "budget": {},
           "split": {"kind": "fingerprint", "frac_train": 0.6, "frac_val": 0.1}}
    sc = stage_config(cell, "fingerprint", cfg, seed=0)
    assert sc["split_version"] == FINGERPRINT_SPLIT_VERSION
    # And it does not leak into the kinds that were already running.
    assert "split_version" not in stage_config(cell, "random", cfg, seed=0)


def test_the_pinned_clustering_constants_are_what_the_paper_says():
    """Changing any of these changes every fingerprint partition, so they are
    pinned here and FINGERPRINT_SPLIT_VERSION must be bumped with them."""
    assert S.FP_RADIUS == 2          # ECFP4
    assert S.FP_NBITS == 2048
    assert S.FP_CUTOFF == 0.35       # Tanimoto distance, i.e. similarity 0.65
    assert S.FP_MAX_MOLECULES == 20000


def test_the_cutoff_is_documented_as_convention_not_fitted():
    """The cutoff is the one researcher degree of freedom this split has. The
    comment that says it was not tuned is load-bearing."""
    import inspect

    src = inspect.getsource(S)
    head = src.split("FP_CUTOFF = ")[0]
    assert "NOT fitted" in head
    assert "degenerate included" in head


def test_too_many_molecules_raises_instead_of_exhausting_memory():
    class _Huge:
        def __len__(self):
            return S.FP_MAX_MOLECULES + 1

        def __getitem__(self, i):  # pragma: no cover - never reached
            raise AssertionError("should have refused before touching data")

    with pytest.raises(ValueError, match="pairwise"):
        S.fingerprint_split(_Huge())


def test_unreadable_molecules_become_singletons_not_losses():
    """A graph with no SMILES and no MUTAG vocabulary has no fingerprint. It
    must still appear in a fold: dropping it would silently shrink the dataset
    the rest of the pipeline thinks it is auditing."""
    import torch
    from torch_geometric.data import Data

    graphs = _graphs(DRUGLIKE)
    graphs.append(Data(x=torch.zeros((3, 9), dtype=torch.long),
                       edge_index=torch.empty((2, 0), dtype=torch.long),
                       edge_attr=torch.empty((0, 3), dtype=torch.long)))
    sp = S.fingerprint_split(graphs, frac_train=0.6, frac_val=0.2)
    assert sorted(sp.train + sp.val + sp.test) == list(range(len(graphs)))
    assert sp.n_scaffoldless == 1
