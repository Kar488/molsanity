# LIMITATIONS.md — MolSanity

Honest, running list of caveats, scope limits, and known weaknesses. Kept
current alongside RESULTS.md.

## Corrections to previously published numbers

- **The scaffold split was not a scaffold split, except on MUTAG (found
  2026-08-03; all shift results before this date are withdrawn).**
  `splits._murcko_scaffold_smiles` reconstructed every graph through
  `graph_to_mol`, which decodes atom features using MUTAG's 7-way atom one-hot.
  MoleculeNet and TDC graphs use a 9-dim vector whose first entry is the atomic
  number, so `argmax` picked index 0 for almost every atom and each molecule was
  rebuilt as an all-carbon skeleton. The Murcko scaffolds of those skeletons are
  near-unique, so every molecule fell into its own bucket and the partition
  became a deterministic index split with no scaffold grouping at all. Measured
  fraction of test molecules sharing a *true* Bemis-Murcko scaffold with a
  training molecule: **ClinTox 50.3%, BBBP 56.1%, BACE 30.3%** — a correct
  scaffold split leaks none, by construction. Consequences:
  - Every "under scaffold shift" number computed before 2026-08-03 on a dataset
    other than MUTAG is invalid and is not reported. 99 cell-runs are being
    recomputed.
  - MUTAG is unaffected in kind (it ships no SMILES, so the one-hot path is the
    correct one for it), though the fix changes its grouping slightly, 52 -> 47.
  - The random-split arm, the motif battery, `motif_top1_share` and the
    ground-truth masks never used this code path and are unaffected.
  - Fixed by routing through `mol_from_data`, which parses the graph's own
    SMILES when it has one. Regression tests in `tests/test_splits.py` fail
    against the old implementation.
  - The lesson worth keeping: the split reported `2038 scaffolds` over ~2039
    BBBP molecules and nothing flagged it, because a near-1:1 ratio reads as
    "diverse chemistry" rather than "no grouping happened". RDKit on BBBP's own
    SMILES gives 1025. `scaffold_split` now records `frac_grouped` and
    `degenerate` on the `Split` and warns when a partition is not a shift regime.

## Scope

- **Three of the ground-truth datasets cannot support a shift contrast at all.**
  BA-2Motifs, SynthMotifs and ShapeGGen are not molecules, so a Bemis-Murcko
  scaffold is undefined for them; post-fix, `scaffold_split` reports
  `frac_grouped = 0.000, degenerate = True` on all three — every graph in its own
  bucket. Their "scaffold" partition is deterministic and reproducible but is not
  a chemical shift, and they are excluded from the shift analysis and reported as
  random-split evidence only. The shift contrast rests on the five molecular
  arms: MUTAG (proxy ground truth), MolMotif and MolMotifHard (exact by our own
  construction), and Benzene and FluorideCarbonyl (per-atom rationales published
  by Sanchez-Lengeling et al., repackaged by GraphXAI — the only two we neither
  designed nor labelled).
- **The pooled shift effect did not survive the two new arms, and that is now
  the reported result.** Restricted to MUTAG/MolMotif/MolMotifHard the pooled
  faithfulness–correctness correlation runs +0.009 (p = 0.962) → −0.356
  (p = 0.042) over 33 cells. Over all five arms and 47 cells it is +0.222
  (p = 0.134) → −0.124 (p = 0.405): no effect in either regime. Both figures are
  recomputed from the same run by restricting the arm set. Per-arm values under
  shift span −0.564 (MUTAG) to +0.786 (FluorideCarbonyl), so no pooled
  coefficient describes any single arm. The paper reports the five-arm result
  and records the supersession explicitly.
- **Benzene and FluorideCarbonyl are single-functional-group detection tasks.**
  They are the only externally labelled molecular arms and are weighted
  accordingly, but a rationale that is one functional group is an easier
  localisation problem than the multi-centre rationales behind most real ADMET
  endpoints. They widen the evidence; they do not make it representative.
- **CPU-only development environment.** All defaults are CPU-tractable. The
  overnight full matrix assumes a single modern GPU; without one, use `--budget`
  to run a reduced-but-honest subset (clearly labelled in reports).
- **The proxy objection is now answered two ways.** Faber et al. (KDD 2021)
  argue that comparing against a known rationale misleads when the trained model
  does not use that rationale, so a low GT AUROC may say something about the
  model rather than the attribution. Two additions address it directly:
  - **MolMotif** (`molsanity/data/molmotif.py`): real drug-like molecules
    relabelled so the class *is* presence of a chemical substructure. The
    ground truth is exact **by construction**, and the arm is molecular. It is
    the only arm that is both. Easy by design, and labelled as a probe of the
    audit rather than a hard benchmark.
  - **The rationale-use test** (`molsanity/audit/rationale.py`): per molecule,
    occlude the ground-truth substructure. If the prediction collapses, the
    model demonstrably uses it, and an anti-aligned attribution is wrong by the
    model's own behaviour, not by disagreement with a chemical prior. If it does
    not, Faber applies and the molecule is reported separately. The headline
    number is `n_anti_aligned_despite_model_using_it`.
- **MUTAG "ground truth" is quasi-ground-truth.** MUTAG has no per-atom
  explanation labels shipped with the PyG `TUDataset`. We derive a chemically
  motivated proxy mask (nitro / aromatic-nitro groups, the canonical
  mutagenicity motifs from Debnath et al. 1991) via RDKit SMARTS. This is a
  motif-level proxy, not annotator ground truth; it is labelled as such wherever
  used. Exact ground truth comes from the offline SynthMotifs generator, and
  (from the next sweep onward) from BA-2Motifs.

## Data

- **SynthMotifs** provides *exact* node ground truth but is a **structural,
  non-molecular** synthetic task (BA base + house/cycle motif); it validates the
  audit machinery, not chemical generalisation. (The sentence that stood here,
  "molecular ground truth remains the MUTAG nitro *proxy* until
  BA-2Motifs/ShapeGGen are reachable", is stale: the exactly-labelled
  MolMotif, MolMotifHard and Benzene arms now carry molecular node ground
  truth. ShapeGGen and FluorideCarbonyl remain blocked.)
