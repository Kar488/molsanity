# MolSanity

**A reliability-audit framework for feature attributions on molecular graph
neural networks (GNNs) under scaffold shift.**

MolSanity does not propose a new attribution method. It audits *existing* ones —
Integrated Gradients, GNNExplainer, PGExplainer, Grad-CAM, SubgraphX — by asking
a different question: **when, and where, do molecular GNN attributions stop being
trustworthy under distribution (scaffold) shift?** It combines motif-native
(RDKit) attribution, a coherence battery, occlusion–attribution faithfulness,
cross-checkpoint stability, calibration linkage, and confidence/correctness
regime stratification, benchmarked head-to-head against GraphXAI, GraphFramEx,
DIG, and MolFaith.

Built **on top of** PyTorch Geometric, Captum, and RDKit — canonical
implementations are wrapped, never reimplemented.

> Status: **audit matrix live** — 5 backbones (GINE/GCN/GAT/MPNN/AttentiveFP) ×
> 6 attributors (IG/Saliency/InputXGradient/GuidedBackprop/GNNExplainer/PGExplainer)
> × Tier-1 exact-GT (SynthMotifs) + quasi-GT (MUTAG) + Tier-2 classification &
> **regression** (BBBP/ESOL/FreeSolv/Lipophilicity), with validated numbers in
> [`RESULTS.md`](RESULTS.md), a head-to-head [`BENCHMARK.md`](BENCHMARK.md), and
> publication figures in [`figures/`](figures/INDEX.md). See
> [`TASKS.md`](TASKS.md) for what remains.

### Reproducing the committed numbers

`pip install torch-geometric captum rdkit` resolves to whatever is current
today, and that set is **not** interchangeable with the one the sweep ran on.
On torch 2.13 with numpy 2.4, PyG's Captum adapter raises inside `set_masks`
and every gradient-attribution cell dies, on the same PyG and Captum versions
that work on the pinned stack. Install the pinned versions before concluding a
number fails to reproduce:

```bash
pip install torch==2.11.0 --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-lock.txt
pip install -e ".[dev]"
pytest -q
python -m molsanity.run_all --config configs/smoke.yaml
```

CI runs exactly that on every push, plus a second job that rebuilds the paper
from the committed results and fails on a LaTeX error, a missing glyph, or a
font arXiv would reject. If either job is green, the reproducibility claim
holds; if not, it does not.

## Install

```bash
# CPU stack (CI / laptop)
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -e ".[dev]"
pip install torch-geometric captum rdkit
# or:  make install-graph
```

GPU is auto-detected via `torch.cuda.is_available()`; all defaults are
CPU-tractable.

## Quickstart

```bash
# Tiny, honest end-to-end slice (minutes). Resumable: re-run to continue.
python -m molsanity.run_all --config configs/smoke.yaml
#   → RESULTS.md row + artifacts/figures/.../gt_validation.pdf

# Overnight matrix (broadens as backbones/datasets are wired in).
python -m molsanity.run_all --config configs/full.yaml   # or: make all

pytest -q          # unit tests (loaders, motifs, metrics, resumability)
```

Every run writes a manifest (`artifacts/run_manifest.json`) with seed, library
versions, git rev, and hardware for reproducibility. Stages are idempotent: each
writes a `.done` marker with a config hash, so finished work is never redone.

## Headline result — **faithfulness is not correctness**

MolSanity's central distinction is that an attribution can faithfully track the
model yet fail to recover the true motif. The numbers below are from the sweep
the manuscript reports, not from the earlier reduced-budget run this section
used to quote; `tests/test_readme_numbers.py` checks each of them against the
generated macros on every commit, so they cannot drift from the paper again.
Everything here is MUTAG · GINE with seven attributors, under a **scaffold
split** unless stated otherwise — full tables in
[`RESULTS.md`](RESULTS.md) and [`BENCHMARK_GT.md`](BENCHMARK_GT.md).

- **The most faithful attributor is the least correct.** Under scaffold shift
  GuidedBackprop tracks the model best of the seven (occlusion Spearman
  **0.616**) and recovers the nitro motif worst (GT AUROC **0.013**, against a
  chance value of 0.5 — not merely uninformative but near-perfectly
  *anti*-aligned). GNNExplainer, which the ground truth ranks best
  (**0.826**), is only mid-ranked on faithfulness (0.379). A faithfulness-only
  benchmark would have picked GuidedBackprop.
- **It is not an artefact of the shift.** In distribution the same cell
  separates the same way: GNNExplainer leads the ground truth at **0.858**
  while Saliency and InputXGradient sit at **0.002** and **0.013**. What the
  split changes is the sign of the occlusion scores, not the verdict.
