"""Build the signed-ground-truth regression arm from real molecules.

The label is Crippen logP and the per-atom target is the decomposition of
that same label, so the model is trained on exactly the quantity the ground
truth decomposes. That is what separates this arm from every other one in the
audit: elsewhere the ground truth is an annotator's or a chemist's account of
what *should* matter, and an attributor that disagrees can always be defended
on the grounds that the model learned something else. Here there is nothing
else to learn.

The cost of that cleanliness is narrowness, and it should be stated wherever
the arm is used. Crippen logP is an additive atom-typing scheme, so a model
that fits it well has learned an additive function, and attributing an
additive function is the easiest case there is. A good score here is a
necessary condition for trusting an attributor, not a sufficient one, and a
*bad* score is the informative outcome: an attributor that cannot recover an
exactly additive, exactly known decomposition has no claim on a harder one.
"""
from __future__ import annotations

import logging

log = logging.getLogger("molsanity")


def build_crippen_arm(source_dataset, max_graphs: int = 600, seed: int = 0,
                      require_mixed_signs: bool = True,
                      min_atoms: int = 5, stats: dict | None = None) -> list:
    """Relabel real molecules with Crippen logP and attach signed per-atom targets.

    ``require_mixed_signs`` keeps only molecules whose atom contributions are
    not all one sign. On a single-signed molecule any magnitude ranking
    recovers the direction for free, so including them would inflate every
    direction statistic by an amount that depends on the dataset rather than
    on the attributor.

    Molecules RDKit cannot type are skipped and counted, never scored at zero:
    zero is a legitimate contribution value here, so a failure that defaulted
    to it would enter the ground truth as data.

    ``stats``, if given, is filled with the build's own counters -- including
    ``worst_residual``, the largest $|\\sum(\\text{per-atom}) -
    \\text{MolLogP}|$ seen. The caller writes it into the dataset's
    provenance, so the arm's central invariant is recorded in the cached
    artifact and not only in a log line that scrolls past.
    """
    import torch

    from .chem import mol_from_data
    from .crippen import CrippenUnavailable, signed_ground_truth

    graphs = []
    n_unparsed = n_untyped = n_single_sign = n_small = 0
    # The arm's central claim -- that the per-atom targets sum to the label --
    # is checked on every molecule as it is built and the worst residual is
    # logged, so the run's own log carries the evidence rather than a test
    # somewhere else vouching for it.
    worst_residual = 0.0
    for i in range(len(source_dataset)):
        src = source_dataset[i]
        n = int(src.num_nodes)
        if n < min_atoms:
            n_small += 1
            continue
        mol, source = mol_from_data(src)
        # "smiles_mismatch" is RDKit and the featuriser disagreeing about the
        # atom count -- explicit hydrogens, a salt, a stripped counterion. A
        # per-atom target cannot be aligned to the graph's nodes in that case,
        # and a length mismatch truncated silently would misalign every atom
        # after the first discrepancy, so it is skipped rather than trimmed.
        if mol is None or source == "smiles_mismatch":
            n_unparsed += 1
            continue
        if mol.GetNumAtoms() != n:
            n_unparsed += 1
            continue
        try:
            gt = signed_ground_truth(mol)
        except CrippenUnavailable:
            n_untyped += 1
            continue
        if require_mixed_signs and not gt["signs_mixed"]:
            n_single_sign += 1
            continue

        # Against RDKit's own MolLogP, not against gt["total"]: the latter IS
        # the sum of the values, so that comparison can never fail and would
        # have read as a passing check for the life of the arm.
        worst_residual = max(worst_residual,
                             abs(gt["total"] - gt["mol_logp"]))

        g = src.clone() if hasattr(src, "clone") else src
        vals = torch.tensor(gt["values"], dtype=torch.float32)
        g.y = torch.tensor([gt["total"]], dtype=torch.float32)
        g.node_gt_signed = vals
        # The location-only view, so this arm can also be scored by the
        # audit's existing magnitude statistics on the same molecules and the
        # signed and unsigned results are directly comparable. Top-k by
        # magnitude, k chosen as the atoms carrying most of the label.
        g.node_gt = _location_mask(vals)
        graphs.append(g)
        if len(graphs) >= max_graphs:
            break

    log.info(
        "Crippen arm: %d molecules (skipped %d unparsed, %d untypable, "
        "%d single-signed, %d too small); worst additivity residual "
        "|sum(per-atom) - MolLogP| = %.2e",
        len(graphs), n_unparsed, n_untyped, n_single_sign, n_small,
        worst_residual)
    if worst_residual > 1e-6:
        # Not a warning to be scrolled past: if the per-atom targets do not sum
        # to the label, the arm's entire justification is gone and every
        # direction number computed on it would be scored against something
        # that is not the label's decomposition.
        raise ValueError(
            "Crippen arm: per-atom contributions do not sum to the label "
            f"(worst residual {worst_residual:.3e}); the arm's premise does "
            "not hold and it must not be audited")
    if not graphs:
        raise ValueError("Crippen arm: no molecule survived filtering")
    if stats is not None:
        stats.update({
            "n_graphs": len(graphs),
            "worst_additivity_residual": worst_residual,
            "additivity_tolerance": 1e-6,
            "n_skipped_unparsed": n_unparsed,
            "n_skipped_untypable": n_untyped,
            "n_skipped_single_signed": n_single_sign,
            "n_skipped_too_small": n_small,
        })
    return graphs


def _location_mask(vals, frac: float = 0.5):
    """Atoms carrying the largest |contribution|, covering ``frac`` of the mass.

    A fixed top-k would mark the same number of atoms on a 6-atom and a
    40-atom molecule. Taking atoms in descending magnitude until half the
    total absolute contribution is covered marks "the atoms that determine
    this label" at a size that scales with the molecule, which is what the
    location statistics elsewhere in the audit assume.
    """
    import torch

    a = torch.abs(vals)
    total = float(a.sum())
    mask = torch.zeros_like(vals)
    if total <= 0:
        return mask
    order = torch.argsort(a, descending=True)
    run = 0.0
    for idx in order:
        mask[idx] = 1.0
        run += float(a[idx])
        if run >= frac * total:
            break
    # A mask covering every atom scores nothing, and so does an empty one.
    if mask.sum() in (0, mask.numel()):
        mask = torch.zeros_like(vals)
        mask[order[:max(1, len(order) // 4)]] = 1.0
    return mask


__all__ = ["build_crippen_arm"]