- **DILI / hERG (Therapeutics Data Commons)** are wired via PyTDC and audited
  (DILI GINE acc 0.80/AUC 0.82; hERG GCN acc 0.90/AUC 0.80). They carry **no node
  ground truth** (gt_auroc is "—"), so they extend the coherence/faithfulness/
  calibration battery to real ADMET-toxicity endpoints but not the GT-localisation
  axis — that axis stays anchored on SynthMotifs (exact) and the MUTAG proxy.
- **SubgraphX (DIG): resolved, but postdates the committed run.** The earlier
  entry here said no wheel exists for `torch_sparse`/`torch_scatter` at torch
  2.13 and that source builds hang. That was wrong: they build from source
  (slowly, ~15 min), DIG then installs and imports, and SubgraphX is now wrapped
  in `attributors/subgraphx.py` with tests in which it recovers a planted
  five-node motif exactly. It is enabled in `configs/full.yaml`. (The sentence
  that stood here — "No SubgraphX row exists in the committed results, so every
  perturbation-family statement still rests on GNNExplainer alone" — was true
  when written and is now stale: the committed `RESULTS.md` carries 15
  SubgraphX cells, and SubgraphX accounts for 55% of the run's compute. It is
  scheduled on the ground-truth arms only, so perturbation-family statements on
  the *other* arms do still rest on GNNExplainer alone, which is the part of
  the caveat that survives.)
- **ShapeGGen (GraphXAI): installable, but a task-level mismatch.** It also was
  not blocked by `torch_sparse`. GraphXAI's `setup.py` packages only the
  top-level module, so a wheel install is broken; from a source checkout (plus
  `ipdb`) `ShapeGGen` builds fine. It stays unintegrated for a real reason:
  ShapeGGen is **node** classification on one large graph, while every MolSanity
  axis is defined per molecule at the **graph** level. Integrating it means
  extending the audit to node-level tasks, not fixing a dependency.
- **BA-2Motifs node labels: recovered, but postdates the committed run.** PyG's
  `BA2MotifDataset` exposes no per-node field, so the extractor read nothing and
  both cells landed in the no-GT block. The labels are recoverable from the
  release's node ordering (motif appended after the BA base); that is now
  implemented, structurally verified (induced subgraph must be a house or a
  five-cycle, else refused), and cross-checked against PyG's `ExplainerDataset`.
  The committed numbers predate it.
- **PGExplainer is classification-only.** Its parametric mask-MLP is trained
  against class logits, so the current wrapper does not support graph-regression;
  regression cells use the gradient family + GNNExplainer (the perturbation-based
  attributor that does support regression). Regression PGExplainer is future work.

## Tier-2 classification under reduced-budget scaffold split

- **Degenerate models on imbalanced classification (BBBP, BACE).** Under the
  reduced `matrix.yaml` budget (30 epochs, hidden 32), Bemis–Murcko scaffold
  splits on the class-imbalanced BBBP/BACE produce near-single-class test folds,
  and the model collapses to a majority-class predictor (test accuracy ≈ 1.0 but
  ROC-AUC undefined). The audit still *runs*, but attributions of a constant
  predictor are not scientifically meaningful, so these cells are **not featured**
  (one BBBP·GINE cell is retained as a documented example). Meaningful Tier-2
  classification needs the overnight `full.yaml` budget **and** a class-aware
  scaffold split — tracked in `TASKS.md`. The meaningful Tier-2 results at this
  budget are the **regression** tasks (ESOL/FreeSolv/Lipophilicity), where models
  reach honest R² (e.g. ESOL ≈ 0.67–0.69 across backbones).

## Practical utility

- **The audit does not propose a replacement selection method.** It shows that
  faithfulness metrics fail to pick the ground-truth-best attributor under
  shift, and does not offer a metric that succeeds. That is deliberate: on this
  evidence no available signal does, and inventing one would invite the same
  criticism one level up.
- **What it offers instead is abstention.** `audit/abstention.py` reframes the
  question from *which explanation to choose* to *when to trust any of them*,
  as a coverage-reliability curve over signals available at inference time.
  `ABSTENTION.md` reports a recommended operating point, or states plainly that
  no signal buys reliability. **The transfer assumption is the weak point**: the
  curves are computed where ground truth exists, and applying the rule to a real
  molecular dataset assumes the relationship carries over to cells where
  correctness cannot be measured. This paper's own central finding is that such
  transfer fails across splits, so the assumption is stated rather than relied
  on silently.

## Statistics

- **Multiplicity is now controlled.** Selection tests carry Benjamini-Hochberg
  adjusted q-values over the family of 12 tests; attributor contrasts carry them
  over the family within each cell block. Every headline mismatch on the MUTAG
  and SynthMotifs scaffold-shift arms survives at q < 0.001, so those are
  false-discovery-rate controlled findings rather than descriptive numbers. The
  adjustment is pinned against `scipy.stats.false_discovery_control` in
  `tests/test_multiplicity.py`, including a test that fails if a future run
  weakens the headline contrast.
- **What the adjustment does not fix is power.** At n = 20 molecules per
  ground-truth arm, a contrast that fails to reach significance is weak evidence
  of no difference, not evidence of none. Raising n on the ground-truth arms is
  the outstanding statistical work.

## Methods