- **Backbone matters as much as attributor.** On the fully crossed grid
  (6 attributors × 5 backbones × 5 ground-truth datasets × 2 splits × 3 seeds)
  Integrated Gradients localises at GT AUROC 0.853 on GINE and 0.658 on GCN,
  and PGExplainer runs from **0.798 on AttentiveFP — best of six there — to
  0.409 on GINE, where it is last of six**. Ranking attributors on one backbone
  and transporting the ranking picks the same leader 25 times of 120, which an
  exact binomial test cannot separate from the 16.7% of choosing at random
  (p = 0.221). See [`results/ATTRIBUTOR_TRANSPORT.md`](results/ATTRIBUTOR_TRANSPORT.md).
- **Non-molecular arms are excluded rather than quoted.** SynthMotifs,
  BA-2Motifs and ShapeGGen carry exact node labels but have no Bemis–Murcko
  scaffold, so their "scaffold" split is an arbitrary deterministic partition.
  They are reported, and kept out of every shift contrast; see
  [`LIMITATIONS.md`](LIMITATIONS.md).

- **Faithfulness stops predicting correctness under shift — quantified**
  ([`BENCHMARK_GT.md`](BENCHMARK_GT.md)). Both regimes are MUTAG · GINE, seven
  attributors, so the contrast isolates the split rather than the dataset. The
  ground truth ranks **GNNExplainer** best either side (0.858 in-distribution,
  0.826 under scaffold shift). No faithfulness metric recovers it in either
  regime — but the *rank correlation* between faithfulness and correctness is
  what separates them. Taken metric by metric, ρ(faithfulness, GT) goes
  0.143 → **−0.643** on occlusion, −0.357 → −0.321 on Fidelity+, and
  0.821 → **0.036** on the characterisation score. The occlusion reversal is
  the sharpest: under shift it selects GuidedBackprop, whose attributions
  score GT AUROC **0.013** — near-perfectly *anti*-aligned with the nitro
  motif — over GNNExplainer's 0.826 (paired Wilcoxon p < 0.0001).

  This bullet used to average the three metrics and report **+0.20 → −0.24**.
  The in-distribution mean is right; the shift mean is −0.31, and the error had
  stood since the reduced-budget run. It also quoted an across-seed spread for
  the occlusion reversal that no committed artifact now carries; the across-seed
  numbers live in [`results/SEED_VARIANCE.md`](results/SEED_VARIANCE.md).

  Two honest qualifications. Faithfulness rankings mismatch the ground truth
  *in-distribution too*, so the finding is a collapse in rank correlation, not
  a clean "agrees, then disagrees". And this contrast rests on MUTAG alone: it
  is the only ground-truth arm that is both molecular — BA-2Motifs, SynthMotifs
  and ShapeGGen are not molecules, so their scaffold split is flagged
  degenerate and excluded — and unsaturated, where MolMotif sits at GT AUROC
  ≈0.99 and ranking attributors is noise around a ceiling. See
  [`results/SEED_VARIANCE.md`](results/SEED_VARIANCE.md) and [`LIMITATIONS.md`](LIMITATIONS.md).
- **An attributor ranking need not transport between backbones — and need not
  be a property of the benchmark or the seed either.** The crossed design
  (attributor × backbone, same molecules, same split) runs on three arms. Over
  the five attributors unaffected by the GraphMask defect the ranking inverts
  on MUTAG at 2 of 3 seeds (ρ = −0.400, −0.900, **+0.300**), holds on
  MolMotifHard (+0.900, +0.700), and splits sign on MolMotif (+0.600, −0.359).
  Two of the three arms disagree with themselves across seeds. Nothing here
  reaches p < 0.05 under an exact permutation test — at n = 5 only a perfect
  |ρ| could — and nothing shows the architecture *caused* any of it. The
  tables are in [`RESULTS.md`](RESULTS.md) under *Crossed design*, regenerated
  by `python scripts/crossed_results.py`.

The capstone figure for the faithfulness/correctness point above is
[`figures/key/dissociation.pdf`](figures/key/dissociation.pdf). (MUTAG's motif
"ground truth" is a chemically motivated nitro-group *proxy*, clearly labelled as
such — see [`LIMITATIONS.md`](LIMITATIONS.md). Exact ground truth comes from the
synthetic Tier-1 sets.)

## Figures

Every generated figure lives in one browsable, committed folder —
**[`figures/`](figures/INDEX.md)** — so the whole visual record is reviewable
without running anything. All are vector **PDF + SVG**.

