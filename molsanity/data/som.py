"""The AstraZeneca site-of-metabolism evaluation set, as audit graphs.

Pre-registration 5 (`results/PREREGISTRATION_som.md`) fixes every choice this
module makes; it implements them and decides nothing.

What the annotations mean, established by inspection before the key was used
and recorded here because the alignment of atom indices is the one assumption
everything downstream rests on:

* Indices refer to RDKit's atom ordering of the SMILES as supplied. Across all
  120 compounds not one index falls outside its molecule, and
  ``torch_geometric.utils.from_smiles`` preserves that ordering, so the mask
  and the graph agree.
* A *group* is the set of alternative atoms at which one observed
  transformation can occur, not a connected moiety. Of the 33 exact groups
  whose atoms are not bonded to each other, 30 consist of
  symmetry-equivalent atoms -- two N-methyls of a dimethylamino, say, where
  demethylation at either gives the same metabolite. The remaining 3 list
  several alternatives including equivalent pairs. Every atom in a group is
  therefore a genuine site, and all of them are marked positive.
* Only groups flagged ``1`` (exact) are used. Groups flagged ``0`` mark a
  region rather than an atom, and including them would inflate the positive
  class with atoms the experiment does not implicate. Pre-registration 5 fixes
  this before any score exists.
"""
from __future__ import annotations

import ast
import csv
import logging
from pathlib import Path

log = logging.getLogger(__name__)

#: Dataset name under which these graphs are audited. Must match the entry in
#: ``groundtruth._NODE_GT_DATASETS`` or the mask is silently never read.
NAME = "AZ-SoM"

SMILES_COL = "SMILES"
GROUP_COL = "SoMs grouped (numbers provided are atom indices)"
FLAG_COL = "Exact SoM annotation (1) or extended SoM annotation (0) per group"
ID_COL = "Compound ID"


def _exact_atoms(row: dict, n_atoms: int) -> set[int]:
    """Atom indices flagged exact, bounded to the molecule."""
    raw_g = (row.get(GROUP_COL) or "").strip()
    raw_f = (row.get(FLAG_COL) or "").strip()
    if not raw_g or not raw_f:
        return set()
    try:
        groups = list(ast.literal_eval(raw_g))
        flags = list(ast.literal_eval(raw_f))
    except (ValueError, SyntaxError):
        # A handful of rows carry 'none' or an unparseable cell. Dropped and
        # counted by the caller, never guessed at.
        return set()
    out: set[int] = set()
    for group, flag in zip(groups, flags):
        if str(flag).strip() != "1":
            continue
        for token in str(group).split(","):
            token = token.strip()
            if token.isdigit() and int(token) < n_atoms:
                out.add(int(token))
    return out


def load_som_graphs(csv_path: Path) -> tuple[list, dict]:
    """The evaluation graphs, each carrying ``node_gt``, plus build stats.

    Returns only molecules with at least one exact site: a molecule with an
    all-zero mask contributes no positive class and its AUROC is undefined, so
    including it would silently drop arms rather than score them.
    """
    import torch
    from rdkit import Chem
    from rdkit import RDLogger
    from torch_geometric.utils import from_smiles

    RDLogger.DisableLog("rdApp.*")

    graphs = []
    stats = {"rows": 0, "unparseable_smiles": 0, "no_exact_annotation": 0,
             "graph_build_failed": 0, "kept": 0, "labelled_atoms": 0,
             "atoms_total": 0}

    for row in csv.DictReader(csv_path.open()):
        stats["rows"] += 1
        smiles = (row.get(SMILES_COL) or "").strip()
        mol = Chem.MolFromSmiles(smiles) if smiles else None
        if mol is None:
            stats["unparseable_smiles"] += 1
            continue
        atoms = _exact_atoms(row, mol.GetNumAtoms())
        if not atoms:
            stats["no_exact_annotation"] += 1
            continue
        try:
            g = from_smiles(smiles)
        except Exception:  # noqa: BLE001
            stats["graph_build_failed"] += 1
            continue
        if g.x is None or g.num_nodes == 0 or g.edge_index.numel() == 0:
            stats["graph_build_failed"] += 1
            continue
        if g.num_nodes != mol.GetNumAtoms():
            # The mask is indexed against RDKit's ordering. If the graph has a
            # different atom count the two cannot be aligned, and a
            # misaligned key would look like a real but wrong answer -- the
            # worst failure mode available here. Drop it.
            stats["graph_build_failed"] += 1
            continue
        mask = torch.zeros(g.num_nodes, dtype=torch.float)
        for i in atoms:
            mask[i] = 1.0
        g.node_gt = mask
        g.smiles = smiles
        g.compound_id = (row.get(ID_COL) or "").strip()
        # No measured clearance exists for these compounds (overlap with the
        # training sets is 2 molecules of 95). y is set to nan so that nothing
        # downstream can quietly treat it as a label: the audit needs the
        # model's PREDICTION, never a target, and a nan propagates loudly if
        # some path ever does use it.
        g.y = torch.tensor([[float("nan")]], dtype=torch.float)
        graphs.append(g)
        stats["kept"] += 1
        stats["labelled_atoms"] += len(atoms)
        stats["atoms_total"] += g.num_nodes

    log.info("AZ-SoM: %d of %d rows kept, %d labelled atoms over %d atoms",
             stats["kept"], stats["rows"], stats["labelled_atoms"],
             stats["atoms_total"])
    return graphs, stats