- **The regression occlusion metric was mis-specified in the committed run.**
  It clipped the attribution at zero (keeping only atoms that push the
  prediction *up*) while leaving the occlusion effect signed, so a motif that
  drives the prediction strongly down scored as unimportant on one side and
  dominant on the other. That alone is enough to produce the systematic
  negative rho across the regression cells, and it is why the unbounded
  output-space Fidelity+ values run far outside the [-1,1] a probability-space
  fidelity occupies. Corrected in `audit/occlusion.py`: regression ranks by
  magnitude on both sides, the GraphFramEx characterisation score is reported
  as undefined rather than clipping a sigma-space shift into [0,1], and a
  bounded `fidelity_ratio` gives the share of the total occlusion effect
  carried by the salient atoms. The classification path is untouched (pinned by
  a test). **The committed regression faithfulness numbers predate the fix and
  are excluded from every faithfulness claim** until the next sweep.
- **Occlusion is an off-manifold counterfactual — now measured, not just
  stated.** Zeroing node features takes the graph off the data manifold, so a
  motif whose removal barely moves the output may be redundant rather than
  unimportant. Each record now also carries `occ_spearman_imputed`, the same
  statistic with removed nodes set to the training-split mean feature vector
  instead of zero, which keeps a removed node looking like a plausible but
  uninformative one. The two agreeing bounds the artefact; the two disagreeing
  localises it. The baseline is computed on the training split only, so it
  carries no information from the audited molecules.
- ~~The first slice audits a single attributor (Integrated Gradients).~~ Stale:
  the committed sweep audits 7 attributors. What survives is the reading rule:
  absence of a cell in RESULTS.md means it has not been validated, not that it
  failed.

## Added 2026-12-14 (JCIM revision)

- **The sweep is a cross, not a grid.** It audits 186 of the 1260 cells of the
  full (dataset × backbone × attributor × split) product, and 94 of 350 on the
  ground-truth arms. GINE is the only backbone audited with all 7 attributors
  and Integrated Gradients the only attributor audited on all 5 backbones, and
  10 of 18 datasets carry a single backbone. So every attributor comparison is
  made at one backbone and every backbone comparison at one attributor: no
  decomposition of reliability over the two factors is identifiable from this
  sweep at any cell count. The run ledger reporting a clean sweep says every
  *planned* cell completed; it says nothing about which cells were planned, and
  the manuscript previously conflated the two. Generated as
  `paper/generated/tab_coverage.tex`.
- **The central null was metric-selective.** "No pooled figure survives
  leave-one-arm-out" was read off one occlusion operator. Recomputed on the
  same 47 cells, Fidelity+ under scaffold shift gives +0.450 (p=0.0015) and the
  GraphFramEx characterisation score +0.375 (p=0.0095), both surviving all five
  leave-one-arm-out refits. The two occlusion baselines disagree in *sign* in
  distribution (+0.222 against −0.287). The universal claim is withdrawn; what
  stands is that the verdict depends on an unreported metric choice. Generated
  as `tab_sensitivity.tex`.
- **The regime contrast is largely composition.** The pooled 0.769 → 0.681 drop
  in localisation on confident errors has a within-cell median of −0.009 over 49
  cells, reversed in 18 of them, p=0.056 — about 90% of the pooled gap is
  between-cell. Reported as composition in both the abstract and the body.
- **The homogeneity test cannot be read as agreement.** Simulated at this
  design's dimensions (5 arms, 9.4 cells per arm), Cochran's Q has power
  0.12–0.34 to detect between-arm variance. The prediction interval for an arm
  the study has not audited runs from −0.917 to +0.924.
- **The crossed design is two datasets, one split, two seeds each, and the two
  disagree.** On MUTAG the attributor ranking inverts between backbones
  (ρ = −0.400, −0.900 over the five unaffected attributors); on MolMotifHard,
  same design, it is preserved (ρ = +0.900, +0.700, same best attributor on
  both backbones at both seeds). So transport failure is a property of the
  arm, not a general law, and four comparisons cannot say how often it happens
  or predict which arms it happens on. Nothing in the design holds label,
  molecules, attributor separability and predictive fit constant while
  architecture varies, so the contrast is descriptive and not an architectural
  cause. Two seeds cannot estimate their own spread, and **none of the four
  comparisons reaches p<0.05 under an exact permutation test**. The p-values
  were previously taken from scipy's t-approximation, which at n = 6 is
  anticonservative: it put the two strongest six-attributor coefficients at
  0.042, where enumerating all 720 rank permutations puts them at 0.058. At
  the reported n = 5 **only** a perfect |ρ| = 1.000 can reach p<0.05 (the
  120-permutation null has no two-sided p between 0.0167 and 0.0833), so the
  design cannot certify a transport coefficient at all and the coefficients are
  reported as effect sizes. Note that excluding GraphMask moved MUTAG seed 1
  from −0.829 to −0.900 while its p rose from 0.058 to 0.083: the larger
  coefficient is a coarser lattice, not stronger evidence. The arms are
  reported side by side and deliberately not pooled: a rate computed from two
  arms has no sampling interpretation.
  Note also that the two arms differ in how comparable the backbones are: on
  MUTAG test AUC is 0.929–0.947 for both, while on MolMotifHard GINE reaches
  0.990–0.997 against GPS at 0.918–0.953, so the preserved ranking there is
  measured across a wider gap in predictive quality.
- **GraphMask's records were computed against a perturbed predictor, so it is
  excluded from every reported crossed coefficient.**
  PyTorch Geometric's explainers instrument the model to inject edge masks
  (an `explain` flag on every message-passing module) and `GraphMaskExplainer`
  never removes it. The model is left altered: identical eval-mode forward
  passes on the same frozen weights return different logits after an
  attribution than before. Since the explained class defaults to the predicted
  class, every molecule after the first in a GraphMask cell was explained with
  respect to a prediction from a perturbed network. Measured consequence: in
  every cell of the crossed design the five other attributors agree on an
  identical prediction vector, GraphMask disagrees in 6 of 8 (backbone, seed)
  combinations, and on MolMotifHard/GINE it records 0.53 and 0.55 accuracy
  where the other five record 1.00 on the same weights. Fixed by a guard that
  snapshots and restores training mode and per-module masking state, with a
  regression test per attributor that fails on the unguarded code. The
  committed GraphMask cells are left as computed but are no longer reported as
  a result anywhere: every coefficient in the abstract, the tables, the figures
  and the body is over the five unaffected attributors (MUTAG −0.400/−0.900
  against MolMotifHard +0.900/+0.700). The superseded six-attributor transport
  coefficients appear in grey beneath each ρ row of the crossed table and once
  in the text under a heading that says what they are; the superseded
  within-backbone coupling appears once beside its replacement. They are shown
  so that the size of the exclusion is checkable, and reported nowhere as a
  result. The revalidation has now landed for two of the three arms; see the
  next entry for what it found.