| folder | contents |
|---|---|
| [`figures/key/`](figures/key/) | the headline figures the paper leads with (incl. the capstone `dissociation`) |
| [`figures/summary/`](figures/summary/) | cross-matrix figures: GT heatmap, faithfulness/stability ECDFs, regime stratification, molecule grids |
| [`figures/cells/`](figures/cells/) | one folder per audited cell (`dataset__backbone__attributor__split`) |
| [`figures/INDEX.md`](figures/INDEX.md) | generated contents listing with a one-line description per figure |

The pipeline writes figures to `artifacts/figures/` (regenerable) and mirrors
them here at the end of every run; regenerate the mirror on demand with
`python -m molsanity.viz.collect`.

## Licence

MolSanity is **MIT** (`LICENSE`). Every *required* dependency is permissive
(BSD/MIT/PSF), so that is consistent.

One caveat worth reading before you install everything: **DIG
(`dive-into-graphs`), which provides SubgraphX, is GPL-3.0.** No GPL code is
vendored here — SubgraphX is wrapped by runtime import — and it is optional:
`pip install -e .` does not pull DIG, and without it SubgraphX cells are
skipped and logged while every other cell runs unchanged. If you do install it,
the combined environment is subject to GPL-3.0. See `THIRD_PARTY_LICENSES.md`.

Datasets are not redistributed here; they are fetched from their sources at run
time and each carries its own terms, recorded in the manifest below.

## Dataset manifest & licences

`molsanity.data` holds the manifest (loader, source, licence, cache path,
checksum). Provenance is logged per dataset to `data/<name>/provenance.json`.

| Tier | Datasets | Source | Status |
|------|----------|--------|--------|
| 1 | **SynthMotifs** (exact GT), **MUTAG** (proxy GT) | generated offline / PyG | ✅ audited |
| 1 | BA-2Motifs, ShapeGGen | PyG download / GraphXAI | ⚠ skip+log (unreachable here) |
| 1 | **CrippenLogP** (signed per-atom GT) | BBBP molecules relabelled by RDKit Crippen logP | ✅ audited |
| 2 | **BBBP, BACE** (classification); **ESOL, FreeSolv, Lipophilicity** (regression) | MoleculeNet (PyG) | ✅ audited |
| 2 | Tox21 | MoleculeNet (PyG) | ✅ loadable (single-task); deferred to overnight (5.8k) |
| 3 | **ClinTox** (clinical-trial toxicity), **SIDER** (side effects) | MoleculeNet single-task views | ✅ audited |
| 3 | **DILI** (drug-induced liver injury), **hERG** (cardiotoxicity) | Therapeutics Data Commons (PyTDC) | ✅ audited |

**CrippenLogP** is the only arm with a *signed* per-atom ground truth. Real
BBBP molecules are relabelled with their Crippen logP; RDKit computes each
atom's contribution analytically, and once each hydrogen is folded onto its
heavy neighbour the per-atom values sum to the graph label exactly (the
loader refuses to build if the worst residual exceeds 1e-6). Molecules whose
contributions are all one sign are excluded, since there a magnitude ranking
recovers the direction for free. The limit travels with the arm: an exactly
additive label is the easiest attribution problem there is, so a good score
is necessary for trusting an attributor and not sufficient, and a bad score
is the informative outcome.

The outcome was a bad score. Over 20 cells (5 attributors × GINE ×
{scaffold, random} × 2 seeds), 16 are scorable for direction — GNNExplainer
returns a magnitude-only mask and is recorded as unscorable, never as zero —
and the edge over each molecule's own constant-sign baseline is positive in 1
of those 16 (median −0.111, worst −0.433). This is not a model that failed to
fit: test R² is 0.621–0.815 and occlusion faithfulness is positive in all 20
cells. The attributions track the model in magnitude while carrying nothing
recoverable about sign, and localisation does not predict direction
(ρ = 0.012, p = 0.966). Regenerate with
`python -m molsanity.benchmark.audit_report`; artifacts are under
`results/artifacts/crippen/`.

Multi-task panels (Tox21 12-task, SIDER 27-task, ClinTox 2-task) are audited as
single-task binary views. Imbalanced classification uses a **class-aware scaffold
split** + inverse-frequency weighting so folds aren't single-class. TDC sets are
featurised with the same PyG `from_smiles` encoding as MoleculeNet (x: 9-dim,
edge_attr: 3-dim), so the backbones are drop-in; install with `pip install -e
'.[tdc]'`. Credential-gated ICU/EHR modalities (MIMIC, eICU, HiRID,
AmsterdamUMCdb) are **out of scope**: referencing them is a no-op (skipped +
logged), never a bypass attempt (Hard Rule 4).

