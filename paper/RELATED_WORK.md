# Related-work matrix — where MolSanity differs

MolSanity is not a new attribution method. It is a **reliability audit** that
composes ground-truth validation, coherence, occlusion faithfulness, stability,
calibration linkage, and **scaffold-shift regime stratification**, across
backbones and datasets, benchmarked head-to-head against existing frameworks.

## Capability matrix

Legend: ✓ = core capability · ~ = partial / possible but not central · ✗ = not a focus.

| Capability | GraphXAI | GraphFramEx | DIG | MolFaith | **MolSanity** |
|---|---|---|---|---|---|
| Ground-truth explanation benchmarks | ✓ (synthetic) | ~ | ✓ | ✗ | ✓ (synthetic + motif-proxy) |
| Faithfulness / fidelity metrics | ~ | ✓ | ✓ | ✓ | ✓ (reproduced for comparability) |
| Molecular-motif-native audit (RDKit) | ✗ | ✗ | ~ | ~ | ✓ (SSSR + Murcko + BRICS) |
| Occlusion–attribution agreement | ~ | ✓ | ~ | ✓ | ✓ |
| Cross-checkpoint stability | ✗ | ✗ | ✗ | ✗ | ✓ |
| Calibration linkage | ✗ | ✗ | ✗ | ✗ | ✓ |
| **Scaffold-shift regime stratification** | ✗ | ~ | ✗ | ✗ | ✓ (the core differentiator) |
| Multiple GNN backbones (agnostic) | ~ | ✓ | ✓ | ~ | ✓ (GINE/GCN/GAT/MPNN/AttentiveFP) |
| Paired statistics (Wilcoxon, bootstrap CI) | ~ | ~ | ~ | ~ | ✓ |
| Across-seed variance reported per cell | ✗ | ✗ | ✗ | ✗ | ✓ (3 seeds, `SEED_VARIANCE.md`) |
| Wraps canonical implementations (no re-impl) | ✓ | ✓ | ✓ | ✓ | ✓ (Captum/PyG/RDKit) |
| **Same statistic recomputed under every faithfulness metric** | ✗ | ✗ | ✗ | ✗ | ✓ (4 metrics x 2 splits, with leave-one-arm-out) |
| **Attributor x backbone varied together (crossed)** | ✗ | ✗ | ✗ | ✗ | ✓ (GINE x GPS, same molecules) |
| Signed and magnitude channels reported separately | ✗ | ✗ | ✗ | ~ | ✓ |
| **Signed per-atom ground truth (direction, not just location)** | ✗ | ✗ | ✗ | ✗ | ✓ (Crippen logP, additive to <1e-6) |
| Coverage stated against the full factorial | ✗ | ✗ | ✗ | ✗ | ✓ (186/1260; the gaps are named) |
| Prediction interval for an unaudited arm | ✗ | ✗ | ✗ | ✗ | ✓ (−0.917 to +0.924) |

B-XAIC (Proszewska et al., NeurIPS 2026 Evaluations & Datasets Track) is
treated in prose below rather than as a matrix column: its tasks are
*structure-detection* labels (does this molecule contain boron, a halogen, an
indole, a PAINS alert) rather than property prediction, so most rows above —
scaffold shift, calibration linkage, occlusion-attribution coupling to
correctness — have no counterpart in its design and a column of crosses would
misrepresent it.

## The explicit delta

- **vs B-XAIC** (Proszewska, Danel, Antoszek & Rymarczyk, NeurIPS 2026
  Evaluations & Datasets Track; arXiv:2505.22252): the strongest *ground-truth*
  benchmark on real molecules, and **stronger than MolSanity on that axis** —
  50,000 ChEMBL-35 molecules over seven binary tasks (boron, phosphorus,
  halogen, indole, PAINS, >4 rings, rings >6 atoms), each positive instance
  carrying ground-truth labels for **both** the atoms and the bonds of the
  detected pattern, and benchmarking a superset of our attributors (ours plus
  PGMExplainer, FlowX, GraphSHAP-IQ, ShapleyValueSampling, EdgeSHAPer, DnX,
  FastDnX) over GCN/GAT/GIN. It also scores **null explanations** on negative
  instances — crediting a method for flagging nothing when nothing is there —
  which MolSanity does not do and which is a real gap on our side. The delta is
  what the ground truth is *for*: B-XAIC's label is the pattern the task asks
  about, so a model that solves the task must use those atoms and the benchmark
  measures whether the explainer recovers a known-correct computation.
  MolSanity's question is the one a chemist faces instead — the model predicts a
  *property*, the attribution is the only account of why, and nothing guarantees
  the model used the chemically right atoms at all. Hence our axes with no
  B-XAIC counterpart: whether faithfulness predicts correctness, whether a
  ranking survives a scaffold shift or a change of backbone, whether the map
  survives re-training, and whether the *sign* is recoverable. The two are
  complementary, and a method should pass both; B-XAIC establishes that
  explainers struggle even when the ground truth is a substructure the model
  provably must use, which makes our weaker-grounded setting harder, not easier.