- **The revalidation is in, and the adversarial GraphMask case does not
  survive it.** All 8 GraphMask cells on the `crossed` (MUTAG) and
  `crossed_hard` (MolMotifHard) arms were recomputed against the frozen
  predictor — same checkpoints, same molecules, same seeds, the guard the only
  change — and landed under `results/artifacts/gm_revalidation/`, which the
  crossed-arm glob deliberately does not match so a revalidation is never
  counted as another arm. The defect is repaired: GraphMask's recorded
  predictions differ from the five-attributor consensus in 6 of 8 comparable
  cells as committed and 0 of 8 after. The cost is the adversarial case. On
  MUTAG GraphMask led the design on occlusion ρ in 4 of 4 cells before and 0 of
  4 after, falling to rank 3–5 of 6, with its cell-mean occlusion ρ down in
  every cell by 0.119–0.545. Its correctness is almost untouched (cell-mean
  AUROC_GT moves by at most 0.011 and stays below chance in all 4 cells, the
  highest 0.268), so the attributor that optimises faithfulness is still
  anti-aligned with the rationale — it is simply not the most faithful
  attributor in the design. The body now withdraws the strong form of the case
  rather than restating it conditionally.
- **The prediction-consensus test is a lower bound on that defect, not a
  certificate.** It compares predicted classes, so it is blind by construction
  to a cell whose classes never moved — and 2 of the 8 cells carried a wrong
  faithfulness score with their predictions unchanged. On MUTAG the attribution
  itself changed in 0–14 of 40 molecules per cell, in exactly the molecules
  whose explained class changed, while the occlusion measurement changed in
  24–36; in 2 of those 4 cells the explanation is bit-identical before and
  after and only its faithfulness score moved. Pooled over both arms the
  attribution moved more widely (up to 39 of 40 molecules against at most 19
  class changes), so that clean correspondence is a property of the MUTAG arm
  and is reported as one.
- **Two design-level figures are unchanged by the revalidation, and one
  moves.** The six-attributor transport coefficients are identical before and
  after on both arms (−0.429/−0.829 on MUTAG, +0.829/+0.771 on MolMotifHard),
  because a rank correlation across attributors sees only GraphMask's position
  in the *correctness* ordering, which did not change. The six-attributor
  within-backbone coupling does move, to +0.126 on GINE and −0.622 on GPS at
  n=12. The GPS figure crosses p<0.05 on scipy's approximation (p=0.031) and is
  not reported as significant: n=12 is past exact enumeration, the section
  already declines to trust that approximation at this size, and the quantity
  it is computed over is the one the recomputation moved most. The
  five-attributor primary analysis is untouched by construction, which is the
  reason it is the primary.
- **The third crossed arm (`crossed_mm`, MolMotif) has not been revalidated.**
  Its GraphMask cells ran under the guard, so they are not affected by the
  defect, but no before/after comparison exists for them. Its table caption
  says so rather than inheriting the other two arms' result.
- **The replication arm is near ceiling on GINE, so its "same best attributor"
  is a tie-break.** 4 of the 5 attributors the coefficient is computed over are
  not separated on MolMotifHard/GINE by two standard errors of their difference
  (spanning 0.016 in all), and the nominal winner is not even the same at the
  two seeds within that backbone. The +0.900/+0.700 agreement is carried by the
  coarse gradient-family vs perturbation-family split, which both backbones
  reproduce; it is not evidence that the finer within-family ordering
  transports. On MUTAG the corresponding count is 1 of 5, so the inversion
  there is between attributors the measurement does separate. The replication is therefore good enough to
  withdraw the general claim ("a ranking need not invert") but weaker evidence
  for preservation than MUTAG is for inversion.
- **The signed ground truth is one arm, and a synthetic label.** Direction is
  now measurable (CrippenLogP: 600 real BBBP molecules relabelled with Crippen
  logP, per-atom contributions additive to <1e-6), and the answer is negative
  — 15 of 16 scored cells sit at or below their own chance baseline. But it is
  one dataset, one backbone (GINE), 20 molecules audited per cell, and the
  label is a sum of atom-type increments rather than a measured property. It
  establishes that direction *can* fail this way, not how often it does, and a
  positive result on so additive a target would have meant much less than this
  negative one does. Every other ground truth here is still a 0/1 location
  mask with nothing to say about sign.
- **One attributor cannot be scored for direction at all.** GNNExplainer
  returns a magnitude-only mask. It is recorded as unscorable rather than
  entered as zero, but that means the direction comparison covers 4 of the 5
  attributors in the arm.
- **GraphMask required a documented deviation from upstream.** PyTorch
  Geometric's inference readout binarises each gate against the midpoint of its
  own clamped range with a strict `>`; since GraphMask's objective closes gates,
  every edge clamped to 0 and the returned mask was identically zero — on both
  backbones, both seeds and at 40/150/400 epochs. We read the gate probability
  σ(z+2) directly instead, leaving the training path untouched. The mask is a
  retention probability rather than a keep/drop decision. Without this the
  attribution was uniform, which scored tie-corrected chance on every molecule
  and resembled the paper's own headline claim.