Two synthetic/attributor extensions stay **honestly blocked** in this
environment (logged in [`LIMITATIONS.md`](LIMITATIONS.md), not silently dropped):
**SubgraphX** (DIG) and **ShapeGGen** (GraphXAI) both depend on the pre-2.5 PyG
ecosystem (`torch_sparse`/`torch_scatter` compiled extensions), which has no wheel
for the torch 2.13 here; DIG installs but cannot import, and GraphXAI's exact-GT
role is already covered by the offline **SynthMotifs** generator.

## Layout

```
molsanity/
  data/         manifest, caching, checksums, MUTAG/BA-2Motifs loaders,
                RDKit reconstruction, scaffold splits, ground-truth masks
  models/       GINE backbone, training + checkpointing, temperature scaling
  attributors/  uniform Attribution schema; Integrated Gradients (Captum/PyG)
  audit/        coherence battery, occlusion faithfulness, GT scoring, stats
  viz/          publication figures + RDKit molecule rendering
  run_all.py    staged, resumable entrypoint
configs/        smoke.yaml (CI) · full.yaml (overnight)
```

## Reproduction

Results are deterministic given the seed in the config. To reproduce the slice:
`python -m molsanity.run_all --config configs/smoke.yaml`. The CI workflow
(`.github/workflows/pipeline.yml`) runs the smoke config + tests on every push.

**Full-scale run on a free GPU.** The committed `RESULTS.md` is the reduced-budget
CPU matrix (audit metrics on 20–30 molecules/cell). For publication-scale numbers
(150 epochs, 50 IG steps, 100 audited molecules/cell, both splits), run
`configs/full.yaml` on any GPU — it is auto-detected, no code change. A one-click
Colab notebook (free T4 is sufficient) is in
[`notebooks/molsanity_full_run_colab.ipynb`](notebooks/molsanity_full_run_colab.ipynb);
the run is resumable from the committed checkpoints.

### Pretrained checkpoints (resume / rerun without retraining)

The trained GNN backbones behind every featured `RESULTS.md` row are committed
under [`artifacts/checkpoints/`](artifacts/checkpoints/) — 438 models
(classification + regression) across 20 datasets, plus their `_early`
intermediates (used by the cross-checkpoint stability metric), 839 `.pt` files
in all. They are the only part of `artifacts/` kept in git; everything
else there regenerates cheaply. An index with each model's real held-out metrics
is in [`artifacts/checkpoints/MANIFEST.md`](artifacts/checkpoints/MANIFEST.md),
regenerated by:

```bash
python -m molsanity.models.checkpoint_manifest
```

**How resume works.** Each checkpoint is named `<backbone>_<config_hash>.pt`,
where `config_hash` is a content hash of `{model, train, split, seed, backbone}`.
When you re-run `run_all`, it recomputes that hash per cell; if the matching
checkpoint exists it is **loaded instead of retrained** (see
`molsanity/models/train.py`). So on a fresh clone, the committed `RESULTS.md`
regenerates from the committed weights with **no training** — only the cheap,
deterministic attribution + audit stages re-run:

```bash
# 1) Tier-1 (MUTAG/SynthMotifs) + regression + a first pass at the imbalanced sets.
python -m molsanity.run_all --config configs/matrix.yaml
# 2) Class-weighted 60-epoch models for the imbalanced Tier-2/3 sets. Run this
#    SECOND: it owns the BBBP/BACE/SIDER/ClinTox rows (same cell keys as matrix,
#    but the class-aware split + inverse-frequency weighting is the honest model —
#    matrix's unweighted 30-epoch pass collapses to the majority class on these).
python -m molsanity.run_all --config configs/tier2.yaml
```

Both configs' checkpoints are committed, so both passes are 0-retrain. The
ordering matters only because `RESULTS.md` keys rows by
`dataset × backbone × attributor × split`, and the last writer wins; the two
committed checkpoints for those cells (e.g. BBBP GINE: unweighted 30-epoch vs
class-weighted 60-epoch) are both present so either can be inspected. Delete a
checkpoint (or change any of model/train/split/seed) and that cell retrains from
scratch, deterministically. Each checkpoint also stores its full training
`history`, so an examiner can inspect the learning curve directly:
`torch.load(path, weights_only=False)["history"]`.

## Scientific integrity

No number in any report is hand-entered; every value is computed by code in the
run and traceable to an artifact. Negative results are reported plainly.
`RESULTS.md` holds only validated numbers; open work lives in `TASKS.md`;
caveats in `LIMITATIONS.md`.