- **vs MolFaith** (Hiltscher, Bianciotto & Grisoni 2026, ChemRxiv,
  doi:10.26434/chemrxiv.10001594/v1, platform at github.com/molML/MolFaith):
  the closest work on the faithfulness axis, and **larger than MolSanity on that
  axis** — 8 attribution methods x 2 molecular representations x 5 architectures
  over ~14,000 molecules. We claim no broader faithfulness coverage. Their
  finding that some methods are inherently more faithful largely independently of
  architecture *converges* with ours that faithfulness does not shift
  systematically across splits (median change -0.001 over 43 paired cells). The
  delta is what that stability does and does not buy: the ordering that fails to
  survive the split is the **ground-truth** one, so a stable faithfulness ranking
  is not evidence of a stable correctness ranking. Our crossed design sharpens
  that into a direct contrast with their architecture-independence result: on
  the same molecules, with two backbones whose test AUC on that arm is within
  0.018, the **correctness** ranking of attributors correlates at −0.400 and
  −0.900 between them (five attributors; GraphMask is excluded from every
  reported coefficient, see LIMITATIONS.md). On a second arm, MolMotifHard,
  the identical design gives +0.900 and +0.700 instead, with the two backbones
  further apart in test AUROC (0.990–0.997 against 0.918–0.953). We state that
  descriptively: two benchmarks disagree, so the ranking is not a property of
  the attributor alone, but two arms cannot show that the architecture caused
  the difference. Faithfulness rankings may well be architecture-independent,
  as they report; the ranking a chemist needs is not guaranteed to be, and the
  two findings are compatible precisely because they rank different things. MolSanity adds correctness
  under shift, cross-checkpoint stability, calibration linkage, and
  confidence/correctness regime stratification (which locates part of the
  per-molecule faithfulness variance they report).
- **vs GraphXAI / GraphFramEx** (general GNN explanation evaluation): MolSanity is
  molecular-motif-native (RDKit) and centres the **scaffold-shift regime**, which
  general-graph frameworks do not target.
- **vs DIG** (methods + metrics library): DIG supplies implementations MolSanity
  *wraps*; MolSanity contributes the shift-stratified reliability audit on top.

## Empirical hook (validated in this repo)

On MUTAG × GINE under a scaffold split, Saliency and InputXGradient are
*faithful* (occlusion Spearman ≈ 0.38/0.40) yet **anti-aligned with the nitro
ground truth** (GT AUROC ≈ 0.03/0.04), while IG (0.54) and GNNExplainer (0.49)
recover it at similar faithfulness — a >0.5 AUROC localisation gap. Crucially,
the ranking **flips** on SynthMotifs (exact node ground truth, GINE at 100 %
accuracy): there Saliency is best (0.98), IG 0.74, GNNExplainer at chance (0.50).
No attributor is universally reliable; a faithfulness-only benchmark would miss
this regime dependence. MolSanity's ground-truth + shift view surfaces it. See
`RESULTS.md` / `BENCHMARK.md` for the computed numbers.

> References: GraphXAI (Agarwal et al., Scientific Data 10:144, 2023);
> GraphFramEx (Amara et al., LoG 2022); DIG (Liu et al., JMLR 22(240), 2021);
> MolFaith (Hiltscher, Bianciotto & Grisoni, ChemRxiv 2026,
> doi:10.26434/chemrxiv.10001594/v1); B-XAIC (Proszewska, Danel, Antoszek &
> Rymarczyk, NeurIPS 2026 Evaluations & Datasets Track, arXiv:2505.22252,
> doi:10.48550/arXiv.2505.22252); Sanchez-Lengeling et al. (NeurIPS 2020);
> MUTAG (Debnath et al., J. Med. Chem. 34(2):786-797, 1991).