- **The single-signed share was detected from the score, and the recount
  confirms it exactly.** `single_sign_share` inferred single-signedness from a
  map landing on its constant-sign baseline (or the complement), which is
  sufficient but not exclusive: a mixed-sign map whose agreeing atoms carry
  exactly the majority contribution mass ties the same baseline. The published
  5–56% was therefore stated as an upper bound. Counting the positive and
  negative attributions directly on the same 80 molecules per attributor
  (`molsanity.benchmark.sign_recount`, artifact
  `results/artifacts/crippen/sign_recount.json`) gives 44, 45, 4 and 44
  single-signed maps for IntegratedGradients, GuidedBackprop, Input×Gradient
  and Deconvolution, against 44, 45, 4 and 44 detected — agreement in all four,
  with no mixed-sign map tying its baseline anywhere in the arm. The hedge is
  withdrawn and the figures stand as counts.
  The recount does find one case the detector cannot see, and it is an
  *under*count rather than the overcount the detection logic invites: 4
  GuidedBackprop maps are entirely zero on every scored atom, so they carry no
  sign and tie no baseline, and folding them in raises that attributor's share
  of maps with no sign structure of any kind from 56% to 61%. The three other
  attributors produce no all-zero maps.
- **A meta-test was flaky under CPU contention (found 2026-12-14, test only).**
  `test_the_equality_test_can_actually_fail` guards the serial/parallel
  equality test by checking that an order-dependent attributor *is* caught.
  The pool dispatches with `chunksize=1`, so on a loaded machine one worker can
  win every task, see the same 1..n call sequence the serial path sees, and
  return byte-identical results — making the canary look order-insensitive and
  failing the meta-test. No product code is affected and the equality test
  itself never failed. The canary now keys on the process identity as well as
  the call count, so any execution leaving the parent is detected whatever the
  work distribution turns out to be.

## Coherence pass 2026-12-14 (corrections found by an internal editorial read)

The corrections above were each written into one section and not propagated.
A full read of the abstract and body against them found, and this revision
fixed:

- **The near-ceiling hedge on the replication arm existed in one paragraph
  only.** Six other statements of the finding — the abstract, the
  contributions bullet, the introduction, the related-work comparison, the
  conclusion and the generated table caption — asserted preservation flatly.
  All now carry the tie-cluster count, and the caption no longer says "the
  best attributor is the same at every seed" (which reads as the winner being
  stable, when within GINE it differs between seeds); it says the best
  attributor agrees *across backbones* at each seed.
- **"Every claim in §crossed holds over the five unaffected attributors
  alone" was false** for the within-backbone faithfulness–correctness
  coupling, which was computed over all six and had no five-attributor
  version anywhere. It is now emitted (GINE +0.152, GPS −0.588, n=10 each,
  signs unchanged) and quoted, and the overclaim is deleted.
- **The adversarial GraphMask case was stated as a result and flagged
  afterwards.** The flag now precedes it and the case is stated
  conditionally, because the argument's force comes from GraphMask's
  *objective* being faithfulness — no unaffected attributor can carry it, and
  the suspect quantity is the one it rests on.
- **The extent of the GraphMask defect is now measured, not asserted.**
  `prediction_consensus` / `suspect_disagreement` in
  `molsanity.benchmark.crossed`: the unaffected attributors record exactly one
  prediction vector per cell across every committed crossed arm, and
  GraphMask's differs in 6 of 12 comparable cells across the three arms (6 of
  the 8 on the two arms that predate the guard; 0 of 4 on the arm that ran
  under it). Previously the body said "the other five agree in every cell;
  GraphMask does not", which overstates it — GraphMask agrees in six.
- **Every crossed table now says what its GraphMask column is**, and how much
  of the top of the ordering the measurement separates. The caption is
  derived per arm: the two arms that predate the guard say so and print their
  own measured before/after deltas; the arm that ran under the guard says it
  is excluded for comparability with those arms and not because it is
  suspect. Until 2026-12-14 the "predates the guard, computed against a
  perturbed predictor" sentence was emitted for every arm with a GraphMask
  column, which said of the clean arm exactly what the body says is false of
  it.
- **Figure 4(b) named no dataset.** It plots the inverting arm alone, with
  GraphMask, under a caption that read as the general claim the section
  retracts. It now names the arm, says the other arm preserves the ranking,
  and flags the GraphMask point.
