"""A signed per-atom ground truth, which no benchmark in this audit provides.

Every correctness statistic elsewhere in MolSanity asks *where* the rationale
is. MUTAG's mask marks the nitro group, the synthetic arms mark motif
membership, and the externally authored molecular benchmarks mark atoms that
belong to a rationale. None of them says which way an atom pushes the
prediction, so whether an attributor recovers the *direction* of an effect has
been untestable here -- a gap the manuscript states rather than papers over.

Crippen's atomic logP scheme closes it. It assigns every atom a contribution
from its type, and those contributions are exactly additive: summed over a
molecule with explicit hydrogens they reproduce ``Crippen.MolLogP`` to floating
point. The contributions are signed and they are not all the same sign -- a
chlorine pushes logP up, a carboxyl oxygen pulls it down -- so an attribution
can be scored on direction and not only on location.

The decisive property is that a model *trained on Crippen logP* has a target
that is by construction the sum of these per-atom terms. For such a model the
contributions are not a proxy for the rationale, in the way MUTAG's SMARTS
pattern is a proxy for mutagenicity: they are the decomposition of the label
itself. An attributor that fails here cannot be defended on the grounds that
the model learned different chemistry from the annotator, because there is no
annotator and no other chemistry. That makes this the cleanest correctness
test in the audit, and the narrowest: it says nothing about whether an
attributor recovers chemistry a model had to *learn*, which is what every
other arm asks.

Hydrogens are folded onto the heavy atom they are attached to. The audit works
on heavy-atom graphs, so a hydrogen's contribution has to land somewhere for
the per-atom targets to sum to the label; leaving it out would silently break
the additivity that is this arm's entire justification.
"""
from __future__ import annotations

from typing import Sequence

#: Molecules whose contributions RDKit cannot compute are skipped rather than
#: scored at zero, since a zero contribution is a real and meaningful value.
__all__ = ["atom_logp_contributions", "signed_ground_truth",
           "CrippenUnavailable"]


class CrippenUnavailable(RuntimeError):
    """RDKit could not type every atom in the molecule."""


def atom_logp_contributions(mol) -> "list[float]":
    """Signed Crippen logP contribution per *heavy* atom, summing to MolLogP.

    Explicit hydrogens are added, typed, and each hydrogen's contribution is
    added to its heavy neighbour. The result sums to ``Crippen.MolLogP(mol)``
    to floating-point tolerance, which is asserted in the tests rather than
    assumed here, because the additivity is the property that makes this a
    ground truth at all.
    """
    from rdkit import Chem
    from rdkit.Chem import rdMolDescriptors

    if mol is None:
        raise CrippenUnavailable("no molecule")
    n_heavy = mol.GetNumAtoms()
    molh = Chem.AddHs(mol)
    try:
        contribs = rdMolDescriptors._CalcCrippenContribs(molh)
    except Exception as exc:  # noqa: BLE001 - RDKit raises several types here
        raise CrippenUnavailable(str(exc)) from exc
    if len(contribs) != molh.GetNumAtoms():
        raise CrippenUnavailable("contribution count does not match atom count")

    out = [0.0] * n_heavy
    for atom, (logp, _mr) in zip(molh.GetAtoms(), contribs):
        idx = atom.GetIdx()
        if atom.GetAtomicNum() == 1:
            nbrs = [n.GetIdx() for n in atom.GetNeighbors()]
            # A lone hydrogen (H2, a bare proton) has no heavy parent to carry
            # it. Such a molecule has no heavy-atom graph to attribute over, so
            # it is rejected rather than quietly losing the term.
            if not nbrs or nbrs[0] >= n_heavy:
                raise CrippenUnavailable("hydrogen with no heavy neighbour")
            out[nbrs[0]] += float(logp)
        else:
            if idx >= n_heavy:
                raise CrippenUnavailable("heavy atom reordered by AddHs")
            out[idx] += float(logp)
    return out


def signed_ground_truth(mol) -> dict:
    """The per-atom target plus the summaries a caller needs to use it safely.

    ``values`` are the signed per-atom contributions and ``total`` is their
    sum. ``mol_logp`` is RDKit's own ``Crippen.MolLogP`` for the same molecule,
    computed independently: it is the only thing ``total`` can be checked
    against. Comparing ``total`` with the sum of ``values`` would compare a
    number with itself, which is exactly the vacuous check a caller is likely
    to write.

    The location-only view (which atoms to mark as "the rationale") is built
    by the arm, not here, because it depends on a coverage fraction that is a
    property of the benchmark rather than of the chemistry.
    """
    vals = atom_logp_contributions(mol)
    from rdkit.Chem import Crippen
    n_pos = sum(1 for v in vals if v > 0)
    n_neg = sum(1 for v in vals if v < 0)
    return {
        "values": vals,
        "total": float(sum(vals)),
        "mol_logp": float(Crippen.MolLogP(mol)),
        "n_positive": n_pos,
        "n_negative": n_neg,
        # A molecule whose contributions all share a sign cannot discriminate
        # a direction-aware attributor from a magnitude-only one: any ranking
        # by magnitude gets the direction right for free. Flagged so such
        # molecules can be excluded from a direction claim.
        "signs_mixed": n_pos > 0 and n_neg > 0,
    }


def mixed_sign_fraction(mols: Sequence) -> float:
    """Share of molecules whose contributions are not all one sign.

    Reported with any direction result: if it is low, the arm cannot support
    a claim about direction however many molecules it holds.
    """
    ok = 0
    total = 0
    for m in mols:
        try:
            gt = signed_ground_truth(m)
        except CrippenUnavailable:
            continue
        total += 1
        ok += int(gt["signs_mixed"])
    return ok / total if total else float("nan")
