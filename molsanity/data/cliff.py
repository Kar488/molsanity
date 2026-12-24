"""Activity-cliff training sets and per-pair evaluation graphs.

Pre-registration 6 (`results/PREREGISTRATION_cliff.md`, committed at a7334a3
before the key existed) fixes every choice this module makes; it implements
them and decides nothing.

Two loaders, because training and evaluation are different sets here, unlike
Pre-registration 5 where the evaluation molecules had no measured label at all:

* :func:`load_cliff_training` gives a target's whole compound set with measured
  potency as ``y``. This is what the backbones are trained on, under a random
  and a scaffold split.
* :func:`load_cliff_pairs` gives the evaluation graphs. Each matched pair
  contributes **two** graphs, one per member, each carrying the atoms that
  distinguish it from its partner as ``node_gt``. A compound appearing in
  several pairs appears several times with a different mask each time; that is
  the per-pair evaluation the pre-registration fixes, and unioning the masks
  would inflate the key.

The pairing is returned alongside the graphs because the selection rule needs
it: a pair is scored only where the trained model orders its two members
correctly in the direction of measured potency. Without that structure the
rule cannot be applied, and the rule is the reason this test can distinguish an
unfaithful attribution from a model that never used the atom.
"""
from __future__ import annotations

import csv
import gzip
import json
import logging
from pathlib import Path

log = logging.getLogger(__name__)

#: Evaluation-set name. Must match the entry in
#: ``groundtruth._NODE_GT_DATASETS`` or the mask is silently never read.
NAME = "ActivityCliff"

Y_COLUMN = "y [pEC50/pKi]"
SMILES_COLUMN = "smiles"


def load_cliff_training(csv_path: Path) -> tuple[list, dict]:
    """One MoleculeACE target as a regression training set.

    ``y`` is measured potency on a log scale (pKi or pEC50), so it needs no
    transform: it is already a log, exactly as AZ LogD7.4 was in
    `results/CHEMBL_AZ_TRANSFORM_DECISION.md`.
    """
    import torch
    from rdkit import Chem, RDLogger
    from torch_geometric.utils import from_smiles

    RDLogger.DisableLog("rdApp.*")

    graphs = []
    stats = {"rows": 0, "unusable_y": 0, "unparseable_smiles": 0,
             "graph_build_failed": 0, "kept": 0}

    with Path(csv_path).open() as fh:
        for row in csv.DictReader(fh):
            stats["rows"] += 1
            smiles = (row.get(SMILES_COLUMN) or "").strip()
            try:
                y = float(row[Y_COLUMN])
            except (KeyError, ValueError, TypeError):
                stats["unusable_y"] += 1
                continue
            if not smiles or Chem.MolFromSmiles(smiles) is None:
                stats["unparseable_smiles"] += 1
                continue
            try:
                g = from_smiles(smiles)
            except Exception:                    # noqa: BLE001
                stats["graph_build_failed"] += 1
                continue
            if g.x is None or g.num_nodes == 0 or g.edge_index.numel() == 0:
                stats["graph_build_failed"] += 1
                continue
            g.y = torch.tensor([[y]], dtype=torch.float)
            g.smiles = smiles
            graphs.append(g)
            stats["kept"] += 1

    log.info("Loaded %s: %d of %d compounds", Path(csv_path).stem,
             stats["kept"], stats["rows"])
    return graphs, stats


def load_cliff_pairs(key_path: Path, target: str) -> tuple[list, list, dict]:
    """Per-pair evaluation graphs for one target.

    Returns ``(graphs, pairs, stats)``. Each entry of ``pairs`` is
    ``{"a": i, "b": j, "more_potent": "a"|"b", "gap": float}`` indexing into
    ``graphs``.
    """
    import torch
    from rdkit import Chem, RDLogger
    from torch_geometric.utils import from_smiles

    RDLogger.DisableLog("rdApp.*")

    opener = gzip.open if str(key_path).endswith(".gz") else open
    with opener(key_path, "rt") as fh:
        K = json.load(fh)

    entry = K["targets"].get(target, {})
    graphs: list = []
    pairs: list[dict] = []
    stats = {"pairs_in_key": len(entry.get("pairs", [])), "pairs_kept": 0,
             "graph_build_failed": 0, "misaligned": 0, "labelled_atoms": 0,
             "atoms_total": 0}

    for p in entry.get("pairs", []):
        built = {}
        ok = True
        for side in ("a", "b"):
            smiles = p[side]["smiles"]
            mol = Chem.MolFromSmiles(smiles)
            if mol is None:
                ok = False
                stats["graph_build_failed"] += 1
                break
            try:
                g = from_smiles(smiles)
            except Exception:                    # noqa: BLE001
                ok = False
                stats["graph_build_failed"] += 1
                break
            if g.x is None or g.num_nodes == 0 or g.edge_index.numel() == 0:
                ok = False
                stats["graph_build_failed"] += 1
                break
            if g.num_nodes != mol.GetNumAtoms():
                # The mask indexes RDKit's ordering. A different atom count
                # means the two cannot be aligned, and a misaligned key looks
                # like a real but wrong answer -- the worst failure available.
                ok = False
                stats["misaligned"] += 1
                break
            mask = torch.zeros(g.num_nodes, dtype=torch.float)
            for i in p[side]["atoms"]:
                mask[i] = 1.0
            if float(mask.sum()) == 0.0 or float(mask.sum()) == g.num_nodes:
                # No positive class, or no negative class: AUROC is undefined
                # and the pair would silently drop an arm rather than score it.
                ok = False
                stats["graph_build_failed"] += 1
                break
            g.node_gt = mask
            g.smiles = smiles
            # Measured potency IS available for these compounds, and the
            # selection rule needs it. It is kept as y_true rather than y so
            # nothing downstream mistakes the evaluation set for a training
            # split of the same target.
            g.y_true = float(p[side]["y"])
            g.y = torch.tensor([[float("nan")]], dtype=torch.float)
            built[side] = g
        if not ok:
            continue
        ia = len(graphs)
        graphs.append(built["a"])
        ib = len(graphs)
        graphs.append(built["b"])
        pairs.append({"a": ia, "b": ib, "more_potent": p["more_potent"],
                      "gap": float(p["gap"])})
        stats["pairs_kept"] += 1
        for side in ("a", "b"):
            stats["labelled_atoms"] += int(built[side].node_gt.sum())
            stats["atoms_total"] += int(built[side].num_nodes)

    log.info("Cliff pairs for %s: %d of %d kept (%d graphs, %d labelled atoms)",
             target, stats["pairs_kept"], stats["pairs_in_key"], len(graphs),
             stats["labelled_atoms"])
    return graphs, pairs, stats


def retained_pairs(pairs: list[dict], preds: dict[int, float]) -> list[dict]:
    """Apply Pre-registration 6's selection rule.

    A pair is retained only where the model orders its two members correctly in
    the direction of measured potency. Two compounds differing at one position
    by at least a tenfold potency gap cannot both be ranked correctly from
    global descriptors alone, so on a retained pair the model demonstrably used
    the differing atom. That is what lets a null here indict the attribution
    rather than the pairing of model and key.
    """
    keep = []
    for p in pairs:
        pa, pb = preds.get(p["a"]), preds.get(p["b"])
        if pa is None or pb is None or pa != pa or pb != pb:
            continue
        predicted_more_potent = "a" if pa > pb else "b"
        if predicted_more_potent == p["more_potent"]:
            keep.append(p)
    return keep