- **The abstract and the contributions bullet stated the
  localisation–direction null as established** ("localisation does not predict
  it", with a p-value) where the body says in terms that it does not treat it
  as established. Both now say no relationship was detectable on too few
  points to exclude one.
- **"The crossed design puts the backbone term beyond doubt"** (discussion)
  contradicted the same section's exact-permutation result. Rewritten to "is
  not negligible", with the absence of significance stated.
- **The introduction kept "close to the reverse of the right choice"**, the
  wording of a branch the replication arm made dead.
- **"Every attributor comparison in this paper is made at one backbone"**
  (coverage discussion) was contradicted six lines later by §crossed. Scoped
  to the main sweep.
- **Two stale entries in this file** claimed no SubgraphX rows exist in the
  committed results (there are 15, and SubgraphX is 55% of the run's compute)
  and that molecular ground truth is still the MUTAG proxy only (three
  exactly-labelled molecular arms now exist). Both corrected in place rather
  than deleted.
- The replication arm's backbones are **less** comparable than the primary
  arm's (GINE 0.990–0.997 against GPS 0.918–0.953, where MUTAG's two sit
  within 0.018), which the body did not say where it mattered. Added, with
  generated macros.

## Reviewer pass on the sign recount 2026-12-14

An adversarial read of the recount passage against the artifacts found three
statements wrong or overstated. All quoted numbers survived; the mechanism did
not.

- **"Weighted agreement is undefined on an all-zero map" was false.** It is
  `0.0`. `attribution_direction_scores` returns NaN only when the weight sum is
  zero, and the weights are `|gt|` over atoms with `gt != 0`, so the sum is
  always positive. The decisive evidence is the detector's own denominator:
  `single_sign_share` reports n = 80 for GuidedBackprop, the same as the
  recount. Had those four maps been undefined, its NaN guard would have dropped
  them and n would read 76. The detector scored them and simply did not flag
  them. The manuscript now gives the true mechanism.
- **"So it is never flagged" was presented as structural and is contingent.**
  On a molecule whose contribution mass is entirely of one sign the baseline is
  1, its complement is 0, and an all-zero map ties the complement exactly — so
  it *is* flagged. No audited molecule reaches that: the largest weighted
  chance in the arm is 0.975, one of the four all-zero maps itself. The claim
  is now stated as a fact about these molecules.
- **"80 audited molecules per attributor" counts maps, not molecules.** There
  are 80 maps over 56 distinct molecules: the scaffold split here carries no
  label and no seed, so its two seeds audit the identical 20 molecules, and the
  random cells overlap by 4 more. Stated as maps, with both counts given.
- **The comparison is stronger than it was stated to be, and is now stated that
  way.** A pooled per-attributor delta can hide equal numbers of false
  positives and false negatives, and both directions are reachable. Resolved
  cell by cell the agreement is exact in 16 of 16 cells.
- **The conclusion is tolerance-dependent, which the passage now says.** The
  nearest unflagged map misses its baseline by 6.7e-5, three orders of
  magnitude above the 1e-9 equality tolerance. It was also genuinely at risk:
  on most audited molecules some mixed-sign subset of atoms sums to the
  baseline mass exactly.
- **Two definitions of "single-signed" had entered the repository.**
  `attr_single_signed` (schema 5) used `or`, so it was True for an all-zero
  map, while `summarise_sign_counts` puts all-zero in its own branch. No
  committed record carries the field and nothing read it, so nothing published
  was affected — but a regeneration summarised through that flag would have
  reported 61% where the paper says 56%. Fixed (`attr_all_zero` added,
  `attr_single_signed` narrowed to exactly one sign), schema bumped to 6, and a
  test now pins the flag against the summariser's three branches.
- **Provenance was thin.** The artifact recorded no checkpoint root, no
  checkpoint hashes, no git revision, no seeds and no numpy/scipy/RDKit/Captum
  versions, and `min_scored` was hard-coded in the provenance block rather than
  threaded from the run. All now recorded. Note that the audited checkpoints
  for this arm live outside the repository, so the hashes are what makes "from
  the arm's own checkpoints" checkable at all.
- **Fixed 2026-12-14:** `recount()` now reads the dataset, backbone and split
  list from `cfg["cells"]`, `cfg["split"]["kind"]` and `cfg["extra_splits"]`,
  keys each cell by `attributor|backbone|split|seed`, and hashes the
  checkpoints of every dataset the config names. `summarise_sign_counts`
  aggregates on the first field, so a three-field key from an earlier run
  still reads correctly. A config with no matching cell now raises instead of
  returning an empty result that summarises to "no disagreement".
- **Still not fixed:** per-attributor `max_eval_molecules` overrides are not
  honoured, and `single_sign_share` pools across backbones within an arm. On
  both committed arms the populations coincide exactly. The consequence is
  guarded rather than removed: `compare_with_detector` reports
  `populations_match` and the figure generator asserts it before emitting any
  macro, now for both arms.

## The single-sign share is a per-backbone figure 2026-12-14

- **The 55–56% single-sign share does not survive a change of backbone, and is
  no longer reported as if it did.** The recount was run on the GPS Crippen arm
  (`results/artifacts/crippen_gps/sign_recount.json`, 80 maps per attributor,
  the arm's own cached checkpoints hashed in its provenance block). Per
  attributor, GINE against GPS: Deconvolution 55.0% → 18.8%, GuidedBackprop
  56.2% → 2.5%, InputXGradient 5.0% → 1.2%, IntegratedGradients 55.0% → 50.0%.
  Three of the four shares more than halve and the leading attributor is not
  the same one. The body now reports the share per backbone and says
  explicitly that the section's argument does not need it to be a property of
  the attributors — an attribution with no sign structure cannot express a
  per-atom direction however many of them there are.
- **The detector has now been checked on an arm it was not designed on.** On
  GPS the detected and counted single-sign figures agree for 4 of 4
  attributors over matched populations (80 maps each), largest excess 0,
  largest shortfall 0. This is what stops the GINE agreement from being an
  artefact of the arm the check was built on. It is still only two arms, one
  dataset and one split pair.

## Five-attributor rebase 2026-12-14

- **The crossed analysis was re-based on the five unaffected attributors
  everywhere, not only in the tables.** The tables already flagged GraphMask as
  provisional, but the abstract, the introduction, the contributions, the
  related-work comparison, the conclusion, Figure 4(b)'s ρ annotations and the
  text prepared for the submission form still quoted the six-attributor
  coefficients (−0.429/−0.829 on MUTAG, 0.829/0.771 on MolMotifHard). They now
  quote −0.400/−0.900 and 0.900/0.700 over five attributors, the n and the
  exact-permutation critical value are n=5 and |ρ|=1.000 throughout, and the
  pooled replication counts use new `crossAllFiveN*` macros. Figure 4(b) draws
  GraphMask's points hollow and excludes them from the annotated coefficient.
- **The abstract called the two backbones "equally accurate", which was true of
  one arm only.** On MUTAG the two sit within 0.018 test AUC; on MolMotifHard
  GINE reaches 0.990–0.997 against GPS at 0.918–0.953. The parity claim is
  replaced by the measured spread on each arm, and the body paragraph that made
  it is scoped to the primary arm explicitly.
- **The transport result is now stated descriptively.** Two benchmarks give
  opposite answers under an identical design, so an attributor ranking is not a
  property of the attributor alone and cannot be read off a single backbone.
  Nothing in the design shows the architecture *caused* either outcome: the
  arms differ in label, in molecules, in how separable the attributors are and
  in how closely each backbone fits, and with 2 arms and 2 seeds none of those
  can be held fixed while architecture varies. Earlier wording let "reliability
  need not transport across architecture" read as a causal claim.

## Second backbone on the signed arm 2026-12-14

- **The two CrippenLogP arms are not independent.** `crippen` (GINE) and
  `crippen_gps` (GPS) audit the same molecules on the same two splits with the
  same seeds, so their 16 + 16 scored cells are two measurements of one
  dataset. They are reported side by side and never pooled; a pooled count of
  "32 cells" would count each molecule twice. What the second backbone rules
  out is the explanation that the sign failure is a GINE artefact, not the
  question of how often it happens.
- **The GPS arm's fit is comparable but not identical.** R² spans 0.499–0.820
  over its 4 fits against 0.621–0.815 on GINE, so its worst configuration fits
  the label less well than GINE's worst, and its mean R² is 0.648 against
  0.725. The direction conclusion does not turn on that: the GPS arm's *best*
  cell is −0.036, i.e. still below its own constant-sign baseline, and its
  best-fitting cells are not the ones with the least negative edge. That is
  the absence of the coincidence a fitting-failure account needs, not a clean
  test of one: R² is confounded with the split within each arm (both scaffold
  fits sit below both random fits), so fit quality and split cannot be
  separated here. The body now says all of this; it used to say only "fit the
  label comparably".
- **"The failure deepens" is an aggregate statement.** Paired cell by cell, 12
  of the 16 pairs are worse on the transformer and 4 are better. The deepening
  is carried by GuidedBackprop and Deconvolution, whose near-zero GINE cells
  collapse; Integrated Gradients improves slightly from an already strongly
  negative position.
- **Whether localisation forecasts direction differs between the two
  backbones, and the paper reports both.** Pooled within a backbone, the rank
  correlation between ground-truth AUROC and the edge is +0.012 (p=0.966) on
  GINE and +0.485 (p=0.057) on GPS, over 16 dependent cells each. Neither
  reaches p<0.05 and neither can be called a result, but an earlier draft
  reported the GINE null unscoped while using the GPS arm to rule out a GINE
  artefact in the sign result — using a backbone for the conclusion it supports
  and omitting it from the one it does not. Both are now stated in the
  contributions and the body — and, from 2026-12-14, in the abstract too,
  which an earlier claim here said had been fixed when it had not been
  touched.
- **The within-backbone coupling p-values are now exact.** They came from
  scipy's t-approximation at n=10 and n=12 while the crossed tables disavowed
  that approximation for their n=5 coefficients. The exact permutation null is
  now computed up to n=10 (10! = 3.6M, binned on the integer sum of squared
  rank differences rather than on Fractions, which is what made n>8
  unaffordable before): GINE p=0.682 and GPS p=0.081, against 0.676 and 0.074
  asymptotic. The six-attributor n=12 version is past what can be enumerated.
  Its approximate p-values are printed where the body discusses the
  recomputation — two of the four cross 0.05 — and are explicitly not
  reported as significant, on the stated grounds that no exact null exists
  at that n to check them against. Printing them is deliberate: the
  paragraph is about selective reporting.
- **Correctness on the replication arms is a within-positive-class statistic.**
  The 20 of 40 molecules per cell that carry no ground-truth AUROC are exactly
  the negative-label ones, which the captions now say (measured per arm, not
  assumed: on MUTAG both labels carry an AUROC).
- **4 directional attributors, not 5.** GNNExplainer reports no sign and is
  carried on both arms as the no-direction control, so it contributes to the
  localisation comparison and to neither edge count.

## Third crossed arm 2026-12-14

- **A third crossed arm shows the outcome is not reliably a property of the
  arm either.** MolMotif, 24 cells, same two backbones, same attributors, same
  split, same two seeds, run under the frozen-predictor guard (so its
  GraphMask cells are not affected by the defect). Over the five unaffected
  attributors the transport coefficient is +0.600 (p=0.350) at seed 0 and
  −0.359 (p=0.633) at seed 1: **the two seeds disagree about the sign**.
  (That second p-value read 0.517 until the tie in its ranks was respected;
  see the entry below.)
  Nothing distinguishes the two runs but the seed; the two backbones fit this
  arm as closely as MUTAG's do (test AUC 1.000 on GINE against 0.984–0.992 on
  GPS, a spread of 0.016). With two arms it was natural to call transport
  failure a property of the arm, and the manuscript said so. That wording is
  withdrawn: across 3 arms and 6 comparisons the split is 3 inverting to 2
  same-best, and nothing we measure predicts which.
- **The third arm is near ceiling on correctness, which is the likeliest
  reading of the seed flip.** 3 of the 5 attributors on MolMotif/GINE are
  within two standard errors of each other (GINE sits at 0.988–0.996 ground-
  truth AUROC at seed 0), so the ordering is a tie-break at both seeds, and a
  tie-break is exactly what a seed can flip. We report it as a limit on what a
  ranking can carry rather than as a third substantive answer.
- **`reps[0]` silently re-pointed every `\crossRep*` macro.** The replication
  macros were keyed to the first non-primary dataset in dict order; the moment
  the third arm landed, that became MolMotif while the prose still described
  MolMotifHard. `CROSSED_REPLICATION` is now pinned, further arms get their own
  macro family (`crossThird*`), and the pooled counts (`crossAllN*`,
  `crossAllFiveN*`) are built from every arm on disk rather than from the
  primary plus one. The generated tables are emitted in the same order as the
  macros, so "the second arm" in the text and the second table agree.

## The exact permutation tests were exact against the wrong null 2026-12-14

- **A tie in the ranks made the "exact" p-values wrong, and not reliably in
  the safe direction.** `exact_spearman_p` enumerated the null for two
  *tie-free* rankings. On MolMotif at seed 1 two attributors sit on an
  identical cell-mean ground-truth AUROC (0.99921875), so the observed rho is
  computed from tied average ranks while the null was not — and the captions
  advertise these as exact permutation tests. `exact_spearman_p_from_values`
  now builds the null from the observed rank vectors: tie-free input takes the
  cached tie-free route and is byte-identical to before (checked against 36
  random comparisons at n=5,6,8), tied input enumerates all n! pairings of the
  two fixed rank vectors. One comparison in the whole design is affected. Its
  five-attributor p moves **0.517 → 0.633** and its six-attributor p **0.658 →
  0.672**; `tie_audit` reports both readings and the body quotes them.
- **The correction has no guaranteed direction, and the first version of this
  note claimed it did.** Tied ranks shrink the reachable range of rho, which
  suggests the tie-free tail must over-count. It does not: the reachable
  values also thin out, so an observed coefficient can land further into a
  shorter tail. Both directions occur at n=5 and `tests/test_crossed_design.py`
  pins one of each. The manuscript quotes the measured move for its own
  comparison instead of asserting a direction.
- **The resolution limit we quote is a tie-free statement.** At n=5 and n=6
  the smallest coefficient that can reach p<0.05 is a perfect |rho|, which a
  tied comparison cannot attain at all. The body says so where a tie is
  present; `exact_spearman_critical` still returns the tie-free threshold,
  which is the right statement about the *design* and the wrong one about that
  one comparison.
- **Nothing in the paper's conclusions moves.** Neither reading of the
  affected comparison is near 0.05, and it is not a comparison any claim rests
  on. This is recorded because a caption that says "exact" has to be exact
  about which null it enumerated, not because a result changed.

## Build honesty 2026-12-14

- **The submission archive claimed to be checked under two engines when only
  one was installed.** `make_additional_files.py` hard-coded `xelatex` for
  Additional file 1 and looped over both engines for the flat archive; on a
  machine without XeTeX the first raised `FileNotFoundError` mid-run, leaving
  the staged tree half-written and two supplementary tests failing against an
  archive that had never been generated. Additional file 1 now carries the
  same `iftex` branch as `main.tex`, the builder compiles under whichever
  engines are installed, and it **prints the name of any engine it could not
  check**. SUBMISSION.md no longer says both engines were exercised: the
  shipped archive is verified under pdfLaTeX (46 pages, matching the main
  build) and XeLaTeX is stated as untested on this machine.

## A third seed on the primary crossed arm 2026-12-14

- **The MUTAG inversion is 2 of 3 seeds, not 2 of 2, and this weakens the
  arm's headline.** The crossed design was run a third time on MUTAG with a
  config byte-identical to the committed arm's apart from `seed: 2`
  (`results/artifacts/crossed/config_seed2.yaml`; the diff was checked, not
  assumed). Over the five unaffected attributors the transport coefficient is
  **+0.300 (p=0.683)** with the **same best attributor on both backbones** —
  against −0.400 and −0.900 at seeds 0 and 1. Nothing differed but the seed.
  The earlier wording, "negative at both seeds", read as a property of MUTAG
  and is withdrawn: the arm inverts at 2 of 3 seeds and we report the count.
- **Two of three arms now sign-split across seeds, the primary among them.**
  MolMotif was described as the one arm whose seeds disagree; MUTAG has joined
  it. Pooled over the three arms and seven comparisons the split is 3
  inverting to 3 same-best, with one comparison neither. Whether an attributor
  ranking transports is therefore not reliably a property of the attributor,
  the backbone, the benchmark **or the seed**, and nothing we measure predicts
  it.
- **The primary arm's five-attributor coupling lost its exact null and its
  opposite sign.** At three seeds the coupling is computed over n=15 cells per
  backbone, past the n=10 ceiling this work enumerates, so those p-values are
  now the t-approximation and are labelled as such. GPS reads p=0.037, which
  crosses 0.05, and **we do not call it significant**: the same approximation
  is demonstrably anticonservative on this design at n=6. The coefficients are
  also both negative now (−0.207 GINE, −0.543 GPS) where the first two seeds
  gave +0.152 and −0.588. The "opposite sign within one arm" argument for
  reliability being a property of the cell rested on that, and now rests on
  the arms disagreeing with each other instead; MolMotif still shows opposite
  signs (−0.073, +0.430).
- **GraphMask's seed-2 cell ran under the guard from the start, so the arm's
  GraphMask column mixes two regimes.** Seeds 0 and 1 predate the
  frozen-predictor guard and are superseded by the revalidation; seed 2 was
  run after it and agrees with the five-attributor prediction consensus in
  both cells (0 of 2) without any recomputation — a third, independent
  confirmation that the guard works, this time on a fresh run rather than a
  recomputation. The committed reading of the arm is therefore mixed and the
  overlaid reading is uniform, which is exactly what the before/after columns
  report. `revalidation()` now marks each cell `recomputed`, so a cell the
  overlay never touched cannot be counted as part of the repair.
- **Pooled consensus figures move with the arm.** Prediction disagreement is
  now 6 of 14 comparable cells across the three arms (2 of 6 on MUTAG, 4 of 4
  on MolMotifHard, 0 of 4 on MolMotif), repaired to 0 of 10 over the two arms
  the revalidation covers. The claim is unchanged: every disagreeing cell in
  the design is repaired.
- **Three seeds still cannot estimate their own spread.** This seed was added
  because two could not, and three barely can. We report the three
  coefficients and the counts, not a variance.
- **A seed landed without its report would have been invisible.**
  `predictive_quality` read only `RESULTS.md`, so the new seed had no test
  AUROC and its `\crossAuc...Stwo` macro was simply never emitted — a missing
  number, not an error. It now reads every `RESULTS*.md` in the arm root, and
  `tests/test_crossed_design.py` fails if any landed seed lacks an AUC.
- **Per-seed prose was a standing hazard and is now generated.** Sentences of
  the form "at seed A ... and at seed B ..." keep typesetting after a third
  seed lands while describing two thirds of the arm. Every such passage now
  uses a generated `...RhoList` / `...PList` macro and a count, so adding a
  seed changes the sentence instead of leaving it quietly incomplete.
