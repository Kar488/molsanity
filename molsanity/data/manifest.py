"""Dataset manifest: maps each dataset to loader, source, licence, cache path.

The manifest is the single source of provenance. Every loader records where the
data came from and verifies a checksum of the materialised cache.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable


@dataclass(frozen=True)
class DatasetSpec:
    name: str
    tier: int
    task: str  # "graph-classification" | "graph-regression"
    source: str  # human-readable provenance
    licence: str
    loader: str  # dotted path key resolved in registry
    has_ground_truth: bool
    notes: str = ""
    extras: dict = field(default_factory=dict)


# Canonical manifest. Loaders are resolved lazily (see registry.py) so importing
# this module never triggers a heavy download.
MANIFEST: dict[str, DatasetSpec] = {
    # ---- Tier 1: ground-truth / quasi-ground-truth --------------------------
    "MUTAG": DatasetSpec(
        name="MUTAG",
        tier=1,
        task="graph-classification",
        source="PyG TUDataset (Debnath et al. 1991)",
        licence="Public benchmark (TU Dortmund graph collection)",
        loader="mutag",
        has_ground_truth=True,
        notes=(
            "188 nitroaromatic compounds; quasi-GT motif = nitro (NO2) groups, "
            "the canonical mutagenicity signal. See LIMITATIONS.md."
        ),
    ),
    "BA-2Motifs": DatasetSpec(
        name="BA-2Motifs",
        tier=1,
        task="graph-classification",
        source="Synthetic (Luo et al. 2020, PGExplainer)",
        licence="Synthetic / MIT-style research use",
        loader="ba2motifs",
        has_ground_truth=True,
        notes="Barabasi-Albert base + house/cycle motif; exact node GT.",
    ),
    "SynthMotifs": DatasetSpec(
        name="SynthMotifs",
        tier=1,
        task="graph-classification",
        source="Synthetic (PyG ExplainerDataset: BA base + house/cycle motif)",
        licence="Synthetic / generated offline",
        loader="synthmotifs",
        has_ground_truth=True,
        notes=(
            "Exact node ground truth (injected-motif nodes). Offline BA-2Motifs "
            "equivalent; validates the audit against real GT, not a proxy."
        ),
        extras={"num_graphs": 1000, "num_nodes": 25},  # 1000 matches BA-2Motifs
    ),
    "SynthMotifsXL": DatasetSpec(
        name="SynthMotifsXL",
        tier=1,
        task="graph-classification",
        source="Synthetic (PyG ExplainerDataset: BA base + house/cycle motif)",
        licence="Synthetic / generated offline",
        loader="synthmotifs",
        has_ground_truth=True,
        notes=(
            "Larger exact-GT twin of SynthMotifs (600 graphs) for a statistically "
            "powered head-to-head: with a 20% test fold this yields ~120 molecules "
            "with exact node ground truth per attributor, enough for paired tests."
        ),
        extras={"num_graphs": 600, "num_nodes": 25},
    ),
    # Pre-registration 2: four independent parent graphs, one per generator
    # seed, giving 4 x 5 backbones x 6 attributors = 120 arms. Settings and
    # seeds are fixed in results/PREREGISTRATION_synthetic_transfer.md and must
    # not be tuned: they were chosen from structural probes before any score
    # existed, and changing them after the fact would void the test.
    **{
        f"ShapeGGenT{i}": DatasetSpec(
            name=f"ShapeGGenT{i}",
            tier=1,
            task="graph-classification",
            source="GraphXAI (Agarwal et al. 2023), generated",
            licence="MIT (GraphXAI)",
            loader="shapeggen",
            has_ground_truth=True,
            extras={"hops": 2, "num_subgraphs": 50, "subgraph_size": 10,
                    "prob_connection": 0.05, "max_graphs": 600, "seed": i,
                    "max_tries_verification": 30, "motif_holdout": True,
                    "motif_test_frac": 0.35, "motif_val_frac": 0.10},
            notes=("Synthetic transfer test arm. Each planted motif is both "
                   "the grouping variable and the ground-truth rationale, so "
                   "the 'motif' split holds out the answer key itself. "
                   "Instances whose rationale straddles the holdout boundary "
                   "are dropped by the loader so the random control runs over "
                   "the same retained pool. Not a scaffold split and not to "
                   "be reported as one."),
        )
        for i in range(4)
    },
    "ShapeGGen": DatasetSpec(
        name="ShapeGGen",
        tier=1,
        task="graph-classification",
        source="GraphXAI (Agarwal et al. 2023)",
        licence="MIT (GraphXAI)",
        loader="shapeggen",
        has_ground_truth=True,
        # ShapeGGen's generator verifies each candidate graph and gives up
        # after a few tries; only the smaller settings build reliably, so these
        # are the largest values observed to succeed rather than the largest we
        # would like. ~164 nodes yields ~100+ scoreable k-hop subgraphs, which
        # is already several times the n of the other exact-GT arms.
        extras={"hops": 2, "num_subgraphs": 20, "subgraph_size": 8,
                "prob_connection": 0.4, "max_graphs": 400, "seed": 0,
                "max_tries_verification": 15},
        notes=("Node classification, adapted to graph classification by taking "
               "each labelled node's k-hop enclosing subgraph (k = message "
               "passing depth), which is where its explanation lives. Needs "
               "GraphXAI from a source checkout; skip+log if unavailable."),
    ),
    "MolMotif": DatasetSpec(
        name="MolMotif",
        tier=1,
        task="graph-classification",
        source="MoleculeNet BBBP molecules, relabelled by substructure presence",
        licence="MoleculeNet (open)",
        loader="molmotif",
        has_ground_truth=True,
        extras={"source_dataset": "BBBP", "motif": "halogen_aromatic",
                "max_graphs": 1000, "radius": 1, "seed": 0},
        notes=("Real drug-like molecules with EXACT node ground truth: the "
               "label is presence of a chemical substructure, so that "
               "substructure determines the label by construction rather than "
               "by assumption. Closes the gap where every other ground-truth "
               "arm is either molecular-but-proxy (MUTAG) or "
               "exact-but-non-molecular (SynthMotifs, BA-2Motifs). Easy by "
               "design: a probe of the audit, not a hard benchmark."),
    ),
    "CrippenLogP": DatasetSpec(
        name="CrippenLogP",
        tier=1,
        task="graph-regression",
        source="MoleculeNet BBBP molecules, relabelled by RDKit Crippen logP",
        licence="MoleculeNet (open) + RDKit (BSD-3)",
        loader="crippen",
        has_ground_truth=True,
        extras={"source_dataset": "BBBP", "max_graphs": 600, "seed": 0,
                "require_mixed_signs": True, "min_atoms": 5},
        notes=("The only arm in this audit with a SIGNED per-atom ground "
               "truth. Every other benchmark marks where a rationale is, not "
               "which way each atom pushes the prediction, so whether an "
               "attributor recovers DIRECTION is untestable on them. Crippen "
               "logP is an additive atom-typing scheme whose per-atom "
               "contributions sum exactly to the molecule's logP (hydrogens "
               "folded onto their heavy neighbour), so a model trained on "
               "this label has a target that IS the sum of the per-atom "
               "targets -- the ground truth is the decomposition of the "
               "label, not an annotator's account of it. "
               "THE LIMIT, which must be quoted with any result from this "
               "arm: an additive label is the easiest possible attribution "
               "problem. A good score here is necessary for trusting an "
               "attributor, not sufficient. A bad score is the informative "
               "outcome, because an attributor that cannot recover an "
               "exactly additive, exactly known decomposition has no claim "
               "on a harder one. Molecules whose contributions are all one "
               "sign are excluded: there, ranking by magnitude recovers the "
               "direction for free."),
    ),
    "MolMotifHard": DatasetSpec(
        name="MolMotifHard",
        tier=1,
        task="graph-classification",
        source="MoleculeNet Tox21 molecules, relabelled by carboxylic-acid presence",
        licence="MoleculeNet (open)",
        loader="molmotif",
        has_ground_truth=True,
        extras={"source_dataset": "Tox21", "motif": "carboxylic_acid",
                "max_graphs": 1000, "radius": 1, "seed": 0},
        notes=("MolMotif with the saturation removed. The default MolMotif arm "
               "labels on halogen-aromatic presence, which a GNN separates "
               "almost perfectly (GT AUROC 0.99-1.00) because a halogen is a "
               "RARE ELEMENT: the model can detect the atom rather than the "
               "arrangement. That ceiling is why MolMotif cannot adjudicate the "
               "regime contrast -- ranking attributors around 0.99 is noise. A "
               "carboxylic acid is built only from carbon and oxygen, which are "
               "everywhere in drug-like molecules, so no single-element "
               "shortcut exists and the model must learn the arrangement. "
               "Tox21 is the source because the motif is too rare in BBBP for a "
               "balanced task at n=1000 (410 molecules there, 1000 here). "
               "Ground truth is still EXACT by construction: the substructure "
               "defines the label. This is the arm that can corroborate or "
               "refute the shift contrast MUTAG currently carries alone."),
    ),
    "Benzene": DatasetSpec(
        name="Benzene",
        tier=1,
        task="graph-classification",
        source=("GraphXAI real_world (Sanchez-Lengeling et al., NeurIPS 2020; "
                "repackaged by Agarwal et al. 2023)"),
        licence="MIT (GraphXAI)",
        loader="graphxai_mol",
        has_ground_truth=True,
        extras={"graphxai_class": "Benzene", "max_graphs": 1000, "seed": 0,
                "balance": True},
        notes=("Real ZINC-derived molecules labelled by benzene-ring presence, "
               "with per-atom rationales published by a THIRD PARTY. That is "
               "the reason it is here. MolMotif and MolMotifHard are exactly "
               "labelled and molecular, but we built them, and a benchmark "
               "constructed by the authors of an audit is weaker corroboration "
               "than one that already existed. Expect it to behave like "
               "MolMotif rather than MolMotifHard: a benzene ring is a "
               "conspicuous substructure, so the task may saturate and rank "
               "attributors around a ceiling. It is included for independence, "
               "not for difficulty. A molecule may contain several rings and "
               "therefore several published rationales; the mask is their "
               "union."),
    ),
    "FluorideCarbonyl": DatasetSpec(
        name="FluorideCarbonyl",
        tier=1,
        task="graph-classification",
        source=("GraphXAI real_world (Sanchez-Lengeling et al., NeurIPS 2020; "
                "repackaged by Agarwal et al. 2023)"),
        licence="MIT (GraphXAI)",
        loader="graphxai_mol",
        has_ground_truth=True,
        extras={"graphxai_class": "FluorideCarbonyl", "max_graphs": 1000,
                "seed": 0, "balance": True},
        notes=("Real molecules whose label is the joint presence of a fluoride "
               "and a carbonyl, with third-party per-atom rationales. The "
               "conjunction is what makes this the more valuable of the two "
               "GraphXAI arms: the model cannot satisfy it by detecting one "
               "conspicuous group, so the ranking should spread rather than "
               "bunch at the ceiling -- the same reason MolMotifHard "
               "corroborates the shift contrast where MolMotif cannot. This is "
               "the arm that could replicate the central claim on data we did "
               "not construct."),
    ),
    "AlkaneCarbonyl": DatasetSpec(
        name="AlkaneCarbonyl",
        tier=1,
        task="graph-classification",
        source=("GraphXAI real_world (Sanchez-Lengeling et al., NeurIPS 2020; "
                "repackaged by Agarwal et al. 2023)"),
        licence="MIT (GraphXAI)",
        loader="graphxai_mol",
        has_ground_truth=True,
        extras={"graphxai_class": "AlkaneCarbonyl", "max_graphs": 1000,
                "seed": 0, "balance": True},
        notes=("The third of GraphXAI's real-molecule keys, labelled by the "
               "joint presence of an unbranched alkane chain and a carbonyl. "
               "The loader has been able to read it since GraphXAI was cloned "
               "from source, but it carried no spec, so every sweep that named "
               "it failed with 'Unknown dataset' and the model-blind floor was "
               "reported on six keys rather than seven. The conjunction makes "
               "it the companion to FluorideCarbonyl rather than to Benzene: a "
               "chain is not a conspicuous substructure the way a ring is, so "
               "a ring-membership rule should not reproduce this key. Whether "
               "some other model-blind rule does is the question the floor "
               "measurement answers, and it is a question the ring result on "
               "Benzene makes worth asking."),
    ),
    # ---- Tier 2: real molecular property prediction -------------------------
    # ---- Real measured ADMET endpoints, deliberately WITHOUT a key ---------
    # Peer review objected that every ground-truth arm here labels a single
    # substructure, so the audit is only ever demonstrated on toy keys. These
    # are real medicinal-chemistry compounds with real assay readouts, from
    # the OpenADMET-ExpansionRx release (CC-BY-4.0, public and ungated).
    #
    # They carry NO per-atom rationale. OpenADMET publishes molecule-level
    # measurements and nothing finer, so these arms cannot enter any
    # ground-truth comparison -- has_ground_truth is False as a fact about the
    # data, not a modelling choice. What they can carry is every axis that
    # needs no key: coherence, stability, calibration linkage, regime
    # stratification and abstention.
    #
    # Three endpoints, chosen by coverage in the 5,326-row training split
    # rather than by result: KSOL 96.3%, LogD 94.6%, MLM CLint 84.9%. The two
    # clearance/solubility endpoints span orders of magnitude and are modelled
    # on log10; LogD is already a log-scale quantity and is not transformed.
    #
    # A FOURTH was added on 2026-12-22: HLM CLint, 70.6% coverage (3,759 of
    # 5,326), the next endpoint by that same pre-committed coverage rule. It
    # is added because `results/MMP_KEY.md` carries 9,396 pair-level key
    # entries for it and nobody has ever measured whether any attributor
    # recovers them -- in either direction. The remaining five columns stay
    # out: Caco-2 Papp 40.5%, Caco-2 Efflux 40.6%, MPPB 24.4%, MBPB 18.3%,
    # MGMB 4.2% (and MGMB's key has zero labelled atoms).
    #
    # Added while Pre-registration 3's matched-pair run was still training and
    # before any `fidelity_ratio` of that test had been read, so the addition
    # cannot have been chosen to rescue that test's coefficient. See
    # `results/PREREGISTRATION_4_DRAFT_endpoint_expansion.md`. Adding a spec
    # here cannot invalidate a running matrix: `stage_config` in run_all.py
    # hashes the cell, budget, model, train, seed and schema version, and no
    # manifest content.
    "OpenADMET-LogD": DatasetSpec(
        name="OpenADMET-LogD", tier=2, task="graph-regression",
        source="OpenADMET-ExpansionRx Blind Challenge release (HuggingFace: "
               "openadmet/openadmet-expansionrx-challenge-data)",
        licence="CC-BY-4.0",
        loader="openadmet", has_ground_truth=False,
        notes="Measured logD. No per-atom rationale exists for this endpoint; "
              "the arm is for the no-ground-truth axes only.",
        extras={"endpoint": "LogD", "log10": False},
    ),
    "OpenADMET-KSOL": DatasetSpec(
        name="OpenADMET-KSOL", tier=2, task="graph-regression",
        source="OpenADMET-ExpansionRx Blind Challenge release (HuggingFace: "
               "openadmet/openadmet-expansionrx-challenge-data)",
        licence="CC-BY-4.0",
        loader="openadmet", has_ground_truth=False,
        notes="Kinetic solubility, log10-transformed. No per-atom rationale.",
        extras={"endpoint": "KSOL", "log10": True},
    ),
    "OpenADMET-MLM": DatasetSpec(
        name="OpenADMET-MLM", tier=2, task="graph-regression",
        source="OpenADMET-ExpansionRx Blind Challenge release (HuggingFace: "
               "openadmet/openadmet-expansionrx-challenge-data)",
        licence="CC-BY-4.0",
        loader="openadmet", has_ground_truth=False,
        notes="Mouse liver microsome intrinsic clearance, log10-transformed. "
              "No per-atom rationale.",
        extras={"endpoint": "MLM CLint", "log10": True},
    ),
    "OpenADMET-HLM": DatasetSpec(
        name="OpenADMET-HLM", tier=2, task="graph-regression",
        source="OpenADMET-ExpansionRx Blind Challenge release (HuggingFace: "
               "openadmet/openadmet-expansionrx-challenge-data)",
        licence="CC-BY-4.0",
        loader="openadmet", has_ground_truth=False,
        notes="Human liver microsome intrinsic clearance, log10-transformed. "
              "No per-atom rationale. Added 2026-12-22 as the fourth endpoint "
              "by the coverage rule, to be probed for matched-pair key "
              "recoverability on GINE before any wider arm is paid for.",
        extras={"endpoint": "HLM CLint", "log10": True},
    ),
    # FIFTH and SIXTH, added 2026-12-22 after Pre-registration 3 came back
    # VOID. These are the next two columns by the same coverage rule (40.5%
    # and 40.6%, 2157 and 2161 rows) and they carry 7,978 and 7,989 pair-level
    # key entries. They exist to answer one question: whether a NEW
    # pre-registered real-molecule test is purchasable at all. KSOL and LogD
    # cannot be reused for that -- their pooled coefficient has been seen, so
    # any test built around them is contaminated -- which leaves HLM CLint
    # plus whichever of these two is recoverable.
    #
    # log10 for both. The reasoning and the measured distributions are in
    # results/CACO2_TRANSFORM_DECISION.md, committed at b6c5d03, BEFORE these
    # specs existed and before any attribution was scored, because the draft
    # pre-registration requires the transform to be fixed in advance.
    #
    # Both are probed on GINE only before any wider arm is paid for, and both
    # probe results are published whatever they say -- MLM CLint inverted and
    # was published, which is the precedent.
    "OpenADMET-Caco2-Papp": DatasetSpec(
        name="OpenADMET-Caco2-Papp", tier=2, task="graph-regression",
        source="OpenADMET-ExpansionRx Blind Challenge release (HuggingFace: "
               "openadmet/openadmet-expansionrx-challenge-data)",
        licence="CC-BY-4.0",
        loader="openadmet", has_ground_truth=False,
        notes="Caco-2 apparent permeability, apical to basolateral, "
              "log10-transformed. No per-atom rationale. Added 2026-12-22 as "
              "a candidate for a replacement real-molecule test; admissible "
              "only if the GINE probe clears the 0.60 floor.",
        extras={"endpoint": "Caco-2 Permeability Papp A>B", "log10": True},
    ),
    "OpenADMET-Caco2-Efflux": DatasetSpec(
        name="OpenADMET-Caco2-Efflux", tier=2, task="graph-regression",
        source="OpenADMET-ExpansionRx Blind Challenge release (HuggingFace: "
               "openadmet/openadmet-expansionrx-challenge-data)",
        licence="CC-BY-4.0",
        loader="openadmet", has_ground_truth=False,
        notes="Caco-2 efflux ratio, log10-transformed because a ratio is "
              "log-normal by construction. No per-atom rationale. Added "
              "2026-12-22 as a candidate for a replacement real-molecule "
              "test; admissible only if the GINE probe clears the 0.60 floor.",
        extras={"endpoint": "Caco-2 Permeability Efflux", "log10": True},
    ),
    "ESOL": DatasetSpec(
        name="ESOL", tier=2, task="graph-regression",
        source="MoleculeNet via PyG", licence="MoleculeNet (open)",
        loader="moleculenet", has_ground_truth=False,
        extras={"molnet_name": "ESOL"},
    ),
    "FreeSolv": DatasetSpec(
        name="FreeSolv", tier=2, task="graph-regression",
        source="MoleculeNet via PyG", licence="MoleculeNet (open)",
        loader="moleculenet", has_ground_truth=False,
        extras={"molnet_name": "FreeSolv"},
    ),
    "Lipophilicity": DatasetSpec(
        name="Lipophilicity", tier=2, task="graph-regression",
        source="MoleculeNet via PyG", licence="MoleculeNet (open)",
        loader="moleculenet", has_ground_truth=False,
        extras={"molnet_name": "Lipo"},
    ),
    "BBBP": DatasetSpec(
        name="BBBP", tier=2, task="graph-classification",
        source="MoleculeNet via PyG", licence="MoleculeNet (open)",
        loader="moleculenet", has_ground_truth=False,
        extras={"molnet_name": "BBBP"},
    ),
    "BACE": DatasetSpec(
        name="BACE", tier=2, task="graph-classification",
        source="MoleculeNet via PyG", licence="MoleculeNet (open)",
        loader="moleculenet", has_ground_truth=False,
        extras={"molnet_name": "BACE"},
    ),
    "Tox21": DatasetSpec(
        name="Tox21", tier=2, task="graph-classification",
        source="MoleculeNet via PyG (multi-task; single task audited)",
        licence="MoleculeNet (open)",
        loader="moleculenet", has_ground_truth=False,
        notes="12-task nuclear-receptor/stress panel; we audit task 0 (NR-AR).",
        extras={"molnet_name": "Tox21", "task_index": 0, "task_name": "NR-AR",
                "num_classes": 2},
    ),
    # ---- Tier 3: chemistry-meets-medicine (TDC) -----------------------------
    "ClinTox": DatasetSpec(
        name="ClinTox", tier=3, task="graph-classification",
        source="MoleculeNet via PyG (clinical-trial toxicity; single task)",
        licence="MoleculeNet (open)",
        loader="moleculenet", has_ground_truth=False,
        notes="Clinical-trial toxicity (CT_TOX, task 1) — the chemistry-meets-"
              "medicine angle; imbalanced (112 toxic / 1368), class-weighted.",
        extras={"molnet_name": "ClinTox", "task_index": 1, "task_name": "CT_TOX",
                "num_classes": 2},
    ),
    "SIDER": DatasetSpec(
        name="SIDER", tier=3, task="graph-classification",
        source="MoleculeNet via PyG (side-effect panel; single task audited)",
        licence="MoleculeNet (open)",
        loader="moleculenet", has_ground_truth=False,
        notes="27 organ-system side-effect tasks; we audit task 0 (balanced).",
        extras={"molnet_name": "SIDER", "task_index": 0,
                "task_name": "Hepatobiliary disorders", "num_classes": 2},
    ),
    "DILI": DatasetSpec(
        name="DILI", tier=3, task="graph-classification",
        source="Therapeutics Data Commons", licence="TDC",
        loader="tdc", has_ground_truth=False, extras={"tdc_group": "Tox", "tdc_name": "DILI"},
    ),
    "hERG": DatasetSpec(
        name="hERG", tier=3, task="graph-classification",
        source="Therapeutics Data Commons", licence="TDC",
        loader="tdc", has_ground_truth=False, extras={"tdc_group": "Tox", "tdc_name": "hERG"},
    ),
}

# Explicitly out-of-scope, credential-gated modalities. Referencing these in a
# config is a no-op (skipped + logged), never an attempt to bypass gating.
BLOCKED = {"MIMIC", "eICU", "HiRID", "AmsterdamUMCdb"}


def get_spec(name: str) -> DatasetSpec:
    if name not in MANIFEST:
        raise KeyError(f"Unknown dataset '{name}'. Known: {sorted(MANIFEST)}")
    return MANIFEST[name]
