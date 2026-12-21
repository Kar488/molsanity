"""Deterministic dataset splits.

Primary regime: **Bemis-Murcko scaffold split** — groups molecules by their
Murcko scaffold and assigns whole scaffold groups to train/val/test so the test
set contains scaffolds unseen in training (distribution / scaffold shift). This
is the deterministic default. A random split is provided as an in-distribution
reference.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from ..utils import get_logger
from .chem import mol_from_data

log = get_logger()


@dataclass
class Split:
    train: list[int]
    val: list[int]
    test: list[int]
    kind: str
    # Grouping diagnostics. The fields are named for the scaffold split, which
    # defined them first, but every grouped split kind fills them with its own
    # groups: ``motif`` counts rationale groups and ``fingerprint`` counts
    # Butina clusters. ``degenerate`` means almost every molecule sits in its
    # own bucket, so the split is deterministic but is NOT a chemical shift
    # regime. Zero for ``random``, which has no groups by construction.
    n_scaffolds: int = 0
    n_scaffoldless: int = 0
    frac_grouped: float = 0.0
    degenerate: bool = False

    def as_dict(self) -> dict:
        return {
            "kind": self.kind, "train": self.train, "val": self.val, "test": self.test,
            "n_scaffolds": self.n_scaffolds, "n_scaffoldless": self.n_scaffoldless,
            "frac_grouped": self.frac_grouped, "degenerate": self.degenerate,
        }


def split_digest(split: "Split") -> str:
    """Short stable digest of the actual train/val/test partition.

    Anything cached *per split* — trained checkpoints above all — must key on
    this rather than on ``split.kind``. A checkpoint keyed on the string
    "scaffold" is reloaded unchanged when the scaffold partition itself is
    corrected, so the model keeps whatever molecules the old split gave it and
    is then evaluated on the new test set. That is silent train/test
    contamination, and it is what the 2026-08-03 scaffold fix would have caused.
    """
    import hashlib

    payload = "|".join(
        ",".join(str(i) for i in idx)
        for idx in (split.train, split.val, split.test)
    )
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def _murcko_scaffold_smiles(data) -> str:
    """Bemis-Murcko scaffold SMILES for one graph.

    Uses ``mol_from_data``, which parses the graph's own SMILES when it carries
    one and only falls back to MUTAG-style one-hot reconstruction otherwise.
    Going through ``graph_to_mol`` unconditionally (as this did until 2026-08-03)
    decodes every dataset with MUTAG's atom vocabulary, which turns MoleculeNet
    molecules into all-carbon skeletons and makes their scaffolds nearly unique —
    i.e. no grouping, so no scaffold shift. See ``test_splits.py``.

    Empty string is a valid bucket (acyclic / scaffold-less molecules group
    together deterministically).
    """
    from rdkit.Chem.Scaffolds import MurckoScaffold

    mol, source = mol_from_data(data)
    if mol is None or source == "none":
        return ""
    try:
        scaf = MurckoScaffold.MurckoScaffoldSmiles(mol=mol, includeChirality=False)
        return scaf or ""
    except Exception:
        return ""


def scaffold_split(
    dataset,
    frac_train: float = 0.8,
    frac_val: float = 0.1,
    seed: int = 0,
    labels=None,
) -> Split:
    """Deterministic Bemis-Murcko scaffold split.

    Largest scaffold groups are placed first (standard MoleculeNet behaviour) so
    the test set is dominated by rarer, unseen scaffolds — the shift regime. When
    ``labels`` are provided (classification), a deterministic post-hoc pass moves
    whole scaffold groups from train towards covering every class in every fold
    (no scaffold leakage) — otherwise imbalanced datasets yield single-class
    folds. That pass is best-effort, not a guarantee; see
    ``_ensure_class_coverage`` for the two cases where it cannot succeed.
    """
    scaffold_to_idx: dict[str, list[int]] = defaultdict(list)
    n_scaffoldless = 0
    for i in range(len(dataset)):
        scaf = _murcko_scaffold_smiles(dataset[i])
        # Molecules with no Murcko scaffold (acyclic) get unique buckets so they
        # distribute across splits instead of collapsing into one giant group
        # that would starve the test set.
        if not scaf:
            n_scaffoldless += 1
        key = scaf if scaf else f"__acyclic_{i}"
        scaffold_to_idx[key].append(i)

    # Deterministic ordering: by group size desc, then scaffold string.
    groups = sorted(scaffold_to_idx.values(), key=lambda g: (-len(g), min(g)))

    # Honesty check. A split over buckets that are almost all singletons is an
    # arbitrary deterministic partition, not a chemical shift regime; anything
    # measured "under scaffold shift" on such a dataset must not be reported as
    # such. Recorded on the Split so callers/artifacts can carry the caveat.
    n_mols = len(dataset)
    grouped = sum(len(g) for g in groups if len(g) > 1)
    degenerate = n_mols > 0 and (grouped / n_mols) < 0.10

    n = len(dataset)
    n_train, n_val = int(frac_train * n), int(frac_val * n)
    train, val, test = [], [], []
    # Standard MoleculeNet scaffold assignment: fill train, then val, then test
    # by *current count* (not fit-check), so no split is starved of examples.
    for group in groups:
        if len(train) < n_train:
            train.extend(group)
        elif len(val) < n_val:
            val.extend(group)
        else:
            test.extend(group)

    # Safety net: if a split is empty (pathological grouping), rebalance by
    # moving whole groups from the largest split. Keeps the split deterministic.
    if not test or not val:
        pool = sorted(train + val + test)
        n_tr, n_va = int(frac_train * n), int(frac_val * n)
        train, val, test = pool[:n_tr], pool[n_tr:n_tr + n_va], pool[n_tr + n_va:]
        log.warning("Scaffold split had an empty partition; applied index-based rebalance.")

    if labels is not None:
        train, val, test = _ensure_class_coverage(train, val, test, groups, labels)

    log.info(
        "Scaffold split: %d scaffolds over %d molecules (%d scaffold-less, "
        "%.1f%% of molecules in multi-member groups) -> train %d / val %d / test %d",
        len(groups), n_mols, n_scaffoldless, 100.0 * grouped / max(1, n_mols),
        len(train), len(val), len(test),
    )
    if degenerate:
        log.warning(
            "Scaffold split is DEGENERATE: only %.1f%% of molecules share a "
            "scaffold with another molecule, so this partition is deterministic "
            "but not a chemical shift regime. Do not report it as scaffold shift.",
            100.0 * grouped / max(1, n_mols),
        )
    return Split(
        sorted(train), sorted(val), sorted(test), kind="scaffold",
        n_scaffolds=len(groups), n_scaffoldless=n_scaffoldless,
        frac_grouped=grouped / max(1, n_mols), degenerate=degenerate,
    )


def _ensure_class_coverage(train, val, test, groups, labels):
    """Best-effort repair: move *whole* scaffold groups out of train until the
    val and test folds each carry every class. Deterministic, and it never
    splits a group, so no scaffold leaks across folds. For imbalanced
    classification under a scaffold split, folds can otherwise be single-class
    and AUC undefined.

    This is NOT a guarantee, and was described as one here and in the paper for
    several drafts. Two ways it does not hold:

    * If every member of a class sits in one scaffold group, that group can go
      to val or to test but not both, and the ``continue`` below leaves the
      other fold short rather than breaking the group. No exception is raised.
    * Only val and test are repaired. Moving a group out of train can take the
      last member of a class with it, so train can come out of this function
      *less* covered than it went in.

    Both are reachable; ``tests/test_split_class_coverage.py`` constructs an
    input that triggers them together. The same test checks the outcome that
    actually matters for this study -- that on its own classification arms,
    every fold does carry every class -- because that is a fact about these
    datasets and not a property of this function.
    """
    labels = {i: int(labels[i]) for i in range(len(labels))}
    classes = sorted(set(labels.values()))
    if len(classes) < 2:
        return train, val, test

    idx_to_group = {}
    for gi, g in enumerate(groups):
        for i in g:
            idx_to_group[i] = gi

    def classes_in(fold):
        return set(labels[i] for i in fold)

    train_s, val_s, test_s = set(train), set(val), set(test)
    for fold_s, name in ((val_s, "val"), (test_s, "test")):
        for c in classes:
            if c in classes_in(fold_s):
                continue
            # Find the smallest train scaffold group that contains class c.
            candidate_groups = sorted(
                {idx_to_group[i] for i in train_s if labels[i] == c},
                key=lambda gi: (len(groups[gi]), min(groups[gi])),
            )
            if not candidate_groups:
                continue
            gi = candidate_groups[0]
            members = [i for i in groups[gi] if i in train_s]
            for i in members:
                train_s.discard(i)
                fold_s.add(i)
            log.info("class-aware split: moved scaffold group (%d mols, class %s) "
                     "from train to %s for coverage", len(members), c, name)

    return sorted(train_s), sorted(val_s), sorted(test_s)


def random_split(
    dataset,
    frac_train: float = 0.8,
    frac_val: float = 0.1,
    seed: int = 0,
    labels=None,  # accepted for a uniform make_split signature; unused here
) -> Split:
    """Deterministic random split (in-distribution reference)."""
    n = len(dataset)
    rng = np.random.default_rng(seed)
    perm = rng.permutation(n).tolist()
    n_train, n_val = int(frac_train * n), int(frac_val * n)
    train = perm[:n_train]
    val = perm[n_train : n_train + n_val]
    test = perm[n_train + n_val :]
    return Split(sorted(train), sorted(val), sorted(test), kind="random")


def motif_split(dataset, frac_train=None, frac_val=None, seed: int = 0,
                labels=None) -> Split:
    """Motif holdout for generated graphs, per pre-registration 2.

    The partition is not computed here. The loader assigns each instance a
    ``motif_side`` and discards the instances whose rationale straddles the
    holdout boundary, because the retained pool depends on the holdout and the
    random control is required to run over that same pool. This function reads
    that assignment, so the two split kinds see an identical instance set and
    differ only in how it is partitioned.

    ``frac_train`` and ``frac_val`` are accepted and ignored: the fold sizes
    follow from the motif holdout, not from a requested ratio. They are
    accepted so the same config can drive both split kinds.
    """
    sides = []
    for i in range(len(dataset)):
        s = getattr(dataset[i], "motif_side", None)
        if s is None:
            raise ValueError(
                "motif split requires instances tagged with motif_side; this "
                "dataset was not built with motif_holdout enabled. Enable it "
                "in the dataset spec's extras rather than inferring a holdout "
                "here, which would partition a pool the random control does "
                "not share.")
        sides.append(int(s))
    train = [i for i, s in enumerate(sides) if s == 0]
    val = [i for i, s in enumerate(sides) if s == 1]
    test = [i for i, s in enumerate(sides) if s == 2]

    # Reuse the scaffold guard verbatim: a holdout over buckets that are almost
    # all singletons is an arbitrary deterministic partition, not a shift.
    groups: dict[tuple, list[int]] = defaultdict(list)
    for i in range(len(dataset)):
        ids = getattr(dataset[i], "motif_ids", None) or []
        groups[tuple(sorted(int(m) for m in ids))].append(i)
    n = len(dataset)
    grouped = sum(len(g) for g in groups.values() if len(g) > 1)
    degenerate = n > 0 and (grouped / n) < 0.10

    log.info("Motif holdout: %d rationale groups over %d instances "
             "(%.1f%% in multi-member groups) -> train %d / val %d / test %d",
             len(groups), n, 100.0 * grouped / max(1, n),
             len(train), len(val), len(test))
    if degenerate:
        log.warning(
            "Motif holdout is DEGENERATE: only %.1f%% of instances share a "
            "rationale group with another, so this partition is deterministic "
            "but not a structural shift regime. Do not report it as one.",
            100.0 * grouped / max(1, n))
    if not train or not test:
        raise ValueError(
            f"motif split produced an empty fold (train {len(train)}, "
            f"test {len(test)}); the holdout fractions cannot be satisfied.")
    return Split(train=train, val=val, test=test, kind="motif",
                 n_scaffolds=len(groups), n_scaffoldless=0,
                 frac_grouped=grouped / max(1, n), degenerate=degenerate)


#: Morgan fingerprint settings for the fingerprint-clustering split. Pinned
#: constants rather than config, because the partition they produce is what a
#: checkpoint is keyed on: a cutoff read from config would let two runs disagree
#: about what "the fingerprint split" means while both call it that.
FP_RADIUS = 2
FP_NBITS = 2048
#: Butina cutoff in **Tanimoto distance**, so 0.35 keeps molecules at similarity
#: >= 0.65 in one cluster. That is the usual working threshold for "same
#: chemical series" on ECFP4. It is fixed by convention and NOT fitted to any
#: dataset in this work: whatever grouping it produces on a given dataset is
#: measured and reported, degenerate included. Tuning it until a dataset groups
#: well would make the shift regime a function of the result.
#:
#: Two measured consequences, both disclosed rather than designed around:
#:   * The threshold is size-dependent. On a 25-heavy-atom series one para
#:     substituent moves ECFP4 similarity to ~0.77, so the series clusters; on a
#:     16-heavy-atom biaryl the same substitution gives ~0.60 and it does not.
#:     Small-molecule datasets therefore cluster less than their chemistry
#:     suggests. Measured in ``tests/test_fingerprint_split.py``.
#:   * Morgan radius-2 environments repeat along an unbranched chain, so
#:     n-alkanol homologues from C6 to C10 have *identical* fingerprints
#:     (similarity 1.0). They cluster at any cutoff, and no cutoff separates
#:     them. The Murcko rule, which gives each of them its own acyclic bucket,
#:     is the stricter of the two here.
FP_CUTOFF = 0.35
#: Above this many molecules the pairwise distance list stops being the cheap
#: part. 20k molecules is ~200M distances, which does not fit. Raise loudly
#: rather than exhaust memory halfway through a sweep.
FP_MAX_MOLECULES = 20000


def _assign_groups(groups, n: int, frac_train: float, frac_val: float):
    """Fill train, then val, then test with whole groups, largest group first.

    Lifted verbatim from ``scaffold_split`` so the fingerprint split partitions
    by the same rule and the two are comparable: any difference between them is
    then a difference in *grouping*, not in assignment.
    ``tests/test_fingerprint_split.py`` pins that equivalence against
    ``scaffold_split`` itself, which is left untouched -- rewriting the hot path
    to call this helper would be a behaviour-identical edit that still
    invalidates nothing, but also proves nothing.
    """
    n_train, n_val = int(frac_train * n), int(frac_val * n)
    train, val, test = [], [], []
    for group in groups:
        if len(train) < n_train:
            train.extend(group)
        elif len(val) < n_val:
            val.extend(group)
        else:
            test.extend(group)
    return train, val, test


def _morgan_fingerprints(dataset):
    """ECFP4 bit vectors for every graph, or ``None`` where the molecule is
    unreadable. Goes through ``mol_from_data`` for the same reason the scaffold
    path does: decoding every dataset with MUTAG's atom vocabulary turns real
    molecules into all-carbon skeletons, and a fingerprint of a lie clusters
    just as confidently as a fingerprint of a molecule."""
    from rdkit.Chem import rdFingerprintGenerator

    gen = rdFingerprintGenerator.GetMorganGenerator(
        radius=FP_RADIUS, fpSize=FP_NBITS)
    fps = []
    for i in range(len(dataset)):
        mol, source = mol_from_data(dataset[i])
        if mol is None or source == "none":
            fps.append(None)
            continue
        try:
            fps.append(gen.GetFingerprint(mol))
        except Exception:
            fps.append(None)
    return fps


def fingerprint_split(
    dataset,
    frac_train: float = 0.8,
    frac_val: float = 0.1,
    seed: int = 0,
    labels=None,
) -> Split:
    """Deterministic Taylor-Butina fingerprint-clustering split.

    The alternative grouping rule asked for in review. The Bemis-Murcko split
    has a known failure mode, guarded by ``degenerate`` above: on a dataset
    where almost every molecule carries its own scaffold, grouping by scaffold
    produces a partition that is deterministic and reproducible but separates no
    chemistry, and anything measured across it must not be reported as shift.
    Clustering whole-molecule fingerprints still separates chemistry on exactly
    those datasets, because it does not require a shared ring system -- only
    overall similarity.

    It is a different regime, not a better one, and the paper must report both:
    the fingerprint clusters are finer than scaffold buckets on congeneric
    series and coarser on datasets whose molecules share a ring system but
    little else. Which direction a given dataset moves is a measurement.

    ``seed`` is accepted for a uniform ``make_split`` signature and is
    **unused**: Butina is deterministic given a fixed input order and distance
    matrix, and there is nothing here to randomise. Saying so is better than
    threading a seed that changes nothing and implying the partition varies
    with it.
    """
    from rdkit import DataStructs
    from rdkit.ML.Cluster import Butina

    n_mols = len(dataset)
    if n_mols > FP_MAX_MOLECULES:
        raise ValueError(
            f"fingerprint split needs {n_mols * (n_mols - 1) // 2} pairwise "
            f"distances for {n_mols} molecules, above the {FP_MAX_MOLECULES} "
            "cap; cluster in blocks or raise FP_MAX_MOLECULES deliberately.")

    fps = _morgan_fingerprints(dataset)
    readable = [i for i, fp in enumerate(fps) if fp is not None]
    n_unreadable = n_mols - len(readable)

    # Lower-triangle distance list, the form Butina.ClusterData wants.
    dists: list[float] = []
    for row, i in enumerate(readable):
        if row == 0:
            continue
        sims = DataStructs.BulkTanimotoSimilarity(
            fps[i], [fps[j] for j in readable[:row]])
        dists.extend(1.0 - s for s in sims)

    raw = Butina.ClusterData(dists, len(readable), FP_CUTOFF, isDistData=True)
    # Butina indexes into ``readable``; map back to dataset indices. Molecules
    # with no readable structure get singleton clusters rather than being
    # dropped, so the fold sizes still cover the dataset.
    clusters = [[readable[k] for k in cl] for cl in raw]
    clusters.extend([i] for i, fp in enumerate(fps) if fp is None)

    # Deterministic ordering, identical to the scaffold rule: size desc, then
    # smallest member index.
    groups = sorted(clusters, key=lambda g: (-len(g), min(g)))

    grouped = sum(len(g) for g in groups if len(g) > 1)
    degenerate = n_mols > 0 and (grouped / n_mols) < 0.10

    train, val, test = _assign_groups(groups, n_mols, frac_train, frac_val)
    if not test or not val:
        pool = sorted(train + val + test)
        n_tr, n_va = int(frac_train * n_mols), int(frac_val * n_mols)
        train, val, test = pool[:n_tr], pool[n_tr:n_tr + n_va], pool[n_tr + n_va:]
        log.warning("Fingerprint split had an empty partition; applied "
                    "index-based rebalance.")

    if labels is not None:
        train, val, test = _ensure_class_coverage(train, val, test, groups, labels)

    log.info(
        "Fingerprint split (ECFP%d/%d bits, Butina cutoff %.2f Tanimoto "
        "distance): %d clusters over %d molecules (%d unreadable, %.1f%% of "
        "molecules in multi-member clusters) -> train %d / val %d / test %d",
        2 * FP_RADIUS, FP_NBITS, FP_CUTOFF, len(groups), n_mols, n_unreadable,
        100.0 * grouped / max(1, n_mols), len(train), len(val), len(test),
    )
    if degenerate:
        log.warning(
            "Fingerprint split is DEGENERATE: only %.1f%% of molecules share a "
            "cluster with another, so this partition is deterministic but not a "
            "chemical shift regime. Do not report it as one.",
            100.0 * grouped / max(1, n_mols))
    return Split(
        sorted(train), sorted(val), sorted(test), kind="fingerprint",
        n_scaffolds=len(groups), n_scaffoldless=n_unreadable,
        frac_grouped=grouped / max(1, n_mols), degenerate=degenerate,
    )


def make_split(dataset, kind: str = "scaffold", **kwargs) -> Split:
    if kind == "scaffold":
        return scaffold_split(dataset, **kwargs)
    if kind == "random":
        return random_split(dataset, **kwargs)
    if kind == "motif":
        return motif_split(dataset, **kwargs)
    if kind == "fingerprint":
        return fingerprint_split(dataset, **kwargs)
    raise ValueError(f"Unknown split kind: {kind}")
