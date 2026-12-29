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

## A correct scaffold split still leaves most test molecules a near-analogue 2026-12-21

The correction above says a correct scaffold split "leaks none, by
construction". That is true of what it says — no test molecule shares a
Bemis-Murcko scaffold with a training molecule — and it is weaker than it
sounds. Not sharing a ring system is not the same as being unseen chemistry.

Measured on every real-molecule dataset in the study
(`results/SPLIT_RULES.md`, `scripts/split_rule_comparison.py`): under the
scaffold split, the share of test molecules whose nearest training neighbour
sits at ECFP4 Tanimoto >= 0.65 is **0.620 on OpenADMET-KSOL, 0.622 on
OpenADMET-LogD, 0.600 on OpenADMET-MLM, 0.639 on BACE and 0.299 on
Lipophilicity** — against 0.889, 0.884, 0.871, 0.873 and 0.539 for a random
split. The scaffold rule roughly halves the leakage on these datasets; it does
not remove it. On the three OpenADMET endpoints, which carry the paper's
matched-pair key and its flagship no-ground-truth axis, a clear majority of
test molecules have a close analogue in training.

What this does and does not do to the paper's claims:

- It does **not** invalidate the shift contrast. The random arm is measured on
  the same molecules and is substantially leakier on every dataset, so
  scaffold-vs-random remains a real contrast in degree.
- It **does** mean "scaffold shift" overstates what the regime is. The honest
  description is a partition with no shared ring systems and considerable
  residual similarity, and the degree of residual similarity differs by
  dataset by a factor of two.
- A near-neighbour is not proof of leakage, and its absence is not proof of
  none: two molecules below any similarity threshold can still share the
  substructure that drives the endpoint. That is the paper's own premise, and
  it cuts both ways here.

## The fingerprint-clustering split is an alternative, not an improvement 2026-12-21

`fingerprint_split` (Taylor-Butina on ECFP4, Tanimoto distance 0.35) was added
as the alternative grouping rule asked for in review. It must not be presented
as the harder regime, and the reason is a circularity worth stating plainly:
the rule clusters at ECFP4 Tanimoto 0.65 and the leakage measure counts
neighbours at ECFP4 Tanimoto 0.65, so it is scored on the quantity it
optimises. Under that measure it wins on **15 of 15** datasets. Under MACCS
keys at 0.85 — a different representation the clustering did not use — it wins
on **8 of 15**, which an exact two-sided sign test puts at p = 1.000. The clean
ECFP4 result is attributable to the shared kernel.

What survives: an alternative grouping rule that does not require a shared ring
system, measured, wired into the pipeline and available; its folds differ from
the scaffold rule's on every dataset here. **No audit cell has been run across
a fingerprint split**, so nothing is known about what attributions do under it.

Two further limits, both measured in `tests/test_fingerprint_split.py`:

- The 0.65 threshold is size-dependent. One para substituent on a
  25-heavy-atom series leaves similarity at ~0.77 and the series clusters; the
  same substitution on a 16-heavy-atom biaryl gives ~0.60 and it does not.
  Small-molecule datasets therefore cluster less than their chemistry suggests.
- Morgan radius-2 environments repeat along an unbranched chain, so n-alkanol
  homologues from C6 to C10 have *identical* fingerprints and cluster at any
  cutoff. There the Murcko rule, which gives each its own acyclic bucket, is
  the stricter of the two.

## The one validated label-free signal is validated on synthetic graphs only 2026-12-21

`fidelity_ratio` passed a pre-registered, powered out-of-sample test
(rho = +0.286, one-tailed p = 0.0008, n = 120, power 0.86;
`results/PREREGISTERED_TEST_synthetic.md`). Three limits on what that means,
all of them load-bearing:

1. **It is synthetic.** The arms are generated ShapeGGen graphs with planted
   house motifs, chosen precisely because the answer key is known by
   construction. Planted graph structure is not chemistry. Nothing in this
   result establishes that the association survives on a molecular benchmark,
   and the one real-molecule ground-truth set we pre-registered against
   (CrippenLogP) turned out to carry no recoverable answer key at all.
2. **It is weak.** rho = +0.286 is 8.2% of rank variance. It ranks arms; it
   cannot judge whether a particular molecule's rationale is now wrong. Any
   use of it as a per-molecule warning would be unsupported by this evidence.
3. **It is not shown to transport.** The attributor-transport analysis in this
   repository shows that which attributor ranks best does not carry across
   attributor families. This test used one fixed set of six attributors, and
   no claim is made about any other set.

The honest statement is therefore: on data where ground-truth localisation is
recoverable, a drop in occlusion fidelity under shift carries a weak but real
statistical association with the loss of that localisation. Whether that holds
on real molecules is open, and the matched-molecular-pair rationale dataset is
the test that would answer it.

Recorded also because the result is a positive one, and a positive result is
where the temptation to overstate lives.

## The matched-pair key is recoverable on two endpoints and inverted on a third 2026-12-21

`results/MMP_RECOVERABILITY.md`. On KSOL and LogD, attributors rank the
experimentally swapped atoms above the molecule's other atoms, clearly above a
same-size random fragment of the same molecule (median lifts +0.254 and
+0.088, control on chance). On **MLM CLint they do the opposite**: median AUROC
0.437 against a 0.501 control, median lift -0.063, 8 of 24 arms positive. The
key is built identically on all three endpoints, so this is a statement about
those models and attributors rather than about the measurements.

Three limits follow. The check covers **one backbone** (GINE), because that is
the only one the OpenADMET arm trained; nothing here says how other
architectures behave. **GNNExplainer inverts the key on every arm** --- 0 of 18
above chance, AUROC 0.099 to 0.500, median lift -0.183, negative on all three
endpoints. (The first version of this entry said its mask was identically zero
and that it ranked nothing. That was an artefact of the measuring script, which
passed no `task` to `build_attributor` and so ran the explainer in multiclass
mode against a one-output regression head; corrected 2026-12-21, with the
superseded numbers kept at `results/mmp_recoverability_precorrection.json`. No
pipeline cell was affected.) A fourth limit, found in the same correction:
**GuidedBackprop scores only 97 of 120 molecules per arm**, because its
attribution is constant across the atoms of roughly one molecule in five, so its
target is estimated from fewer pairs than the other attributors'. And
recoverability is **not** the
detector result: nothing here touches a shift split, `fidelity_ratio` or any
coefficient. It establishes only that a target exists and can be found, which
is what CrippenLogP lacked.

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
- **Null explanations are never scored (found 2026-12-19).** Every audit axis
  here scores a map against a rationale that exists. Nothing credits an
  attributor for correctly flagging *nothing* on a negative molecule, where no
  atom is more responsible than any other, and nothing penalises one for
  inventing a rationale there. B-XAIC (Proszewska et al., NeurIPS 2026) scores
  exactly that, by Tukey's 1.5xIQR outlier rule on the attribution values, and
  reports it as the axis other molecular benchmarks omit. This one does too.
  The omission is not fixable by re-reading the committed records, because the
  negative molecules were never scored at all, so it is stated rather than
  patched: a method could score well on every axis reported here and still
  hallucinate a rationale for every inactive molecule it sees.
- **The occlusion operator is inert on BA-2Motifs and ShapeGGen (found
  2026-12-19).** Occlusion zeroes node *features* and leaves `edge_index`
  intact, so it cannot remove topology. On BA-2Motifs, zeroing the features of
  20 of a graph's 25 nodes moves the predicted probability by 0.020 while the
  model classifies at 93.2% accuracy and is not saturated (confidence 0.697);
  mean total movement is 0.034 against 0.34–1.07 on the six benchmarks where
  the operator works, and ShapeGGen is lower still at 0.011. **Every
  occlusion-derived number on those two datasets is therefore uninterpretable,
  not merely noisy** — that includes `occ_spearman`, `occ_top1_agreement`,
  `fidelity_plus/minus` and `rationale_reliance`, which are reported for them
  in the matrix above without this caveat attached per row. The validity gate
  excludes them explicitly, and **Table 1 of the paper now marks every such
  value and bolds no winner among them** (`paper/figs/make_tables.py`, tested in
  `tests/test_occlusion_inertness.py`); the rest of the audit does not. A
  positive control runs with it: every molecular dataset responds by at least an
  order of magnitude more than the inert pair, so the defect is confined to the
  two synthetic topology benchmarks and does not touch the molecular results.
  Fixing it properly means an occlusion operator that can delete edges, which is
  a re-run.
  **The operator now exists, 2026-12-20, and the cause is confirmed.**
  `removal="delete"` in `molsanity/audit/occlusion.py` severs a removed node's
  incident edges as well as blanking its features. On ShapeGGen the same 30
  molecules and the same checkpoint move **0.0189 under zeroing and 0.0964
  under deleting, ×5.1** (`results/OCCLUSION_OPERATOR.md`), so what the
  operator was missing was topology. On the molecular datasets it moves
  predictions less as often as more (×0.6 to ×2.0, both directions), which is
  what makes it a repair rather than a second operator measuring a third thing.
  **Three things this does not yet do.** It does not make ShapeGGen's
  occlusion statistics interpretable: at 0.0964 it is still an order of
  magnitude below the molecular benchmarks at 0.8–2.0, and the residual gap is
  unexplained. It does not test BA-2Motifs, whose loader gets HTTP 403 in this
  environment — blocked, not inferred from ShapeGGen. And it moves no published
  number: `"zero"` is still the default, every committed record was computed
  with it, and a test pins that. Numbers under the deleting operator need a
  re-run of the matrix, which has not been done.
- **The headline audit numbers are computed ungated (measured 2026-12-19).**
  `scripts/validity_gate.py` shows that only 53.7% of the 5,031 audited
  (model, molecule) pairs on the six benchmarks where the instrument works have
  a ground-truth rationale the trained model
  actually relies on (`results/VALIDITY_GATE.md`). Every matrix number is averaged
  over passing and failing molecules alike, which is the convention in the
  literature this benchmarks against, and is what makes the comparison to prior
  work apples-to-apples. It also means a cell's `gt_auroc` is partly a statement
  about the model, not the attribution — and on MUTAG, where 48 of 555 molecules
  survive, it is mostly so. Gating lowers the mean selection cost from 0.295 to
  0.169 over 11 cells, but at p = 0.219 that is suggestive, not established; it
  is reported as a procedure, not a result. Fixing this properly means gating
  every axis and re-running the matrix, which is in `TASKS.md`, not done here.
- **Two attributor arms were audited against a different predictor and a
  different molecule sample (found 2026-12-19).** In `Benzene / GINE / random`
  the PGExplainer arm shares only 55 of its 200 molecules with the other six,
  and on those 55 it predicts a different class for 20; in
  `FluorideCarbonyl / GINE / random` the SubgraphX arm does the same (1 class
  difference). The other six arms of each family agree with each other exactly,
  so the premise of the comparison holds and the odd arm is identified
  unambiguously. Those rows are marked in Table 1 and excluded from its bolded
  within-block comparison, and the Faber partition takes the median reliance per
  molecule so one divergent arm cannot flip a verdict — but **the two cells'
  own numbers are still computed against the wrong predictor and are not
  comparable with their block**. They need re-running
  (`TASKS.md`); the selection re-run is producing clean records for both cells,
  but swapping two cells of one table for records from a different sweep is a
  decision, not a fix to apply quietly.
  The check that found it,
  `molsanity.benchmark.crossed.prediction_consensus`, existed for the GraphMask
  defect and had only ever been run with GraphMask as the suspect. It is now a
  gate (`molsanity/audit/consensus_gate.py`) that `run_all` applies to every
  sweep, which is what should have been true the first time. Two caveats on the
  gate itself. It needs **three** arms in a family to *name* an odd one out; a
  two-arm family is compared pairwise instead, which detects a disagreement
  without identifying which of the two caused it, and a one-arm family has no
  within-block comparison to check at all (62 of the 66 small families in the
  committed audit root are this case, and 2 of the remaining 4 are regression
  cells whose records carry no usable predicted class or confidence, so they
  are reported as un-checkable rather than as agreeing). And it detects a
  *disagreement* between siblings, so a defect that moved every arm of a family
  in the same way would be invisible to it.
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
- **SubgraphX (DIG): resolved, but postdates the committed run.** This entry
  has been wrong twice. It first said no wheel exists for
  `torch_sparse`/`torch_scatter` at torch 2.13 and that source builds hang; it
  then said they build from source slowly and DIG installs on top. Neither is
  what the integration needs. `attributors/subgraphx.py` installs a stub
  carrying DIG's real `__path__` and imports `dig.xgraph.method.subgraphx`
  against it, so the package initialiser that would pull in `torch_sparse`
  never runs: **a source checkout of DIG on `PYTHONPATH` is sufficient, with
  neither extension installed.** Verified 2026-12-17 in a container where both
  are absent and `pip install torch_scatter` fails outright (its `setup.py`
  uses setuptools' removed `install_layout`): all seven tests in
  `tests/test_subgraphx.py` pass, including one that recovers a planted
  five-node motif exactly, and `test_the_adapter_does_not_pull_in_the_compiled_extensions`
  now pins the property. It is enabled in `configs/full.yaml`. (The sentence
  that stood here — "No SubgraphX row exists in the committed results, so every
  perturbation-family statement still rests on GNNExplainer alone" — was true
  when written and is now stale: the committed `RESULTS.md` carries 15
  SubgraphX cells, and SubgraphX accounts for 55% of the run's compute. It is
  scheduled on the ground-truth arms only, so perturbation-family statements on
  the *other* arms do still rest on GNNExplainer alone, which is the part of
  the caveat that survives.)
- **ShapeGGen (GraphXAI): integrated, with a task-level caveat.** It also was
  not blocked by `torch_sparse`. GraphXAI's `setup.py` packages only the
  top-level module, so a wheel install is broken; from a source checkout (plus
  `ipdb`) `ShapeGGen` builds fine. The sentence that stood here — "it stays
  unintegrated" — is stale: `RESULTS.md`/`BENCHMARK.md` carry ShapeGGen cells.
  The caveat that survives is the task-level one: ShapeGGen is **node**
  classification on one large graph, while every MolSanity axis is defined per
  molecule at the **graph** level, so it enters as a graph-level task by
  construction and its scaffold split is degenerate for the same reason the
  other non-molecular arms' are.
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
  transfer was tested and not confirmed rather than shown to fail, so
  the rule is not validated for deployment and the assumption is stated
  rather than relied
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
- **The crossed design is three datasets, one split, two or three seeds each,
  and they disagree with each other and with themselves.** Over the five
  unaffected attributors the transport coefficient is −0.400, −0.900 and
  +0.300 on MUTAG; +0.900 and +0.700 on MolMotifHard; +0.600 and −0.359 on
  MolMotif. Across those 7 comparisons the ranking inverts in 3 and keeps the
  same best attributor in 3, with 1 neither, and **2 of the 3 arms flip sign
  between seeds**. An earlier version of this bullet read "transport failure is
  a property of the arm"; the third seed on MUTAG removed that, and it is
  withdrawn in full — see *A third seed on the primary crossed arm* below.
  Nothing in the design holds label, molecules, attributor separability and
  predictive fit constant while architecture varies, so the contrast is
  descriptive and not an architectural cause. **None of the 7 comparisons
  reaches p<0.05 under an exact permutation test.** The p-values were
  previously taken from scipy's t-approximation, which at n = 6 is
  anticonservative: it put the two strongest six-attributor coefficients at
  0.042, where enumerating all 720 rank permutations puts them at 0.058. At
  the reported n = 5 **only** a perfect |ρ| = 1.000 can reach p<0.05 (the
  120-permutation null has no two-sided p between 0.0167 and 0.0833), so the
  design cannot certify a transport coefficient at all and the coefficients are
  reported as effect sizes. Note that excluding GraphMask moved MUTAG seed 1
  from −0.829 to −0.900 while its p rose from 0.058 to 0.083: the larger
  coefficient is a coarser lattice, not stronger evidence. The arms are
  reported side by side and deliberately not pooled: a rate computed from three
  arms has no sampling interpretation.
  Note also that the arms differ in how comparable the backbones are: on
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
  identical prediction vector, GraphMask disagrees in 6 of 14 (backbone, seed)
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
  correspondence is exact rather than approximate: in all eight cells the
  molecules whose attribution moved are the *same* molecules whose predicted
  class moved — set equality, checked by `graph_id`, not merely equal counts
  — ranging from 0 to 19 of 40 (MolMotifHard/GINE at seed 0 is the widest).
  The faithfulness measurement still moved in strictly
  more molecules than the prediction did in every cell — 19–36 against 0–19 —
  which is what makes the consensus test a lower bound.

  **Correction (2026-12-19).** The two sentences this replaces said the
  attribution "moved more widely (up to 39 of 40 molecules against at most 19
  class changes)" and concluded that the clean correspondence was a property
  of the MUTAG arm alone. Both halves were wrong. The 39 came from counting
  two undefined values as a difference: on the MolMotifHard arm about half the
  molecules carry no ground-truth mask, and because `float('nan') !=
  float('nan')` those molecules read as changed in both readings, turning 19
  into 39. `_same_value` in `molsanity/benchmark/crossed.py` was fixed to
  treat two NaNs as the same unmeasured value, but this page kept the
  pre-fix number. Recomputed from the committed records
  (`results/artifacts/gm_revalidation`), the per-cell counts are MUTAG/GINE
  9 and 14, MUTAG/GPS 0 and 0, MolMotifHard/GINE 19 and 18,
  MolMotifHard/GPS 5 and 2 — each equal to that cell's prediction-change
  count. So the correspondence the inflated number was used to confine to
  MUTAG in fact holds on both arms, and this correction strengthens the
  finding rather than weakening it.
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
  GraphMask's differs in 6 of 14 comparable cells across the three arms (2 of 6
  on MUTAG, 4 of 4 on MolMotifHard, 0 of 4 on MolMotif; the MUTAG arm's seed-2
  cells ran under the guard from the start and agree). Previously the body said
  "the other five agree in every cell; GraphMask does not", which overstates it
  — GraphMask agrees in eight.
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
  withdrawn: across 3 arms the split was then 3 inverting to 2 same-best over 6
  comparisons, and nothing we measure predicts which. (A third seed on the
  primary arm has since made it 3 inverting, 3 same-best and 1 neither over 7.)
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
- **The resolution limit we quote is a tie-free statement, and the tie makes
  it stricter, not laxer.** The first attempt at this bullet said the tie-free
  limit is "optimistic" beside a tied comparison. It is not, and that is the
  second time a direction was asserted here and had to be withdrawn.
  `exact_spearman_critical_from_values` now computes the limit from the
  observed ranks, and on both tied comparisons in the design it comes out
  **below** the tie-free one: 0.9747 against 1.0000 on the tied transport
  comparison at n=5, and 0.6444 against 0.6485 on the tied coupling at n=10.
  At n=5 the consequence is sharper than "optimistic": the tie-free limit is a
  perfect coefficient, which those ranks cannot produce at all, so quoting it
  says the comparison can never reach p<0.05 when its own extreme reaches
  p=0.033. The body quotes both numbers and the computed direction word; no
  sentence in the manuscript now asserts which way a tie moves anything.
- **The tie audit covered the transport comparisons and not the couplings.**
  `tie_audit` iterated `transport()` only, so it reported "1 of 7 comparisons
  is tied" while a footnote under a coupling table went on quoting the
  tie-free threshold beside a coupling that is itself tied — MolMotif on GINE
  at n=10, by the same two attributors. `coupling_tie_audit` now covers those,
  both are tabulated in `RESULTS.md`, and the body reports the coupling tie
  where it reports the transport one. No number was wrong: that coupling's
  p-value was already computed tie-aware. The footnote was.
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
  shipped archive is verified under pdfLaTeX (page count matching the main
  build) and XeLaTeX is stated as untested on this machine.

## A third seed on the primary crossed arm 2026-12-14

- **The MUTAG inversion is 2 of 3 seeds, not 2 of 2, and this weakens the
  arm's headline.** The crossed design was run a third time on MUTAG with a
  config byte-identical to the committed arm's apart from `seed: 2`
  (`results/artifacts/crossed/config_seed2.yaml`; the diff was checked, not
  assumed). Over the five unaffected attributors the transport coefficient is
  **+0.300 (p=0.683)** with the **same best attributor on both backbones** —
  against −0.400 and −0.900 at seeds 0 and 1.
  The earlier wording, "negative at both seeds", read as a property of MUTAG
  and is withdrawn: the arm inverts at 2 of 3 seeds and we report the count.
- **But "nothing differed but the seed" was wrong, and we said it twice.** The
  *configuration* differs only in the seed — that part was checked line by
  line. The *audit code* does not match: the committed seed-0 and seed-1
  records carry 30 fields and the seed-2 records carry 36, being the six
  `dir_*` fields of the signed channel plus `gt_topk_tied` renamed to
  `gt_topk_n_tied` (`schema_provenance()` reports this per arm; the other two
  arms were written entirely under the newer schema). This is precisely the
  confound this file and §5 call disqualifying for the GraphMask revalidation
  arm — "the audit code differs as well as the guard" — and we applied that
  standard to the revalidation and not to the seed whose result withdrew a
  finding. The manuscript now states the code difference where it states the
  seed, and the conclusion does not change: a coefficient that moves when the
  seed and the code move together is no stronger support for the original
  claim than one that moves with the seed alone. It was caught by an
  independent recomputation pass, not by us, and nothing in the build would
  have surfaced it — which is why the check is now a generated number rather
  than a diff someone has to think to run.
- **And then we measured it rather than arguing about it (2026-12-15).** The
  schema difference says the third seed was written by later code; it says
  nothing about whether that code moved any number the earlier seeds already
  reported. `results/artifacts/crossed_repro/` re-runs the primary arm's seeds
  0 and 1 under the later code from a byte-identical configuration. Of its 24
  cells and 960 molecule-records, the **20 non-GraphMask cells reproduce
  exactly** — 0 differing field-molecules over the 29 fields the two schemas
  share — so the six added fields are additive and the shared schema computes
  what it computed before. The 4 GraphMask cells differ in 1,666
  field-molecules and instead match the `gm_revalidation` overlay exactly (0
  differing over 36 fields and 160 records), which is the frozen-predictor
  guard and makes that overlay reproducible from its configuration rather than
  one unrepeatable run. **What this does and does not buy:** it removes the
  measurement half of the confound and leaves the seed. It does *not* restore
  the withdrawn claim — three seeds that split on sign are still three seeds
  that split on sign — and the control is excluded from every coefficient,
  because its cells are duplicates of cells the published arm already holds.
- **Landing that control broke two things before any test caught them, and
  both were silent.** (1) `crossed_arms_by_dataset()` groups by dataset, so
  the new directory put all 24 of its cells into the MUTAG group a second
  time; every coefficient on the primary arm would have been computed over
  each cell twice, with no error and no warning. (2) `schema_provenance()`
  counted it as a fourth arm, turning "2 of the 3 arms were written entirely
  under one schema" into "3 of the 3" in a sentence that goes on to say this
  one was not. Both are fixed by a `REPRODUCTION_CONTROL` marker file that
  travels with the artifacts and that both functions skip, and
  `tests/test_reproduction_control.py` fails if a control is discovered as an
  arm or if any dataset group holds a duplicated cell — the latter
  deliberately without the fixture that would skip when no marker is found,
  because the first version of the file turned into skips in exactly the case
  it was written to catch. Verified by deleting the marker and watching it go
  red with "MUTAG holds 24 duplicated cell(s)".
- **`reproduction_diff()` answered "nothing to compare" and "everything
  matched" with the same string of zeros.** Handed a root whose layout did not
  line up it returned `n_cells: 0, n_differing: 0, missing: []`, which reads
  exactly like a perfect reproduction — and the first real call hit it, because
  a staged run keeps its records under `artifacts/audit/` while a committed arm
  root holds them directly. Had that gone unnoticed, this file would now carry
  a reproduction claim resting on a comparison of nothing against nothing. It
  raises `FileNotFoundError` now, and two tests pin both halves: the refusal,
  and that a genuine zero is still reported as zero.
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

## What an independent recomputation pass found 2026-12-14

Two reviewer agents were run against the committed revision with instructions
to recompute every number from the raw `records.json` using their own code.
One of them reproduced all 14 transport coefficients, all 12 couplings, the
tie audit in both readings, the per-molecule diffs on all 8 recomputed cells
and the six test AUCs exactly — and then reported ten findings the build did
not catch. They are recorded here because the pattern is the point: the
arithmetic was sound and the *prose* had not finished catching up with it.

- **The published Figure 6(b) omitted the seed that refutes its caption.** The
  seed loop read `zip(sorted(seeds), ("o", "s"))`, written when the arm had two
  seeds. `zip` truncates, so when the third seed landed — the one whose
  coefficient is positive — it was dropped from the plot while the caption
  still read "the cloud slopes downward at both seeds". No test failed and no
  warning was printed. The loop now raises rather than truncates,
  `tests/test_crossed_figure_plots_every_seed.py` asserts that every seed on
  disk reaches the canvas, and a second test checks the built PDF against the
  committed seeds. This is the worst defect in the project's history: a figure
  that omits the disconfirming replicate.
- **The macro-typo guard had been widened until it caught nothing.** A check
  exists because `check_macros.py` reads `main.log` and therefore cannot see a
  macro inside a skipped `\if` branch. To stop it flagging conditionally
  emitted macros, the f-string templates in `make_tables.py` were turned into
  regexes with `{...}` replaced by `[A-Za-z]+` — which compiles
  `add(f"{_pre}{_bb}Rho", ...)` into "any name ending in Rho". Templates
  ending in `N`, `P`, `Dataset` and `Backbone` were close to universal.
  `\crossTotallyMadeUpN` and `\gmRevalNonsenseRho` both passed. Exactly one
  macro in the prose depended on the wildcard, so the wildcard was replaced
  with an explicit two-name list and typo detection was re-verified against
  three planted names.
- **"Nothing changed but the seed" was wrong** — see the third-seed section
  above.
- **A leftover two-seed enumeration in the superseded-figures paragraph.** It
  printed the six-attributor coefficients for seeds 0 and 1 and called the
  result "the same qualitative contrast" with the replication arm. With the
  third seed the primary arm's six-attributor coefficients are themselves
  sign-split, so the contrast no longer existed. The paragraph now prints a
  generated list and a generated count of how the arms divide.
- **"At both seeds" in the signed-channel paragraph, with arithmetic that did
  not close.** `\nSignedCells` had moved 12 → 18, so "both seeds" was wrong;
  and the sentence read `\nSignedMethods` (4, every attributor in the code
  that can report a direction) against a table covering 3 (Deconvolution never
  ran on the crossed arm), so its own product was 16 against a stated 18. The
  table now emits its own method, backbone and seed counts.
- **`LIMITATIONS.md` contradicted its own withdrawal.** The crossed-design
  bullet still read "two datasets, two seeds each", "four comparisons" and
  "transport failure is a property of the arm" — 470 lines above the section
  that withdraws exactly that. Rewritten from the generated numbers.
- **Three denominators for one statistic.** The GraphMask consensus count
  appeared as 6 of 12, 6 of 8 and 6 of 14 in the same file. It is 6 of 14
  across three arms, 6 of 10 on the two revalidated arms and 6 of 8 over the
  recomputed cells; each is now stated with its scope.
- **`gmRevalDisagreeBefore/After` were arm-wide while the sentence quoting
  them said "over the N recomputed cells".** The two coincide today because
  every disagreement happens to fall inside the recomputed set, so no number
  on the page was wrong — and nothing would have said when that stopped being
  true. `revalidation()` now returns both scopes and the body names which it
  is quoting.
- **`predictive_quality` globbed `RESULTS*.md` and kept the first value.** Any
  stray file in an arm directory — a backup, a partial re-land — could supply
  a (backbone, seed) test AUC that silently shadowed the real one. The pattern
  is now exact and two reports that disagree about the same key raise.
- **A latent `+−` rendering hazard.** Sixteen prose sites write `$+\macro$`
  with a hard-coded plus in front of a value `num()` prints unsigned. All
  sixteen are positive today; if one goes negative on a future run the
  sentence renders `+-0.450` with no LaTeX error.
  `tests/test_signed_macro_prefixes.py` fails on that rather than printing it.
- **`__all__` omitted everything added since it was written.** Updated, and
  `_has_ties` promoted to `has_ties` now that the report generator uses it.

## Retargeted from Journal of Cheminformatics to JCIM 2026-12-14

- **`paper/SUBMISSION.md` was addressed to the journal that rejected the
  paper.** It named the "AI and XAI in Drug Discovery" collection, BMC's file
  mechanics, and recorded the licence as "CC BY 4.0 — matches the licence
  Journal of Cheminformatics publishes under". JCIM is an ACS journal and that
  last sentence would have been wrong on the form. The file was rebuilt from
  the current ACS author guidelines rather than patched, every requirement is
  marked `[verified]` with the page and the date it was read, and everything
  the page does not state is marked `[not established]` rather than filled in
  from memory. The superseded package is kept at the end of the file so
  nothing from it is reused by accident.
- **What is still unresolved, and is in the file as such:** whether a PDF is
  accepted as the manuscript file at initial submission, which licence options
  ACS offers and which is the default, whether an Article needs a Table of
  Contents graphic and to what specification, and whether JCIM's "an abstract
  of 3–4 sentences is required" is enforced for Articles — our abstract is
  ~350 words. A four-sentence alternative is drafted in `SUBMISSION.md` for
  the author to choose between. None of these was guessed.
- **The manuscript's supplementary section was BMC-shaped.** ACS requires the
  section to be "labeled Supporting Information", to "appear before the
  Acknowledgement and Reference sections", and each file to carry "a brief,
  nonsentence description ... including the file type extension". It was an
  "Additional files" list of full sentences sitting after the
  acknowledgements. Moved and recast. The generated filenames are kept,
  because the guidelines state no naming convention and inventing one would be
  a guess.
- **One loose end left deliberately.** The availability section cites
  repository tag `v1.0.0-jcheminf`. The tag exists and is the version of
  record for the Zenodo archive, so the statement is true; the suffix just
  names the wrong journal. Renaming it would break the archive, so the choice
  — leave it or cut a fresh tag at submission — is recorded in
  `SUBMISSION.md` rather than made here. **That reading of the problem was
  too mild, and is superseded by the section below.**

## The archived tag was not the state the manuscript was built from 2026-12-14

- **The claim.** §Reproducibility said the release tag was "the version of
  record for this manuscript and the state a reader should obtain", and §Data
  and code availability said "the state corresponding to this manuscript is
  tag `v1.0.0-jcheminf`". Neither was true.
- **What `git ls-tree` says.** Of the seven artifact arms under
  `results/artifacts/` (excluding `checkpoints`), the tag's tree holds one:
  `audit`. The six it does not hold — `crippen`, `crippen_gps`, `crossed`,
  `crossed_hard`, `crossed_mm`, `gm_revalidation` — are the crossed design,
  the signed-oracle arm and the GraphMask revalidation, i.e. most of what the
  abstract claims beyond the main sweep. There are 67 commits between the tag
  and the revision the current PDF was typeset from.
- **Consequence, stated plainly.** A reviewer who fetched the tag to check the
  crossed-design or direction numbers would have found no artifacts behind
  them. This is a traceability failure of the same kind as an uncomputed
  number, and it is recorded here as one rather than filed as a naming
  nitpick.
- **What changed.** Both sentences now state the gap, and every figure in them
  — the arm counts, the arm names, the commit count — is generated by
  `paper/figs/make_tables.py` from `git ls-tree` and `git rev-list` on each
  build, so the sentence cannot go stale when the next arm lands.
  `tests/test_release_tag_claim.py` fails if the prose asserts the tag is this
  manuscript's state while its tree is missing an arm the manuscript reads,
  and separately if the generated counts and names disagree with git. Both
  skip rather than pass where git or the tag is unavailable.
- **Not fixed.** The honest fix is a fresh tag and a second Zenodo deposit at
  submission; that is an author action and is listed in `TASKS.md`. Until then
  the manuscript points a reader at the head of the repository, which is not
  an immutable archive.

## Two submission claims that were confidently wrong 2026-12-15

Both were in `paper/SUBMISSION.md`, the file whose entire point is to separate
what has been verified from what has not. Neither was a number from the
pipeline, which is why none of the existing checks could see them.

- **"Every figure in this manuscript is drawn at 7.0 in wide = 504 points, i.e.
  exactly the double-column maximum ... No figure needs resizing."** Measured:
  the figures were drawn at **7.1 in**, and the text block renders a full-width
  figure at **508.3 ACS points** against ACS's 504 maximum and a single-column
  figure at **244.1** against 240. There is also a unit trap underneath it that
  the original sentence walked straight into: ACS's "points" are PostScript
  points (72/in; they gloss 504 as "7 in."), TeX's are 72.27/in, and comparing
  the two without converting is wrong by 0.37% — about 2 points here, the same
  order as the overage. The figures are now drawn at 7.0 in, both numbers are
  stated in both units, and `tests/test_figure_sizes.py` fails if the file's
  numbers stop matching the build. What is **not established** is whether those
  bands bind the initial-submission PDF at all or only production graphics;
  shrinking the text block to comply costs a page and adds layout warnings, so
  it has not been done.
- **"A Table of Contents / abstract graphic is required for Viewpoints,
  Reviews and Perspectives; for Articles the page does not say [not
  established]."** The author-guidelines page indeed does not say. The separate
  specification document does, and it has no article-type exception: "A graphic
  must be included with each manuscript for display in the table of contents
  (TOC) and the abstract." So a required deliverable was recorded as an open
  question and the paper had none. The earlier note also proposed
  `fig_lead.pdf` for it, which the same document forbids — "Avoid choosing a
  graphic that already appears within the text of the manuscript."
  `paper/figs/make_toc_graphic.py` now builds an original one at the exact cap,
  in the two formats ACS accepts, from numbers read out of `macros.tex`.
- **The general lesson, which is the same one as the release tag.** Three times
  now the error has been a confident claim *about* the work rather than a wrong
  measurement *in* it: the tag that was not this manuscript's state, the
  figures that were not 504 points, the required graphic recorded as optional.
  The pipeline's numbers are checked to several decimal places; the sentences
  around them were not checked at all until each one was caught by hand. The
  three new test files exist to close that gap, but they close it only for the
  three claims that happened to be caught.

## The documented build command produced a manuscript with numbers missing 2026-12-14

- **Every artifact reader took a working-directory-relative default path.**
  `CROSSED_ROOT`, `REVALIDATION_ROOT`, `DIRECTION_ROOT`, `SEED_VARIANCE` and
  `audit_report.RESULTS` were all `Path("results") / ...`, which resolves
  correctly only while the process is started from the repository root. The
  command the README and the Makefile document is `make -C paper`, which is
  not. Run that way, `revalidation()` returned no arms, `load_arms()` found no
  cells, and `make_tables.py` wrote a `macros.tex` with the **entire GraphMask
  revalidation family absent** — around 90 macros the prose quotes.
- **Nothing raised, and the main PDF still built.** It built from the
  macros.tex of the previous, correct run. The defect surfaced only because
  `make submission-files` regenerates the tables and then compiles the
  flattened archive, which reported four undefined control sequences. Had the
  archive not been rebuilt in the same session, a manuscript with sentences
  like "($p=$ and $p=$)" would have been the shipped one.
- **Fixed by resolving the defaults from `__file__`** rather than from the
  cwd, and pinned by `tests/test_artifact_roots_are_not_cwd_relative.py`,
  which runs the readers from the repository root, from `paper/`, and from a
  temporary directory and requires the same answer. The failure mode of a
  relative default is silence, so it cannot be left to a reviewer to notice.

## A validation split small enough to break model selection 2026-12-18

Found while re-running the selection arm per seed (Reviewer 1's request that
the headline be reported seed by seed rather than pooled).

- **One trained model in the re-run was anti-predictive and was audited
  anyway.** `MUTAG/GINE/scaffold` at seed 2 trained to
  `best val_acc=0.955 @epoch 1 | test_acc=0.226 test_auc=0.240` (quoted as the
  log emitted it; that `val_acc` label is wrong — see the next bullet). An AUC of
  0.240 is not a weak model, it is an inverted one: it ranks *worse* than
  coin-flipping. All seven attributors were then audited against it, and the
  ground-truth AUROCs they produced spanned 0.014 (Saliency) to 0.994
  (PGExplainer). PGExplainer "winning" that cell is an artefact of the
  inversion, not a finding about PGExplainer.
- **The cause is the validation split, not the optimiser.** MUTAG's scaffold
  split is `train 116 / val 19 / test 53`, and those 19 validation molecules
  are 11 positive and 8 negative. Because `train.class_weight` is on for this
  config, `select_by_auc` makes the monitor validation *AUC*, not accuracy, so
  it is quantised to steps of 1/88 over the 11 × 8 = 88 ranking pairs, and
  84/88 = 0.955 is reachable on the first pass from random initialisation.
  (An earlier version of this entry blamed accuracy quantised in steps of
  1/19 and quoted 18/19 = 0.947 as the epoch-1 value. That was the wrong
  monitor. The tell was in the log all along: the accuracy grid over 19
  molecules is 0.842, 0.895, 0.947, 1.000, and the logged value was 0.955,
  which is not on it — it is 84/88 on the AUC grid. The log line mislabelled
  the monitor as `val_acc` whatever it was selecting on, which is what made
  the wrong reading easy; `models/train.py` now names it. The mechanism — a
  ceiling value hit at epoch 1 on a tiny split and never strictly beaten —
  is unchanged. The arithmetic was not.)
  Model selection requires *strict*
  improvement to move, so an epoch-1 fluke that is never strictly beaten is
  kept for the whole 150-epoch budget. The other ten trainings in the same run
  selected epochs 15, 16, 18, 19, 19, 35, 57, 69, 74 and 85 — the pathology is
  rare, not systematic, but nothing was stopping it.
- **Two guards, because either alone leaves a hole.** `MODEL_SELECTION_VERSION`
  = 2 excludes a warmup prefix from selection (5% of the budget, floor 2, so
  epoch 1 is never selectable at any budget); warmup epochs are still *trained*
  and still recorded, so the guard cannot move a run whose best epoch already
  sits past the warmup. **Correction (2026-12-19).** This bullet used to add
  "which is every healthy cell observed". That is false of the completed
  re-run: of its 30 trainings, **5 had their unguarded argmax inside the
  warmup** and were moved by the guard. All five are Benzene/GINE, whose
  validation AUC reaches 1.000 at epoch 4–6, and all five test at AUC 1.000
  with or without the guard, so no conclusion moves — but the guard is
  *binding* on one run in six here, not inert, and the gloss claimed otherwise.
  It is the same saturating-monitor pathology as MUTAG's 0.955 at epoch 1,
  benign in outcome instead of catastrophic. Measured in `RESULTS.md`
  ("Model selection in the completed re-run"). The
  second guard refuses a cell at or below chance at the point the selection
  claim is computed, and names it in the table caption rather than letting it
  shrink the denominator unannounced.
- **The floor is on AUC, deliberately not on accuracy.** Accuracy below 0.5 is
  common here and usually benign — a miscalibrated 0.5 threshold on an
  imbalanced set, with the ranking intact. Seven committed cells are of that
  kind; `BA-2Motifs/GINE/scaffold` seed 0 sits at accuracy 0.390 with AUC
  0.953. An accuracy floor would have discarded all seven for a defect none of
  them has.
- **No committed number changes.** All ten cells the selection table is built
  from have test AUC between 0.808 and 1.000, so the guard excludes nothing and
  the published count of 30 selection tests stands. Verified by regenerating
  `macros.tex`: no selection macro moved. The guard is forward-looking — it
  protects the per-seed numbers now being recomputed, and would have caught the
  seed-2 cell above.
- **Confirmed on the re-run, not assumed.** The guarded re-run's own cell
  artifacts record `min_select_epoch = 7` for every MUTAG cell, and
  `MUTAG/GINE/*/scaffold/seed2` now reports `best_epoch = 122`,
  `test_acc = 0.585`, `test_auc = 0.752`, against 0.226 / 0.240 before.
  **Updated 2026-12-19, re-run complete.** All 30 trainings are in (an earlier
  version of this bullet reported the first twelve). Selected epochs: 7, 7, 7,
  7, 7, 9, 10, 10, 14, 17, 19, 19, 20, 21, 23, 25, 25, 27, 32, 79, 86, 89, 121,
  122, 126, 136, 138, 142, 143, 150 — none inside the warmup, and test AUC spans
  0.752 to 1.000, so the chance floor excludes nothing. The degenerate selection
  is gone; the AUC 0.752 cell is the weakest arm in the re-run and is audited,
  as it should be. The five trainings at epoch 7 are the boundary cases the
  correction above is about.
- **Honest note on a guard that flatters.** Applied to the wider
  `results/RESULTS.md` corpus rather than the paper's five arms, the floor
  excludes two ShapeGGen cells (worst-seed AUC 0.448 and 0.455) and both were
  already mismatches, so `selection_cost` improves from 4/16 to 4/14 on
  occlusion rho and 1/16 to 1/14 on Fidelity+. Those cells are outside the
  arms the manuscript reports, so no published figure moves; the effect is
  recorded here because a guard whose consequence is to remove disagreements
  needs its justification to stand independently of that consequence, and a
  reader should be able to check that it does.
  **Correction (2026-12-18).** This bullet first gave those ratios as 36/48 →
  36/46 and 34/48 → 34/46. Those numbers do not reproduce: `selection_cost`
  returns 16 cells for this corpus, not 48, and at the time the bullet was
  written the floor was excluding nothing at all (see the pooling entry
  below), so no denominator could have moved. The ratios above are recomputed
  from the repaired code and are what the repository now yields; the earlier
  pair should not be relied on and was a reporting error on my part, not a
  change in the data.
- **What is still not fixed.** The underlying fragility is a 19-molecule
  validation split, and a guard is a backstop, not a cure. Switching this cell
  to AUC selection is not the cure either, because it was already on it: AUC
  over 88 pairs is finer-grained than accuracy over 19 molecules but still
  saturates, and 0.955 was reached at epoch 1 *and* at epoch 122. Under the
  guard the cell selects epoch 122 and tests at AUC 0.752 instead of 0.240 —
  but the monitor assigned both models the same score, so the guard replaced a
  bad model with a good one by taking the later of two the monitor cannot tell
  apart. That is a backstop working, not a selection rule that knows what it
  is doing. The cleaner fix is a monitor that does not saturate on 19
  molecules: validation loss, or cross-validated selection within the training
  split. Either changes model selection for the whole matrix, so it is a
  deliberate decision rather than a repair, and it is recorded in `TASKS.md`
  instead of being made quietly here.

### The predictive-quality floor was applied to a seed-averaged AUC 2026-12-18

Raised by the author against the build above: the floor was computed after
seeds were pooled, so 0.24, 0.90 and 0.90 become 0.68 and pass — "even though
the check was added to catch exactly that 0.24 run". Confirmed, and worse than
a single mis-ordered step.

- **The code claimed the protection in the line above the one that removed
  it.** `predictive_auc` took `min` over `load_results()` with a docstring
  saying the minimum was there "so that a single degenerate seed is not
  averaged out of view". But `load_results` runs `_collapse_seeds`, so the
  rows arriving were already one across-seed mean per attributor, and every
  attributor of a cell shares its predictor — the `min` ranged over identical
  numbers and returned the mean. `benchmark.selection.degenerate_cells` had
  the same shape, and its own docstring said so outright: "`rows` are the
  per-cell across-seed rows".
- **The floor had therefore never excluded anything.** Of 74 committed
  classification cell families, 0 have a pooled AUC at or below 0.50, while 2
  — ShapeGGen/GINE on both splits — have a seed at 0.455 and 0.448. Every
  statement made about the floor's effect before this date described an
  intention, not a behaviour.
- **A latent crash was hidden by the same no-op.** The exclusion branch of
  `make_tables.tab_selection` rebound `names`, the dict mapping metric keys to
  their printed labels, to a string. Any real exclusion would have raised
  `TypeError` on the next row. Because the floor never fired, the branch never
  ran and the bug never surfaced. It is fixed; the general point is that a
  guard which cannot fire is also a guard whose own code is untested.
- **The repair.** `msdata.load_results_per_seed` reads the matrix uncollapsed;
  `predictive_auc_by_seed` returns `{seed: auc}`; `predictive_auc` returns the
  worst seed. `_collapse_seeds` keeps `auc_min` and `auc_max` so the pooled
  rows carry their worst seed, and `degenerate_cells` tests that — raising,
  rather than falling back to the mean, if a multi-seed row arrives without
  it. The floor is now per seed on both paths.
- **No published number moves, verified rather than assumed.** Regenerating
  `macros.tex` changes exactly one macro, `archiveNCommitsSinceTag`, which
  counts commits. `nSelectionTests` stays 30, `nSelMismatch` 26 and
  `nSelMatch` 4. Across the ten reported arms the worst *per-seed* test AUC is
  0.618 (MUTAG/GINE, scaffold, seed 0) against a 0.50 floor, so no reported
  cell is near it. On the wider corpus the floor now does bite: the two
  ShapeGGen cells are excluded, as recorded above.
- **The screen is post hoc and is labelled as such.** It was added after the
  runs, in response to a checkpoint found elsewhere in the matrix, and
  `tab_selection`'s caption now says so in those words, states the floor is on
  the worst seed rather than the mean, reports the count with the screen
  lifted as well as applied, and names the weakest predictor among the cells
  it keeps. The caption declares the screen even when it removes nothing,
  because a reader cannot otherwise distinguish a screen that found nothing
  from one that was never applied.
- **What this does not fix.** The committed per-molecule records are still one
  unknown seed's, so the selection test remains a within-seed test whose seed
  is not recorded, now checked against a per-seed AUC floor. The per-seed
  re-run is what closes that gap. **It landed on 2026-12-19** — see the next
  entry, which reports what asking the question per checkpoint actually
  returned.

## The selection verdict does not survive the seed 2026-12-19

The per-seed re-run landed (70 cells × 3 seeds, 210 arms, comparability gate
clean) and was used to ask the manuscript's selection question once per
checkpoint instead of once per cell. The answer is a negative result for the
pooled framing, and it is the most consequential caveat the re-run produced.
Numbers in `RESULTS.md` ("The selection test asked once per checkpoint");
`scripts/selection_rerun.py`, `results/SELECTION_RERUN.md`.

- **No cell gives the same answer three times.** 0 of 10 families agree, across
  all three faithfulness metrics, at every seed. A selection verdict reported
  per cell is therefore an average over genuine per-checkpoint disagreement,
  not a point estimate with seed noise around it.
- **Worse, the target moves too.** Only 2 of 10 families agree on which
  attributor the *ground truth* ranks best. For the other eight, the quantity
  the selection test is trying to recover is a property of the checkpoint, not
  of the attributor — so "the faithfulness metric picked the wrong attributor"
  presupposes a right answer that is not stable.
- **The mismatch rate itself is high and mostly real.** 78 of 90 per-seed
  selections are mismatches; 71 survive Benjamini–Hochberg at 0.05 on the
  paired ground-truth gap. But 19 of those 71 have a median paired gap of
  exactly 0 — significant by rank, no difference on the median molecule — so
  the honest count of *costly* mismatches is 51 of 90, those that are both
  BH-significant and at least 0.10 AUROC worse on the median shared molecule.
  Quoting 71 would credit a rank rejection with a difference it did not
  measure.
- **No published number moves.** `paper/figs/msdata.py` reads
  `results/artifacts/audit` and nothing else; the re-run is a separate root
  (`results/artifacts/selection/`) precisely so that it cannot reach Table 1
  without a decision taken on the record. `make selection-rerun` regenerates
  the report; nothing in `make paper` depends on it.
- **What this does not establish.** All ten families are GINE, because only
  GINE has four or more attributor arms per group, so this is instability
  across seeds of one architecture and not a statement about backbones. Three
  seeds also cannot distinguish "the verdict is unstable" from "the verdict is
  stable but three draws were unlucky"; what it rules out is the claim that one
  seed's verdict stands in for the cell's.
- **What the paper should say about it is open**, and is in `TASKS.md` rather
  than being decided here. The options are not equivalent: reporting the
  pooled verdict with this instability as a caveat is a different paper from
  reporting the instability as the finding.

## PGExplainer cannot be instantiated on AttentiveFP 2026-12-19

Discovered while the cross-backbone extension was running, and recorded here
rather than worked around, because it falsifies a claim written into
`configs/selection_backbones.yaml` and into the commit that created it.

- **The mechanism.** PyTorch Geometric's `PGExplainer` needs *per-node*
  embeddings: `_get_inputs` builds `[embedding[edge_index[0]],
  embedding[edge_index[1]]]`. PyG's embedding hook returns the output of the
  model's last `MessagePassing` module, and in AttentiveFP that module runs
  *after* readout, so the hook yields one graph-level row. The result is
  `IndexError: index 1 is out of bounds for dimension 0 with size 1` on every
  AttentiveFP cell. GCN, GAT and GINE are unaffected; MPNN had not reached
  PGExplainer at the time of writing and is unverified.
- **This is not a consequence of running the backbones in parallel.** The
  serial run would have hit the identical failure on reaching AttentiveFP. The
  per-cell `try`/`except` logged it and continued, as the working agreement
  requires.
- **The claim it falsifies.** The extension's config and its commit message
  state that the attributor set is identical across all five backbones. It is
  not: AttentiveFP contributes five attributor arms where the others
  contribute six. Both have been corrected rather than left standing.
- **Why the analysis still holds.** Five arms clears the four-arm rankability
  threshold in `scripts/validity_gate.py`, so AttentiveFP cells remain
  testable. More to the point, the gating comparison was re-asked on the
  existing GINE records with the pool cut from seven arms to six and then to
  five, dropping SubgraphX and then PGExplainer: identical paired counts and an
  identical McNemar $p$ in all three cases
  (`results/SELECTION_RERUN.md`, `attributor_insensitivity`). The verdict is
  not a function of which attributors were affordable.
- **Fixed, 2026-12-19, and the fix costs no re-run.** The wrapper now hands
  PGExplainer the last *per-node* message-passing output rather than the last
  one of any kind. The worry that made this look expensive — that changing what
  PGExplainer computes would strand the already-completed GINE arm — turned out
  not to apply, and the check is the point: for GINE, GCN, GAT and MPNN the
  selected tensor is *the same object* PyG would have picked, because their
  last `MessagePassing` module is already per-node. End-to-end attributions are
  bit-identical on all four (max difference exactly 0), so no published number
  moves and no GINE re-run is owed. AttentiveFP goes from `IndexError` to a
  working mask. Both halves are pinned in
  `tests/test_pg_explainer_embedding.py`; a test that checked only the repair
  would let a silent change to GINE through.
- **What the fix still costs.** The 30 AttentiveFP × PGExplainer cells have to
  be computed, because the running process imported the unfixed module at
  launch and editing the file does not reach it. A failed cell writes no
  `.done` marker, so re-invoking the AttentiveFP config picks up exactly those
  30 and takes a cache hit on everything else.

## The gate's stabilising direction is GINE-only 2026-12-20

The manuscript reports that restricting the selection comparison to molecules
whose answer key the model demonstrably reads raises the number of cells whose
ground-truth ranking is stable across seeds, from 2 to 6 of 8, exact McNemar
*p* = 0.219. It states plainly that this is a direction and not a claim, that
one backbone caps the design, and that the cross-backbone extension which would
power it is outstanding.

**The extension has now run, and it does not support the direction.** On four
backbones GINE is not among (GCN, GAT, AttentiveFP, MPNN), over 29 paired
families instead of 8, gating moves stability from 15 to 13: **zero families
improved and two worsened**, *p* = 0.500. The numbers and their provenance are
in `RESULTS.md` and `results/SELECTION_BACKBONES.md`; the records are at
`results/artifacts/selection_backbones/`, 720 cell-runs, 0 failed cells,
comparability gate passing over 120 families with 0 flagged.

- **The manuscript's gating paragraph is now underdetermined rather than
  wrong.** Every number in it is still correct for the records it is computed
  from, and it already scopes itself to one backbone. What it can no longer
  do is point forward to an outstanding extension as the thing that would
  settle the question, because the extension exists and settles it the other
  way.
- **The pool-invariance sentence does not hold on the wider root.** On GINE all
  three attributor subsets gave identical counts, and `\GatePoolInvariant` is
  printed true from that. On the four-backbone root the counts move with the
  pool and `attributor_insensitivity` returns `invariant: False`. The macro is
  computed from `results/artifacts/selection` and so still prints true; it is
  true of GINE and not of the extension.
- **Decided and implemented 2026-12-20, at the author's direction:** scope the
  claim explicitly to GINE and report the extension as a negative result. The
  manuscript now names GINE in the gating paragraph, carries a
  `\paragraph{The direction does not survive a change of backbone}` giving the
  extension's numbers in full, says that the pool invariance is itself specific
  to GINE, and no longer claims that fixing the key makes the target stop
  moving. The abstract states both: `6 of 8` on GINE and `improves 0 of 29` on
  the other four backbones. Pooling the two roots was rejected: they differ in
  attributor pool and in baseline stability (25% against 52% already stable),
  and pooling would average away the backbone-specificity, which is the
  finding.
- **What is not established either way.** *p* = 0.500 with 0 of 29 improving is
  not evidence that gating harms reproducibility, any more than *p* = 0.219 was
  evidence that it helps. Both are consistent with no effect. The defensible
  statement is that the effect, if there is one, is not detectable outside GINE
  on this design.

## The cross-backbone attributor grid, and what it does not cover 2026-12-20

`scripts/attributor_transport.py` crosses `results/artifacts/selection` with
`results/artifacts/selection_backbones` into a fully crossed grid of 6
attributors × 5 backbones over 5 molecular ground-truth datasets, both splits
and 3 seeds (930 cell runs). It answers R1.3 of the J. Cheminformatics review:
the attributor ranking is a property of the backbone, not of the attributor.
Three things bound that answer.

- **The grid is message-passing only.** GINE, GCN, GAT, MPNN and AttentiveFP
  are all message-passing networks. GPS, the one architecturally distant
  backbone in this work, is in the smaller crossed design of `sec:crossed` and
  not in this grid. "The ranking does not transport across backbones" is
  therefore established *within* a family of related architectures; it is not
  evidence about what happens across architecture families, where if anything
  one would expect it to transport less.

- **SubgraphX is excluded.** It ran on GINE alone, for cost. The comparison is
  restricted to the six attributors common to all five backbones rather than
  compared across unequal pools, so the result says nothing about SubgraphX.

- **One arm is not implemented identically to the others.** PGExplainer learns
  its edge mask from node embeddings, and the reference implementation takes
  them from the last message-passing module to fire. AttentiveFP's readout is
  itself a message-passing module on a molecule-level node, so that rule
  returns a single graph-level row and the attributor raises `IndexError`; the
  arm ran only after we selected the last *per-node* embedding instead. That
  is 1 of the 30 (attributor, backbone) combinations — and it is the one that
  leads on AttentiveFP. Without PGExplainer, AttentiveFP's leader is
  IntegratedGradients, the same as GINE's, so the arm does contribute to the
  measured disagreement. The leave-one-attributor-out check reported with the
  table is the guard: removing PGExplainer from every pool leaves the crossed
  agreement at chance and the seed control above it, on both metrics. The
  conclusion does not rest on this arm, but the arm's own level is not
  comparable to the other four in the way the rest of the table is.

A fourth point is a result rather than a limitation, and is recorded here
because it is easy to miss in the table. The same-backbone-different-seed
control is strong on ground-truth localisation (58.7% leader agreement, mean
ρ = 0.753) and weak on occlusion faithfulness (33.3%, ρ = 0.447). The
faithfulness ordering is barely reproducible across seeds of a *single*
backbone, so its failure to transport across backbones is the lesser of its
two problems.

## The operator re-run did not reproduce two of its five arms 2026-12-20

The deleting-operator sweep (`results/artifacts/selection_delete`) was built
to be comparable to the committed zeroing-only root cell for cell. Two
quantities in it cannot depend on the new operator — `gt_auroc`, which scores
the attribution against the answer key, and the zeroing `occ_spearman`
series, which is recomputed unchanged — so both must reproduce the committed
root exactly. They do not. 70 of 180 cells differ on `gt_auroc` (max absolute
difference 0.498) and 72 of 180 on `occ_spearman` (max 0.613).

The differences are not scattered. They are confined to MUTAG (36 of 36
cells) and MolMotif (34 of 36), and within those arms they are spread evenly
across all six attributors. That pattern is diagnostic: an attribution is a
function of the checkpoint, so a different checkpoint moves every attributor
of that dataset together, whereas attributor-level noise would not respect
dataset boundaries.

**The first cause recorded here was wrong, and is corrected below.** It said
that MUTAG and MolMotif retrained while the other three arms reused copied
checkpoints. That is not what happened, and the error was in reading the run
log rather than the data: the log's 32 "Saved checkpoint" events against 152
"Loaded existing checkpoint" look like selective retraining, but counting
training events per dataset shows **six for every one of the five datasets**
(eleven for FluorideCarbonyl, which also ran in the second pass). Every arm
retrained. The 152 loads are the five sibling attributors of each block
reusing the checkpoint the first one trained.

What the follow-up established, on 2026-12-20:

1. **Training is bit-reproducible.** Training the same cell twice in one
   process gives byte-identical weights on MUTAG, MolMotif, Benzene and
   MolMotifHard (SHA-256 over the sorted state dict), with identical test AUC
   and identical selected epoch. So the divergence is not stochastic training.

2. **Today's code reproduces the *new* run, not the committed one.** Training
   MUTAG/scaffold/seed 0 with the current code produces checkpoint identity
   `gine_7367e47a4b78bba5`. That file is present in the deleting-operator
   run's checkpoint directory and **absent from the committed
   `results/artifacts/checkpoints` store**. None of the committed MUTAG GINE
   checkpoints carries its test AUC (0.9289; the nearest committed value is
   0.9279).

3. **The committed checkpoint store serves no committed arm.** Recomputing
   the checkpoint identity the way `train_model` does, for every
   (dataset, backbone, split, seed) of every committed arm, finds **0 of 30
   present for `selection`, 0 of 120 for `selection_backbones`, 0 of 8 for
   `crossed`, 0 of 4 each for `crossed_hard` and `crossed_mm`.** The one case
   where the reconstruction can be checked against a real run agrees with it
   exactly, so the reconstruction is sound. Any re-run of any arm therefore
   retrains from scratch.

So the honest statement is the reverse of the original one: **it is the
committed numbers for MUTAG and MolMotif that cannot be reproduced**, not the
new run's. Three of the five datasets retrain to numbers identical to the
committed ones, which is why the defect stayed invisible; those two do not.
Whatever produced the committed weights for those two arms is not recoverable
from what is in the repository.

This was not noticed until the control was run, which is the argument for
running the control at all — and the first diagnosis was wrong because it was
inferred from a log summary instead of measured, which is the argument for
not doing that.

**What this costs.** Nothing in the within-run operator comparison, which is
what the headline rests on: for all 180 cells both operators were computed on
the same molecules, against the same checkpoint, in the same forward pass, so
the difference between them is the operator and nothing else. What it costs
is the ability to place MUTAG's and MolMotif's numbers beside the committed
ones, and that is now stated wherever those numbers appear.

`reference_control()` in `scripts/occlusion_operator_matrix.py` now performs
this check automatically and distinguishes a whole-dataset difference from
scattered noise, so the next sweep cannot fail this way silently.

**Remediation in progress.** `configs/selection_repro_mm.yaml` re-runs the
MUTAG and MolMotif cells of the selection arm under today's code, all seven
attributors, so that the paper's primary root is itself reproducible.
Replacing only the six fast attributors was rejected: it would leave
SubgraphX in those blocks scored against the old weights while its siblings
were scored against the new ones, which is the exact comparability defect
`audit.consensus_gate` exists to catch. Until that run lands, every number
drawn from the MUTAG and MolMotif cells of `results/artifacts/selection`
should be read as provisional.

## Two arm subsets disagree about the lead relationship, and it is unresolved 2026-12-20

With the confounded arms excluded, the lead question gives a different answer
from the one it gives on all five arms. On Benzene, FluorideCarbonyl and
MolMotifHard (108 cell runs) the relationship between occlusion faithfulness
and ground-truth localisation is positive and marginally significant —
+0.347 (p=0.038) pooled, +0.558 (p=0.016) on the random split — where on all
five arms it is indistinguishable from zero.

Three things should be said about this plainly.

First, it is **not** an operator effect. The two operators agree to within
0.124 in rho on every split of the clean subset and to within 0.065 on every
split of the full five arms. Whatever the relationship is on a given pool of
arms, both instruments report it the same way. The claim the operator re-run
was built to test survives.

Second, the clean subset is **not** the better estimate. It is three arms
rather than five, chosen by a reproducibility property that has nothing to do
with the science, and n falls from 60 to 36. Treating it as the answer
because it is significant would be selecting a subset on its result.

Third, it is **not** explained. A positive relationship on the three
synthetic-motif-style arms and none across all five is consistent with the
relationship being real but weak and dataset-dependent, and equally
consistent with it being noise at n=36. Deciding between those needs either
the confounded arms re-run against the original checkpoints, or more arms.
Neither has been done. The manuscript reports the five-arm result as the
headline and this subset disagreement alongside it; it does not claim to have
resolved it.

## The ADMET arms have no answer key, by construction 2026-12-20

The three OpenADMET endpoints carry real measured values and no per-atom
rationales, so four of the audit's axes — `gt_auroc`, `gt_auprc`,
`gt_auroc_signed`, `gt_topk` — are unavailable on them and are NaN on all 90
cells. This is checked rather than assumed, because the failure mode is
silent: a loader that quietly invented a rationale would produce numbers that
look exactly like results.

The consequence is that the strongest claim on these arms — that faithfulness
collapses under scaffold shift while accuracy does not — rests on occlusion
faithfulness alone, with no independent check that the attributions were ever
pointing at the right atoms to begin with. An attribution that was wrong on
the random split and stayed wrong on the scaffold split would not show up.
What the result does establish is that the attribution's relationship to the
model changes sharply under shift while the model's predictive quality does
not, which is a statement about detectability and is enough for the
manuscript's use of it.

Obtaining real rationales for real ADMET endpoints remains open and is costed
in `TASKS.md`: matched-molecular-pair-derived atom rationales are the
plausible route, with MolLedger (arXiv:2608.30636) as precedent.

## The label-free detector does not validate, and the search for it was a forking path 2026-12-20

The OpenADMET result invited an obvious next step: if faithfulness collapses
under shift while accuracy holds, perhaps that gap is a label-free warning
that an explanation has gone bad. Tested on the 155 arms that carry an answer
key, it is not. Neither the faithfulness drop, nor the accuracy drop, nor the
excess of one over the other predicts the drop in ground-truth localisation
(rho = -0.006, +0.080, -0.070; all p > 0.32), and the null holds under
fractional as well as absolute changes and within every dataset separately.

Two methodological failures were made and caught in the course of this, both
worth recording because neither would have been visible in the result.

**The normalisation was wrong first.** Changes were initially expressed as a
fraction of the random-split value. Ground-truth AUROC reaches 0.0036 on some
arms, so that turned a move from far-below-chance to merely-poor into a
77-fold "improvement"; 15 of 155 arms had a baseline below 0.1 and 10 had a
fractional change exceeding 1.0 in magnitude. Spearman is rank-based and so
partly protected, but the ranks themselves were nonsense. Absolute differences
are now primary and the fractional form is reported beside them so a
disagreement between the two is visible rather than buried.

**The search was a forking path.** The first pass fixed one faithfulness
metric, found nothing, tried two more by hand, and found `fidelity_ratio`
significant at p = 0.002. Reported as it stood, that would have been a
discovery manufactured by looking three times. The sweep is now exhaustive
over all 13 label-free signals in the audit, with Bonferroni correction over
the 26 resulting tests: 4 are nominally significant at 0.05 and **none**
survives.

The nearest miss deserves its exact numbers rather than a verdict.
`fidelity_ratio` gives rho = +0.247 at p = 0.00196 against a corrected
threshold of 0.00192 — it fails by less than the threshold itself. Arguing
against the correction: the 26 tests are not independent, Bonferroni is
therefore conservative, and the three fidelity-family signals move together
rather than one draw standing alone. Arguing against the signal: rho = +0.247
is roughly 6% of rank variance, and the bar was set before the sweep, not
after. The position recorded here is that `fidelity_ratio` is the candidate
worth testing on data nobody has looked at yet, and that no detector has been
demonstrated.

**What survives of the OpenADMET claim.** The measurement is untouched: top-1
occlusion agreement falls 0.841 to 0.151 on KSOL while r2 falls only 0.484 to
0.434. The inference does not. The gap shows that an attribution stopped
tracking its model; it does not show that the attribution became wrong, and on
the arms where both can be measured the two are unrelated. This is the paper's
own thesis applied to the paper's own proposal, which is the standard it should
be held to.

## The pre-registered test ran on a dataset where its target is unmeasurable 2026-12-21

The out-of-sample test of `fidelity_ratio` completed on CrippenLogP and
returned NOT CONFIRMED. The registered outcome stands, but the more useful
limitation is what the run revealed about the test set, found afterwards and
recorded in `results/POSTHOC_crippen_test.md`.

**Ground-truth AUROC never rose above chance on any arm.** Over 25 arms and
both splits it runs 0.357 to 0.562, median 0.438; **0 of 25 arms** clear 0.60
on either split. The pre-registered target is the *drop* in that quantity
under scaffold shift, so the test correlated its signal against a median
movement of 0.022 in a quantity that sits at chance throughout. A correlation
against noise can neither validate nor refute anything.

This is my omission, not a property of the data that could not be known. The
pre-registration asserted that CrippenLogP "carries exact per-atom ground
truth" — true of the labels — and never asked whether any attributor on any
backbone could recover them. It set a 12-arm floor and a power table, and no
gate on whether the target was measurable at all. **A pre-registration can be
rigorous about everything except the one assumption that matters.**

Two consequences, both stated rather than worked around:

* The honest reading of this test is **narrower than a null**: the question is
  not answered, and the answer is not in these arms. Reporting it as "we
  tested and found nothing" would overstate it in the direction that flatters
  the framework's pessimism.
* The coefficient is strongly negative (two-tailed rho = -0.749,
  p = 1.6e-05; rho = -0.545, p = 0.0048 after centring within backbone). We
  do not interpret it, because section 1 above applies to it too: two
  chance-level quantities computed from the same attribution rankings can be
  coupled by arithmetic rather than by anything about reliability. It is
  recorded because omitting an inconvenient large coefficient is worse than
  reporting one we cannot explain.

`results/PREREGISTRATION_synthetic_transfer.md` carries a validity gate whose
failure makes a run VOID rather than a null. It was written on 2026-12-20,
before this run existed, for a different reason — leakage — and it happens to
cover this failure mode as well. That is luck, not foresight.

## My own pre-registration had an invalid inference rule 2026-12-20

`results/PREREGISTRATION_shapeggen.md` fixed the out-of-sample test before
any data existed, which is the right instinct and does not make the document
correct. Two of its claims were wrong, and Amendment 2 corrects them before
any score was produced. Both errors are mine and both are recorded because a
pre-registration that quietly revises itself is worth less than none.

**The outcome rule licensed a refutation the design cannot support.** The
original said `p >= 0.05` would show the nearest miss "was the luckiest of 13
draws" and that `fidelity_ratio` should be "explicitly withdrawn as a
candidate". A power calculation says otherwise. For the effect actually
predicted (rho = 0.247), a one-tailed Spearman test at alpha = 0.05 has:

| arms | power |
| --- | --- |
| 12 (the document's own floor) | 0.19 |
| 30 (the CrippenLogP run) | 0.37 |
| 50 | 0.53 |
| 101 | 0.80 |

At 30 arms the test is likelier to miss a real effect of the predicted size
than to find it, and the smallest effect it can detect at 80% power is
rho = 0.445 — nearly twice what was predicted. A null is therefore equally
consistent with "nothing is there" and "the predicted effect is there and we
could not see it". **`refuted` is removed from this test's outcome space**;
`scripts/preregistered_test.py` can now return only `confirmed`,
`not_confirmed` or `inconclusive`, and a test enforces that. The null branch
of the manuscript prose says the signal is neither withdrawn nor supported
and prints the arm count that would settle it.

The 12-arm floor was itself unjustified — chosen as a round number for
"enough to compute a rank correlation", not from any power argument. It
survives only as the point below which no coefficient is computed at all.
Worth stating plainly: **no run reachable with this project's out-of-sample
data can reach 80% power.** 101 arms are needed, CrippenLogP admits 30
(5 backbones x 6 attributors on one dataset), and every other molecular
ground-truth dataset is in-sample. That is a limit on the question, not a
limit of this particular run.

**The ShapeGGen audit is larger than Amendment 1 said.** Amendment 1 had
already corrected the original "never audited" claim. Measured precisely:
`results/artifacts/audit` holds 14 ShapeGGen cells (1 backbone x 7
attributors x 2 nominal splits) at 50 molecules each. ShapeGGen had already
been dropped as a test set over its degenerate scaffold split, so this does
not change the design, but the record should be accurate about scale.

**Disclosed peek.** Establishing the above meant reading `gt_auroc` on all 14
of those ShapeGGen cells on both nominal splits. No `fidelity_ratio` was read
on them and no correlation of any kind was computed. ShapeGGen is not the
test set, so the CrippenLogP test is untouched — it is disclosed because a
pre-registration that discloses only the harmless peeks is not one.

**Credit where due:** the invalid outcome rule was caught by a reader of the
pre-registration, not by this build, and it was caught before any
out-of-sample score existed. Three earlier entries in this file record
corrections that arrived only after a number had been published.

## The committed MUTAG/MolMotif numbers are proven irreproducible, and SubgraphX cannot be restored 2026-12-20

The replacement run (`configs/selection_repro_mm.yaml`) settles the diagnosis
and raises a second blocker.

**Settled: today's code is self-consistent and the committed arm is the
outlier.** The run produced 72 cell runs — MUTAG and MolMotif, six
attributors, two splits, three seeds. Compared on ground-truth AUROC against
the two existing roots:

| comparison | identical | max absolute difference |
| --- | --- | --- |
| re-run vs `selection_delete` | **72 / 72** | **0.000e+00** |
| re-run vs committed `selection` | 2 / 72 | 4.98e-01 |

Two runs made independently under today's code agree bit for bit; the
committed arm disagrees with both. Taken with the earlier findings — that
training is byte-reproducible within a process, and that the committed
checkpoint store matches no cell of any committed arm — the conclusion is no
longer an inference. **The committed MUTAG and MolMotif numbers cannot be
reproduced; the current ones can.**

**New blocker: SubgraphX is unavailable on this toolchain.** All 12 SubgraphX
cells failed with `No module named 'dig'`. DIG (dive-into-graphs) installs
only with `--no-deps` — it pins a `typed-argument-parser` that no longer
builds against modern setuptools — and then fails at import because it needs
`torch_sparse`, for which no wheel exists: the PyG wheel index stops at torch
2.9.1 and this environment runs torch 2.11.0 on Python 3.13. PyG itself has
dropped the dependency (`WITH_TORCH_SPARSE = False`) and supplies its own
`SparseTensor`.

Patching DIG's import to use PyG's `SparseTensor` was considered and rejected:
it would alter, unverifiably, what SubgraphX computes, and a repaired
attributor that silently differs from the published one is worse than a
missing one.

**Consequence, stated plainly.** The committed `selection` arm carries
SubgraphX results, so DIG was installable when that run was made and is not
now. Those SubgraphX cells are therefore not reproducible on this toolchain
either, and cannot be regenerated to sit beside the 72 that are. The arm was
*not* landed: `scripts/land_arm.py` refuses it, correctly, because replacing
six of seven attributors would leave SubgraphX in those blocks scored against
the old weights while its siblings were scored against the new ones — the
exact comparability defect `audit.consensus_gate` exists to catch.

So the MUTAG and MolMotif cells of `results/artifacts/selection` remain
**provisional**, and now for a reason that cannot be cleared by running
longer. Resolving it requires one of: pinning a toolchain on which DIG
installs (a torch ≤ 2.9 environment), dropping SubgraphX from the attributor
set for every dataset rather than two, or reporting the arm as six
attributors with SubgraphX disclosed as unreproducible. That is a decision
about the paper's scope, not a defect to be fixed silently, and it is left
open in `TASKS.md`.

The 72 reproducible cell runs were not committed: they regenerate in roughly
18 minutes from the committed config with

    cd <empty dir> && ln -s <repo>/data data && ln -s <repo>/configs configs
    PYTHONPATH=<graphxai>:<repo> python -m molsanity.run_all \
        --config configs/selection_repro_mm.yaml

which is cheaper than storing 15 MB of partial arm, and keeps the repository
free of an arm our own landing checks reject.

## One selection result is significant one-sided and not two-sided 2026-12-21

The paired selection tests are now reported both ways, each Benjamini-Hochberg
corrected over its own family of 26 (`\nSidedFdrSigTwo`, `\nSidedFdrSigOne`,
`\sidedMoveQTwo`, `\sidedMoveQOne` in `paper/generated/macros.tex`). Twenty-five
of the 26 are significant at q <= 0.05 under either sidedness. One is not:
**Fidelity+ on MolMotif/GINE in distribution**, at q = 0.091 two-sided against
q_1 = 0.046 one-sided.

A one-sided test is defensible here — the ground-truth-best attributor is best
by construction, so the direction in which the metric's pick beats it is empty —
but a result that crosses a conventional threshold on that modelling choice
alone should not be read as established. The manuscript reports it and flags it;
the selection argument is built on the 25 that do not depend on the choice.

The related thing worth stating plainly is that the manuscript's **earlier**
treatment of this question was wrong, not merely incomplete. It instructed the
reader to halve every two-sided p. That is the correct transformation only where
the observed effect runs in the hypothesised direction; where it does not, the
one-sided p is 1 - p/2 and approaches 1, so the instruction would invert the
verdict. On these data the effect does run in the hypothesised direction in all
26 tests, so a reader who followed the instruction would have got the right
answer — by luck, not by construction. The one-sided values are now computed
rather than derived.

## What the sidedness check does not cover 2026-12-21

Only the selection tests — the paired per-molecule comparisons between a
faithfulness metric's pick and the ground-truth-best attributor — were
recomputed both ways. The other paired tests in the paper (attributor-versus-
attributor contrasts, the independent-versus-shift comparisons, the occlusion
contrasts) remain two-sided and have not been checked for the same thing. Their
hypotheses are mostly non-directional, which is why they were two-sided to begin
with, but "mostly" is an argument and not a measurement, and no count stands
behind it.

## The attention attributor covers two backbones of five 2026-12-21

`molsanity.attributors.attention.AttentionAttributor` reads the coefficients an
attention-based encoder already assigns to its own edges. Measured with PyG's
own message-forward hook, GAT and AttentiveFP emit coefficients and GCN, GINE and
MPNN emit none, so the attributor refuses on three of the five backbones in this
study and the cell is recorded as skipped.

The consequence for any table including it: a column mean over this attributor
is a mean over **attention architectures**, not over the matrix, and a
comparison between it and a gradient or mask method is unbalanced in the
backbones each covers. `molsanity.attributors.BACKBONE_RESTRICTED` names the
restriction so a report can state it rather than leave a hole.

**Updated 2026-12-22: the arm has now been run** --- 60 cell-runs, 60 landed,
reported in `results/ATTENTION_ARM.md`. What remains limited is the coverage,
not the evidence: the restriction to GAT and AttentiveFP stands, so the result
below is a statement about two attention architectures on five datasets, and
the arm cannot say whether an attention-emitting backbone outside those two
would behave differently.

Two further limits on reading that arm. First, the earlier standalone probe
quoted a node ground-truth AUROC of 0.737 on one MolMotif/GAT checkpoint; the
run measures 0.749--0.756 for MolMotif/GAT, so the probe was representative
*of that cell* and badly unrepresentative of the arm, whose median across all
60 cells is 0.496. A single-cell validation is not a sample. Second, the arm
establishes no mechanism: attention is normalised over a neighbourhood and is
one factor in a product, so a low weight on an atom does not entail that the
atom is unused downstream. That is a plausible account of the chance-level
scores and it is untested here.

## Attention is unsigned, and the motif score is still node-only 2026-12-21

Two parts of R1.4 remain open after adding this attributor. First, attention
says where a model looked and never in which direction what it found pushed the
prediction, so the attributor contributes nothing to the signed-attribution
axis and is recorded with `node_attr_signed=None`.

Second, and more bluntly than an earlier version of this section put it, **the
edge half of R1.4 is still open**. The three edge-native adapters -- attention,
GraphMask and PGExplainer -- each compute an edge mask, and each immediately
sums it onto its endpoint atoms to produce the node attributions the audit
consumes. The edge vector is carried on the `Attribution` object and then read
by nothing: a search of the package finds no consumer of
`Attribution.edge_attr` outside `molsanity/attributors/` itself, and the
persisted per-molecule records carry only derived metrics -- no `edge_attr` and
no `node_attr` field exists in them. So equation (motifscore) is node-only, no
published metric consumes an edge attribution as an edge, and the masks are not
even retained for a later offline analysis. Adding them to the records would
bump `AUDIT_SCHEMA_VERSION` and invalidate every cached cell, which is why it
has not been done mid-run rather than why it should not be done.

The post-2021 explainers R1 named individually -- CF-GNNExplainer, RCExplainer,
GSAT, GFlowExplainer, Myerson/MAGE -- are still absent. None ships with PyG, so
each needs a third-party implementation wrapped rather than a one-line adapter.

## PyTDC cannot be installed in this container, so DILI and hERG are frozen 2026-12-21

The DILI and hERG arms were audited in an earlier environment and their results
stand. They cannot be *re-derived* here: PyTDC does not build in this container,
so any new analysis that needs to load those datasets skips them.

The cause is specific and reproducible, not a missing-package accident. PyTDC
ships no wheel for any of its 66 released versions — all 66 are source
distributions — and its `setup.py` fails on this platform with
`AttributeError: install_layout`, an attribute that Debian's patched distutils
supplies and this environment's setuptools does not. Tried and failed
identically: the current 1.1.15 and the older 0.4.17, with and without pip's
build isolation. It is an environment incompatibility rather than a version
choice, so pinning a different release does not help.

What this costs, concretely: `scripts/split_rule_comparison.py` names 17
real-molecule datasets and measures 15, with DILI and hERG recorded as
`DatasetBlocked` in `results/SPLIT_RULES.md` per Hard Rule 4. Two more datasets
would not change that comparison's verdict — the independent MACCS measure
splits 8 to 7 over 15 datasets at an exact sign-test p of 1.000, and two
additions cannot move a result that far from significance — but the denominator
is 15 of 17 and is reported as such rather than as "all datasets".

Anyone reproducing this on a Debian-derived image will likely find PyTDC builds
and the comparison covers 17.

## The FDR family was described as larger than it was 2026-12-21

The selection tests' Benjamini--Hochberg correction is applied over the
selections that carry a $p$-value: 26 of the 30 rows of the selection table.
The other four are selections whose chosen attributor already *is* the
ground-truth-best one, so there is nothing to compare and no test was
performed. `benjamini_hochberg` has always excluded them, on the grounds stated
in its own docstring, so every published $q$-value was computed over a family
of 26.

The table caption and two passages of the manuscript nonetheless described the
family as all 30 selections. The arithmetic was right and its description was
wrong, which matters to a reader who checks a $q$ against the $p$ and the
family size and finds they do not reconcile. All three now quote
`\nSelFamily`, and say why the family is smaller than the table.

This was found while reporting the one-sided tests, not by a review of the
multiplicity section: counting the tests that had both sidednesses computed
gave 26, which did not match the 30 the prose claimed.

## The class-aware split was described as a guarantee 2026-12-21

The Bemis--Murcko scaffold split is called "class-aware" because, after whole
scaffold groups have been assigned to folds, a deterministic pass moves groups
out of train until the validation and test folds each carry every class. That
pass is what keeps AUC defined on the imbalanced classification arms.

The manuscript, `scaffold_split`'s docstring, the comment above the `make_split`
call in `run_all.py`, `paper/OUTLINE.md` and a line in `TASKS.md` all called it a
guarantee: "every fold is guaranteed to contain every class". It is not one. It
is best-effort, and it fails in two ways on the same input:

- A class whose every member sits inside one scaffold group cannot be spread
  across folds without splitting the group. `_ensure_class_coverage` declines to
  split it, `continue`s, and returns a fold still missing that class. Nothing is
  raised and nothing is logged at warning level.
- Only `val` and `test` are repaired, and the groups they receive come out of
  `train`. Moving the last group of a class out of train leaves *train* short of
  a class it had before the pass ran.

`tests/test_split_class_coverage.py` constructs a ten-molecule input that
triggers both at once: the single minority group moves to val, train is left
single-class, and test is left single-class as well.

What is true of this study is the weaker, checkable statement, and that is what
the paper now makes: on the nine classification arms reachable in this
environment (BACE, BBBP, ClinTox, MUTAG, MolMotif, MolMotifHard, SIDER,
SynthMotifs, Tox21), over both split rules and all three seeds, every one of the
162 folds carries every class. BA-2Motifs, Benzene, FluorideCarbonyl and
ShapeGGen could not be loaded here and were not checked. The two smallest arms
are re-checked in CI; the full sweep was run once by hand, on 2026-12-21, and is
recorded here rather than repeated on every commit.

The guarantee is not *made* true, deliberately. A post-condition that raised, or
a repair that also fixed train, would change the realised partitions and
invalidate the cached splits and every checkpoint content-addressed against
them. The claim is corrected to match the code; the code is left alone.

## Two completion claims that the macros could have falsified 2026-12-21

Both were true when written and neither was enforced.

- The coverage paragraph read "\nDone done, none failed, none skipped" with
  `\nFailed` and `\nSkipped` generated, equal to zero, and used nowhere. On the
  first sweep with a failed cell the sentence would have been word-for-word
  identical and wrong. It now quotes both macros, and the "every combination
  completed" verdict branches on a new `\ifSweepComplete` flag computed from the
  same ledger.
- The data-availability statement read "no value in this manuscript is
  transcribed by hand". Two values are: the GPU-versus-CPU GNNExplainer drift of
  0.003--0.012 under Device policy, measured once off-pipeline and recorded in
  `TASKS.md`. `tests/test_paper_checks.py` has allowed them by name since the
  rule was introduced, so the manuscript contradicted the repository's own test.
  The statement now discloses the exception and the test checks that it does,
  and that there is still exactly one source of such values.

## A reviewer comment was carried as unaddressed after it had been addressed 2026-12-21

Reviewer 1's fifth comment asked for the headline selection test --- a
faithfulness-only ranking picks the wrong attributor in 26 of 30 tests --- to be
run separately per seed, on the grounds that the result rests on one seed.

That re-run landed on 2026-12-21 at 02:44. `results/artifacts/selection/` holds
three seeds for each of the ten GINE cells behind the headline table, with the
seed in the records path, and `scripts/selection_rerun.py` asks the selection
test once per checkpoint over it: 78 of 90 per-seed selections are mismatches,
and none of the ten families reaches the same verdict at every tested seed. The
manuscript has reported those numbers since.

`paper/REVIEWS.md` nonetheless carried the comment as OPEN, with the words
"still not run per seed", for fifteen hours afterwards --- including through a
recount of that file's tally the same afternoon. The recount compared the
verdicts with each other and found them consistent. They were consistently
stale. Checking a summary against the thing it summarises is a different
operation from checking it against itself, and only the first would have caught
this.

Two consequences, both now fixed. The row reads PARTLY and names the root that
holds the records. And the per-seed section of the manuscript now says in its
first sentence that it *is* the headline test asked per checkpoint, which it
previously left the reader to work out from the matching cell list.

What remains open in that comment is narrower than the row implied: the
headline table is still computed from the old flat root, where all 186 record
files report `seed=None`, so which seed produced 26 of 30 cannot be recovered.
Recomputing the table on the seeded root would change what the paper leads
with, which is a decision for the author rather than a missing measurement.

One fact worth stating because it was not forced: the per-seed mismatch rate is
87%, which is the pooled table's 26 of 30. The two are computed on different
records roots, and the pooled test averages localisation across seeds before
selecting rather than selecting within each seed, so they could have differed.
The paper reports the agreement behind an `\ifSeedRateMatchesPooled` flag
computed from the counts, not as a sentence that would quietly become false.

## The response letter had drifted from the manuscript 2026-12-21

`paper/body.tex` may not carry a hand-typed statistic: a literal expands
cleanly forever and goes stale in silence, and `tests/test_paper_checks.py`
enforces that. `paper/REVIEWS.md` — the file an editor reads beside the
manuscript — was never held to the same rule. Swept against the generated
macros, seven of its numbers no longer matched:

| claim in the letter | what the macros say |
| --- | --- |
| transport agreement 22 of 120 (18.3%) | 25 of 120 (20.8%) |
| exact binomial p = 0.624 | p = 0.221 |
| seed control 58.7% | 62.0% |
| flagship ties 12 of 16 on occlusion | 8 of 12 |
| test AUC within 0.018 on MUTAG | 0.020 |
| the abstract quotes the homogeneity power | it does not, since the rewrite |
| R1.5 "still not run per seed" | run on 2026-12-21, reported in §5.3 |

Every one had been right when written. The crossed grid gained a third seed,
GraphMask was revalidated, the abstract was restructured, the per-seed arm
landed; the manuscript followed each time because it reads macros, and this
file did not because it reads nothing.

`tests/test_reviews_numbers.py` ports the rule: every decimal literal in
`REVIEWS.md` must be a value some macro holds or be allowlisted with a reason,
the counted claims are asserted individually against their macros, and the
claim about what the abstract contains is checked against `abstract.tex`.

### And one of the seven was not stale at all

The letter said PGExplainer "ranks last of six on GINE (0.409)". That was
corrected to GAT (0.441) to match `\transportSwingWorstBackbone`, and then
changed back, because the macro was the thing at fault.

PGExplainer ranks sixth of six on GINE, GAT *and* MPNN. `make_tables.py` broke
that three-way tie with `max(rank, key=rank.get)`, which returns whichever
backbone the dict listed first — GAT, the backbones being sorted
alphabetically. So the manuscript named GAT as the attributor's worst cell
while its genuinely lowest score, 0.409, sat on GINE: the one backbone the
surrounding argument is about, and the one whose ordering a reader was supposed
to be misled by. The tie is now broken on the score. The published sentence
reads "6 of 6 on GINE (0.409)", which is both the extreme case and the one that
carries the point.

The lesson is narrower than "check the letter against the paper". Checking a
summary against a generator finds disagreements; it does not say which of the
two is wrong.

## The repository's front page quoted a run the paper disowns 2026-12-21

`README.md`'s headline section took its numbers from `configs/matrix.yaml`, an
early reduced-budget run. A parenthetical said so, which was honest as far as it
went. But that is the run earlier sweeps carried failed rows forward from, and
the manuscript's coverage paragraph exists partly to say that no number in the
paper comes from it. A reader landing on the repository therefore met figures
that contradict the manuscript, with one clause of explanation.

Some had drifted a long way. On MUTAG · GINE in distribution the README gave
GNNExplainer's ground-truth localisation as 0.49 where the sweep gives 0.858,
and described Saliency and InputXGradient as *faithful* at occlusion 0.38 and
0.40 where both are anti-faithful at about −0.2 — a sign error in the front
page's own worked example. The backbone bullet gave Integrated Gradients
running GINE 0.54 → MPNN 0.36 → GCN 0.20 → GAT/AttentiveFP ≈ 0.13; the crossed
grid gives 0.853, 0.755, 0.658, 0.717 and 0.720.

One error was arithmetic rather than stale. The faithfulness-versus-correctness
bullet averaged ρ over the three ranking metrics and reported +0.20 → −0.24.
The in-distribution mean is right; the shift mean of −0.643, −0.321 and 0.036 is
−0.31. The README now quotes the three metrics separately, which is what the
macros hold, so there is nothing left to average by hand.

The section also quoted an across-seed spread for the occlusion reversal
(+0.36 ± 0.19 → −0.66 ± 0.09) that no committed artifact carries. It is removed
rather than re-derived, with a pointer to `results/SEED_VARIANCE.md`.

A README cannot expand a LaTeX macro, so its numbers will always be typed by
hand. `tests/test_readme_numbers.py` is the next best thing: every value the
headline section quotes is checked against the macro that generated the
manuscript's copy of it, and the superseded phrasings are pinned so they cannot
return.

## What the pooled selection result does and does not cover 2026-12-21

§5.6 now leads with 348 of 450 per-seed selections pooled over five backbones.
Four things that figure does not say.

* **It is not five backbones per dataset at full depth.** The two roots were run
  for different purposes and the pool is their union, not a crossed design. Each
  (dataset, backbone, split) cell carries three seeds, but SubgraphX was dropped
  from the GINE root to level the attributor pool, so the pooled result tests a
  six-way choice that the GINE root alone could have tested seven ways. The
  seven-way GINE figure (78 of 90) is still the one Table 5 is built from.
* **It is a rate over families, not over molecules.** A family that mismatches
  on all three ranking metrics contributes three, and the metrics are correlated
  within a family. Benjamini--Hochberg over the pooled 450 controls the false
  discovery rate, not that dependence.
* **The seed count is three, and 0 of the 50 multi-seed families agree across
  them.** That is the paper's point, but it also means a per-family verdict from
  this evidence is not reportable --- only the rate is.
* **Table 5 and Figure 5 remain on a root whose seed is not recorded.**
  Recomputing them on the seeded root is still open (R1.5 in `paper/REVIEWS.md`)
  and is the author's call, because it would change the numbers in a published
  table rather than add to them.

The widening lowered the headline from 86.7% to 77.3%. It is recorded here as
well as in `PROGRESS.md` so the change is visible as a weakening of the claim,
which is what it is.

## RESOLVED: the four unreproducible selection cells have their weights back 2026-12-23

Raised 2026-12-21, resolved by work done since. The attention audit arm trained
GAT and AttentiveFP on Benzene and FluorideCarbonyl, and
`results/artifacts/checkpoints/` now holds `gat`, `attentivefp` and `gine` for
both datasets. The pooled selection result is reproducible from committed
weights after all.

Kept as a resolved entry rather than deleted, because the original claim was
published in earlier commits and a reader who saw it should be able to find out
what happened. `tests/test_selection_pooled.py` checks the record against the
disk in both directions, which is how this was caught: it fails if the weights
are missing and the file is silent, AND if the weights are present and the file
still says they are gone.

## The real-molecule detector test is void, not answered 2026-12-22

Pre-registration 3's validity gate failed on LogD: 10 of 20 arms had a target
recoverable at the 0.60 floor on the control split, against the 12 required.
KSOL passed at 20 of 20. The run is therefore **void** and the detector
question on real molecules is **open**, not answered either way. Details in
`results/MMP_SHIFT_TEST.md`.

The run did produce a coefficient, ρ = +0.389 at one-tailed p = 0.0066 over 40
arms, in the registered direction and larger than the registered prediction.
Nothing is claimed from it and it must not be revived. Half the LogD arms had
no readable target, so that coefficient is partly a correlation between a real
signal and noise, and no amount of later argument changes which arms those
were.

Three repairs were available after the fact and all three are refused for the
record, because a reader should be able to see that they were considered:
lowering the 0.60 floor (Amendment 2 fixed it in advance and foresaw this
failure, so moving it now is the exact degree of freedom the document
prevents); restricting to KSOL (no per-endpoint secondary analysis was
pre-specified, and choosing the endpoint that passed after seeing the pooled
coefficient cannot be distinguished from choosing the endpoint that rescues
it); and unpooling seeds to reach the arm count (arms from the same
backbone/attributor at different seeds share a dataset, split and
architecture). The KSOL-only coefficient has deliberately **not** been
computed.

`results/PREREGISTRATION_4_DRAFT_endpoint_expansion.md` costed the alternative
--- buy more endpoints, retest properly --- and the author declined it on
2026-12-22. That decision leaves this limitation standing rather than resolved.

## Attributor rankings do not transfer between endpoints 2026-12-22

Measured twice on 2026-12-22, from opposite directions, and it qualifies every
attributor comparison in this work.

On the matched-pair key, the gradient attributors' ranking **reverses** between
endpoints: IntegratedGradients is the strongest of them on KSOL, LogD and MLM
CLint (median 0.655) and the weakest on HLM CLint (0.410, above the floor on 1
checkpoint of 6), while Saliency and InputXGradient invert that order. All five
attributors read the same six checkpoints per endpoint, so the reordering is
not explained by model quality.

On the synthetic ground-truth datasets, attention's agreement with ground truth
is erratic across datasets --- chance overall, inverted on MUTAG, genuinely
good on MolMotif/GAT --- where the gradient attributors' is consistently high.

A third instance arrived the same evening, on Caco-2 Efflux: GuidedBackprop
clears the floor on 6 of 6 checkpoints at 0.678 while IntegratedGradients
inverts at 0.261, on those same six checkpoints. And a fourth, from the
candidate measurement: Deconvolution is the best single attributor on HLM CLint
at 0.778 and falls to 0.596 on Caco-2 Papp A>B.

The consequence for this paper and for the field: a ranking of attributors
established on one dataset or one endpoint is a property of that dataset or
endpoint, not of the attributors. Every such ranking we report is scoped to
where it was measured, and the tables should be read that way. We do not know
how far this generalises, only that two independent probes found it rather than
not finding it.

## The real-molecule question, as a progression 2026-12-23

Rewritten from "a replacement test is not purchasable", which stated an
endpoint without the path to it. The author's objection was precise and
correct: each time this file called something a limit, the limit turned out to
be the edge of what had been checked, not the edge of what exists. Twice that
happened inside two days -- "not purchasable" preceded measuring two more
attributors, and "the pool is exhausted" preceded probing Caco-2. So the
record is now the sequence of attempts, and the last line names a checked next
step rather than an assumption.

**1. A computed key.** Crippen's atomic logP decomposition: exact per-atom
ground truth on real molecules, no annotation, no assay. The attributors
barely beat a constant-sign baseline on it, and it is a calculation rather
than a measurement.

**2. Planted motifs, where the cause is ours by construction.** If the
instrument cannot be validated where the answer is certain, nothing else is
worth trying. It can: 120 arms, rho=+0.286, p=0.0008, power 0.86. This
establishes the instrument, not the chemistry.

**3. A real-molecule key from measured data.** Matched molecular pairs need no
new experiment. Built it, pre-registered the test, and it came back VOID --
the validity gate failed on LogD, 10 of 12 arms measurable against a floor of
12.

**4. A clean replacement.** KSOL and LogD are spent once their pooled
coefficient has been seen, so six endpoints were probed for one never scored.
HLM CLint clears at 0.607, Caco-2 Papp A>B clears best of anything measured at
0.767, Caco-2 Efflux does not at 0.523.

**5. More attributors, to buy arms rather than endpoints.** Rule fixed before
the numbers existed. GraphMask inverts on both clean endpoints; Deconvolution
is the best single attributor on HLM CLint at 0.778 and misses the floor on
Papp by 0.004.

**6. Where it rests.** Two clean endpoints, four gradient attributors, five
backbones: 40 arms, power 0.456 -- the same size and power as the void test.

**7. What would move it, checked rather than assumed.** Not a laboratory. The
matched-pair key is built from measurements that already exist and no step
above needed an experiment. What it needs is more compound sets measured on a
single protocol -- the shape this dataset supplies and nearly exhausts, at
nine endpoints of which six are probed and two are clean.

Public repositories hold more of that shape, and on 2026-12-23 this was
verified rather than hoped for. ChEMBL is reachable from this environment, and
bulk volume is the wrong thing to count: a 5,000-activity sample of LogD
spreads over 590 assays whose largest holds 153 compounds, which would yield
few same-assay pairs. The usable shape is the large single-protocol
deposition, and those exist -- the AstraZeneca ADME release carries
CHEMBL3301363 (logD, 4200 compounds), CHEMBL3301364 (solubility, 1763) and
CHEMBL3301370 (human liver microsomal clearance, 1102), each comparable to the
endpoints used here.

**It was then run, on 2026-12-23, and it failed.** Full report in
`results/CHEMBL_AZ_PROBE.md`. The three assays were fetched, their scale
committed beforehand, and the key built with `scripts/mmp_key.py`'s own
`build` so they met exactly the pairing rules every reported endpoint met. AZ
Solubility and AZ HLM CLint label NO atoms -- the MGMB outcome, no key at all.
AZ LogD7.4 labels two molecules, against twenty-four for this project's LogD.

The reason is the useful part and it is not volume: that assay has 4195
compounds, comparable to the endpoints that worked. OpenADMET yields about
twelve matched pairs per compound; the AstraZeneca release yields about one.
Congeneric series are what a matched pair needs, and a corporate collection
release is diverse by design. So more data of that kind makes it no better.

What the test actually needs is a corpus that is single-protocol, congeneric
AND large, and those three pull against each other. OpenADMET is close to
unique in being all three.

**That conclusion was tested on 2026-12-23 and is wrong.** See
`results/CONGENERIC_SEARCH.md`. Congeneric single-protocol corpora are
abundant: three sampled targets returned 551, 481 and 413 assays, and the
largest (CHEMBL3706088, PI3K-alpha IC50, 574 usable compounds) screens at 34.0
matched pairs per compound against OpenADMET's 7.05. It labels ZERO molecules.

The diagnosis inverts: AstraZeneca's atoms had too few pairs (950 "too few"
dominates for PI3K-alpha versus 8073 for AZ), while PI3K-alpha's 2874 atoms
are AMBIGUOUS -- plenty of pairs that disagree in sign. Density cures the
first and worsens the second.

So the constraint is the ENDPOINT, not the corpus. A key can label an atom
only where its effect has a consistent sign across contexts, i.e. where the
property is near fragment-additive. The endpoints measured here fall in that
order: LogD 24, KSOL 19, Caco-2 Papp 17, Efflux 4, HLM 3, MLM 1, MGMB 0,
PI3K-alpha pIC50 0. Read after the fact, so a hypothesis rather than a law --
but it explains every result obtained and predicts that more corpus hunting
is wasted effort.

Biogen's public ADME set was also screened: 0.14 pairs per compound, fifty
times below OpenADMET. Not pursued further.

Recorded and NOT acted on: the key demands unanimity of direction across an
atom's large-change pairs, and a majority rule would label more atoms, with
2874 ambiguous atoms available in PI3K-alpha alone. Changing the rule now,
having seen that the strict one yields nothing here, would be choosing a rule
for the result it gives. It belongs in a pre-registration on endpoints not yet
looked at. That is a sharper account of why this question
stays open than "we ran out of endpoints", and it gives anyone repeating the
attempt a cheap screen: measure pairs per compound first, and below roughly
ten the key will not label enough molecules to score.

Two further sources were checked and not pursued, recorded so the next person
does not repeat them: ChEMBL's bulk LogD (5000 activities over 590 assays,
largest 153 compounds -- volume without single-protocol concentration), and
the HuggingFace `yhqu/matched_molecular_pair` set (no assay provenance, so it
cannot support a measured key). Polaris returned nothing to the anonymous
listing used; that is a gap in what was checked rather than a finding.

The original wording of this step follows, kept because it was written before
the result and should not read as though it anticipated it.

That was a named next step, not a result. Whether those keys are recoverable is
the same question the probes answer one endpoint at a time, and it can fail
the same way: HLM CLint and Caco-2 Papp cleared, Caco-2 Efflux did not. Two
cautions on reuse: AstraZeneca logD is a different laboratory and protocol
from this dataset's LogD, but a reviewer may still regard the endpoint TYPE as
compromised by our having seen a pooled coefficient on it, and that should be
settled in a pre-registration rather than after the fact.

**A separate question needs a laboratory, and the paper no longer depends on
it.** Whether a benchmark's label is the real cause -- as against a model
learning a correlated shortcut -- cannot be settled by deleting atoms from an
existing molecule. It needs an intervention on the chemistry, or a generating
process one controls, which is what the synthetic arms are. See the entry on
the validity gate not assigning fault.

## A replacement real-molecule test is not purchasable at better power 2026-12-22 (superseded by the entry above, kept for the record)

Recorded so the void is not mistaken for an unexamined dead end. After
Pre-registration 3 came back void, four cheap probes asked whether a clean
replacement could be built. KSOL and LogD are unusable because their pooled
coefficient has been seen.

What the probes found. HLM CLint clears the floor (0.607). Caco-2 Papp A>B
clears it best of anything measured (0.767). Caco-2 Efflux does not (0.523).
Deconvolution clears on HLM CLint (0.778) and misses on Papp by 0.004 (0.596),
so it is out of a uniform arm set. GraphMask inverts on both (0.336, 0.391).

That leaves four gradient attributors over five backbones and two endpoints:
**40 arms, power 0.456** -- the same size and the same power as the test that
came back void. About a day and a half of training to re-run the same gamble
with cleaner provenance, and it could come back void again if any arm's key is
unreadable on a backbone other than the GINE the probes used.

Two endpoints remain unprobed, MPPB and MBPB, at 24.4% and 18.3% coverage.
They are the smallest columns in the dataset (1,302 and 975 molecules) and
Caco-2 Efflux has just demonstrated what happens when a model has too little to
learn, so a third clean endpoint is possible but not likely. They were not
probed.

The limitation this leaves is the honest one: the detector is confirmed on
synthetic data, open on real molecules, and the open state is not for want of
looking. The cost of closing it has been measured rather than guessed.

## Two mask-learning attributors invert the matched-pair key 2026-12-22

GNNExplainer inverts it on four endpoints of four. GraphMask inverts it on both
endpoints it was measured against. Both are mask-learning methods; the four
gradient attributors do not do this. In both cases `n_undefined` is 0 on every
arm, so each produced a real, varied mask and ranked the key's atoms below the
molecule's other atoms -- distinct from the degenerate-mask artefact that
affected the first version of `results/MMP_RECOVERABILITY.md`, which was a
missing `task` argument.

No mechanism is claimed and none is tested. Two methods of one family on
regression heads is a pattern worth reporting and is not evidence about
mask-learning methods in general, about classification heads, or about either
method outside this key.

## The validity gate does not say whose fault a disagreement is 2026-12-23

Raised by the author while reviewing the TOC graphic, and it is a real gap:
the manuscript said "the key is often wrong", which attributes fault that the
measurement does not establish.

What the gate measures is whether removing the key's atoms moves a trained
model's prediction more than removing everything else does. When it does not,
two readings stay open and this work does not choose between them:

1. the benchmark's label is a poor account of what drives the task, or
2. the label is chemically correct and the model has learned a shortcut that
   correlates with it.

Separating them would require an intervention on the data-generating process
-- training on data where the labelled substructure's influence is known and
controlled -- not an intervention on the molecule, which is all occlusion can
do. No experiment here attempts it, and the synthetic arms do not settle it
either: there the planted motif IS the generating cause by construction, so
they establish that the instrument works, not that a real benchmark's label is
the real cause.

The paper's argument does not need the question settled, and the text now says
so explicitly. The claim is about what a benchmark SCORE measures. If the model
does not use the labelled atoms, an attribution that faithfully reports what
the model does use scores badly and one that points at the label scores well --
under either reading. So the benchmark ranks attributors by agreement with the
label rather than by fidelity to the model. That a shortcut-learning model may
deserve distrust is a separate finding about the model, and not a reason its
explanation should be graded against atoms it never consulted.

What this costs: we cannot say that any particular benchmark's key is
chemically mistaken, and the manuscript no longer says it. MUTAG's nitro
rationale is well supported in the toxicology literature; nothing measured here
contradicts it. What is measured is that several trained models do not read it.

## The reliability signal has no validated real-molecule transfer 2026-12-23

Pre-registration 5 tested whether the signal's degradation predicts loss of
ground-truth localisation on 95 experimentally annotated molecules, at 125 arms
and power 0.873. It returned not confirmed: rho = +0.136, one-tailed
p = 0.0646.

The descriptive follow-up explains why the test could not have resolved the
question either way. Ground-truth localisation sits at chance across all 250
cell-runs (mean 0.490, 95% CI [0.472, 0.508]), so there was no localisation to
lose and the correlation had nothing to track. The clearance models do not rest
their attributions on the annotated atoms.

Consequences, stated plainly:

- The claim that the signal works where ground truth is planted by
  construction stands, unchanged.
- The claim that it transfers to real molecules is **not supported**. It now
  has a powered null and a measured mechanism behind it rather than silence,
  which is an improvement on not knowing, but it is not support.
- Three real-molecule routes have now failed for three distinct reasons:
  matched pairs on measured endpoints (void key), congeneric potency corpora
  (no atom resolves), and site-of-metabolism annotations (readable key, but the
  model does not use it). The common requirement these expose is that the key
  must name atoms the model's own target depends on.
- One attributor, GNNExplainer, is systematically anti-localising on this task
  (0.308, 0 of 50 cell-runs above chance) while scoring 0.858 on MUTAG.

### A partial mechanism for the GNNExplainer reversal — 2026-12-24

Updating the line above, which previously said no explanation was offered.

A ring-membership ranking of atoms -- no model, no attribution -- scores 0.303
against the metabolism key and 0.128 against the activity-cliff key
(`scripts/key_geometry.py`, `results/KEY_GEOMETRY.md`). GNNExplainer's measured
means are 0.308 and 0.158. On both real-molecule keys its localisation lands
close to what a scaffold-first ranking would score, which is consistent with a
method that returns connected subgraphs on molecules whose connected
substructures are rings.

What this is not:

- It is **not** a demonstration that GNNExplainer's rankings are ring
  membership. These are means over cells, not a comparison of rankings. The
  per-atom attributions are not persisted, so the direct test cannot be run
  from the existing artifacts; it is listed in `TASKS.md`.
- It is **not** a general property of the method. On MUTAG the same ranking
  baseline scores 0.034 -- no labelled atom lies in a ring -- and GNNExplainer
  scores 0.858. A peripheral key does not have to defeat it.
- It is therefore **not** grounds for discounting a low score on a real key.
  Geometry can depress a score; it is not sufficient to, and the synthetic rows
  of the same table are what show that.

The honest summary is that the reversal is a property of this attributor on
these two keys, with a plausible and partly measured mechanism, and that the
mechanism is not established.

## The same hypothesis has now failed two pre-registered tests at adequate power 2026-12-24

Pre-registration 6 (activity cliffs) returned NOT CONFIRMED: Spearman +0.044,
one-tailed p = 0.314, 125 arms, power 0.873 against the predicted rho = 0.247.
Pre-registration 5 (site of metabolism) returned +0.136, p = 0.065, at the same
arm count and power. Pre-registration 4 (CrippenLogP) returned not confirmed on
a target later shown to be unmeasurable.

`refuted` is not an available outcome and is not claimed. But the honest
statement of where the central proposal stands is this: **the hypothesis that a
drop in `fidelity_ratio` predicts a drop in ground-truth localisation has been
tested three times against real per-atom keys, with adequate power on two of
them, and has not been confirmed once.** The paper should not present it as a
validated detector. Each test has a stated reason why it may not have been a
fair test — a key at chance, a model-key mismatch, arms below the ordering
floor — and all three reasons are real. They are also, taken together, the
pattern a hypothesis produces when it is false.

### What the activity-cliff run adds that the earlier two could not

Three things, all measured:

**1. Localisation on this key is below chance, by a pre-declared measurement.**
Mean `gt_auroc` 0.397, 95% CI [0.374, 0.419], excluding chance from below. The
level was declared in the pre-registration rather than computed after the null,
which is the fix applied after Pre-registration 5 had to report it post hoc.

**2. Thirty of 125 arms sit below the ordering floor.** On those the retained
pair set is not enriched and the localisation figure carries no evidence. They
are counted, not filtered. This is the first of these runs that can say *which*
arms failed to constitute a test, rather than suspecting afterwards that some
did.

**3. The backbone matters more than the attributor, and the one positive case
breaks on the fifth target.** AttentiveFP leads on four of five targets with
every gradient cell above chance, then falls to 0.445 on CHEMBL264_Ki with GINE
above it. Five targets is five independent units, so four-of-five is four-of-
five and the failure is not distinguishable from noise around a true effect.
The shuffled-key control that would separate a real architecture effect from a
gradient-extraction artefact is **not run** and is recorded as owed in
`TASKS.md`. Until it is, the AttentiveFP result is not evidence of anything
beyond itself.

### A disclosure about how this result was watched

Five interim looks were taken and all five are recorded in
`results/PREREGISTRATION_cliff.md`, including one taken on a half-complete
group because a watcher script reported success on timeout. Nothing in the
design, signal, direction, alpha or either floor was changed at any look, and
the analysis script was written before the sweep finished. Two claims made in
those looks were wrong and were corrected in the same file rather than
replaced: "no overlap between AttentiveFP and the other four backbones", which
held only of means, and a later judgement that the AttentiveFP effect "does not
survive", which under-weighted the consistency statistic. Both corrections
remain visible above their originals.

### The shuffled-key control, and what it leaves open 2026-12-24

The control owed above was run on three arms and the artefact is excluded: on
AttentiveFP/CHEMBL214_Ki no permuted key in 80 runs reached the real score, and
the procedure returns the opposite sign on a weak arm and nothing on the arm
where AttentiveFP failed. That is as much as a permutation control can give.

What it does not give, and the paper must not claim: it does not show that the
model uses the labelled atoms. Permuting moves the labelled atoms' structural
position as well as their identity, so a collapse to chance is equally
consistent with the attribution tracking no fixed structural property at all.
Separating those two would need a key permuted *within* a structural stratum —
labelled atoms exchanged only with atoms of the same degree and ring
membership — which is not implemented. Recorded as open rather than done.

Nor does the control rescue the pre-registered hypothesis. It validates one
measurement on one arm. The detector still failed three times.

### I read the GPS arm too early, for the third time 2026-12-25

At 25 of 50 cells the GPS arm had two complete targets, on which GPS scored
0.541 and 0.586 against 0.256–0.382 for all four message-passing backbones. I
reported that as attention doing real work and generalising beyond one
architecture, and said it closed the hole R1.4 leaves open.

The complete five-target arm does not support that. GPS pools at 0.483 with a
95% interval of [0.443, 0.523], which includes chance; it beats all four
message-passing backbones on two of five targets, not five; and on CHEMBL264_Ki
it is the lowest of all six backbones at 0.317. The two targets I happened to
read first were the two it does best on.

This is the third time in this session that I have drawn a conclusion from a
partial sweep and had to withdraw it — the same error as the third and fourth
interim looks at Pre-registration 6, which is why those looks are disclosed in
`results/PREREGISTRATION_cliff.md` rather than quietly amended. The cost is not
the wrong intermediate claim, which costs nothing once corrected. It is that
anyone reading only my interim summary gets a finding the data do not carry.
Partial sweeps in this project are not random subsets: cells run in target
order, so the first-completed targets are a fixed, arbitrary subset, and
differences between targets here are larger than differences between backbones
within a target.

The corrected reading is in RESULTS.md and is, if anything, the stronger result
for the paper: localisation does not travel with architecture family. But it was
reached by the sweep finishing, not by my reasoning, and the arm was never
powered for a GPS-versus-AttentiveFP contrast in the first place — five targets
is five independent units whatever the cell count says.

### The audit crashed on Windows for an encoding default, not a bug in the science 2026-12-26

Every attempt to run the fingerprint sweep on a Windows GPU box died within
seconds of launch, always at the same place: `reporting.py::_parse_existing_rows`
calls `path.read_text()` with no encoding, so Python used the platform default
(cp1252) and raised `UnicodeDecodeError` on the first non-ASCII byte in
`RESULTS.md`. The run had already completed a cell; the crash was in writing the
summary, after the work.

This never appears on Linux, where the default is already UTF-8, so the whole
project carried it invisibly: 70 bare `read_text()` calls and 61 `write_text()`
calls across `molsanity/` and `scripts/`. All are now explicit. Thirteen
multi-line `write_text()` calls are not yet converted and are covered for now by
setting `PYTHONUTF8=1` in the launch environment, which is a mitigation and not a
fix; they are listed in TASKS.md.

Worth recording for its own sake: the failure was silent from the outside. The
process started, logged a clean preflight, completed a cell, and exited non-zero
into a file nobody was reading. A launch that succeeds is not a run that runs,
and three times in one session this was reported as though it were.

### Edge attributions are evaluated on one planted substrate only 2026-12-26

`scripts/edge_attribution.py` answers R1.3 on SynthMotifs, which is the only
dataset in this work carrying per-edge ground truth. Three limits follow, and
none of them is fixed by the result.

**The substrate's edge features are constant.** `edge_attr` is 1.0 on every
edge, which forces Saliency and InputXGradient to identical edge scores. Their
agreement is a property of the dataset. Edge gradients remain informative there
-- GAT reaches 0.881 -- but a substrate with real bond features would test
something stronger, and MUTAG and MolMotif have such features without having
edge labels.

**Backbone and accuracy are confounded.** AttentiveFP's checkpoint scores 0.60
and sits at chance on edges; GINE's scores 1.00 and reaches 0.86. Nothing in this
arm separates the architecture from the accuracy, which is precisely the
confounder R1.6 raises. Matching on accuracy would need checkpoints trained to a
common performance band, which these were not.

**No real molecular edge key was found.** The matched-pair, site-of-metabolism
and activity-cliff routes all produce per-atom labels. None yields per-bond
labels of comparable validity, so the projection result -- that pushing edge
scores onto atoms can move a localisation score by 0.683 and can invert it --
is demonstrated on planted labels and asserted nowhere else.

A fourth point belongs here as a process note rather than a limitation: an
interim reading in this session described gradient-based edge scores on this
substrate as "void". That was too strong, and the correction is recorded in
RESULTS.md beside the result rather than silently applied.

### SynthMotifs' answer key is answered by a ring detector 2026-12-26

`scripts/baseline_floor.py` scores three model-blind baselines against every
loadable per-atom key. RingMembership reaches AUROC 1.000 on SynthMotifs and
degree alone reaches 0.786, because the injected house and cycle motifs are
rings: marking every atom on a cycle reproduces the key exactly.

The consequence is specific and should not be overstated. It does not make any
reported number wrong, and it does not affect the molecule-native keys, where
the best baseline reaches 0.526 (MolMotif), 0.493 (MolMotifHard) and 0.505
(CrippenLogP) --- chance, within a few points, on every baseline.

What it does mean is that a high localisation score on SynthMotifs is not
evidence that an attributor reads the trained model, since a model-blind
heuristic achieves the maximum. Where SynthMotifs appears in this work as the
planted-ground-truth arm of the transfer test, that arm now carries this caveat:
the synthetic end of the correlation is measured on a key a structural baseline
answers, so agreement there is weaker evidence than it appears. The real end of
that test, and the MolMotif arms, are unaffected.

This is the paper's own fourth suitability test turned on its own benchmark, and
the benchmark fails it. We report that rather than quietly dropping the arm:
a framework that proposes a suitability check and then exempts its own datasets
from it would be worth less than the check.

The threshold (0.70) was fixed before any of these numbers existed, and the raw
per-baseline AUROCs are published beside the verdict so a reader who prefers a
different threshold can apply it.

### The fingerprint split rule does not demonstrably reduce leakage 2026-12-26

The fingerprint-clustering split was added to this work in response to earlier
review, and its reported leakage advantage over the scaffold split was measured
with ECFP4 Tanimoto at 0.65 --- the same kernel and threshold the rule clusters
on. `scripts/leakage_independence.py` repeats the comparison under MACCS keys,
an independent notion of similarity.

Under ECFP4 the fingerprint rule leaks less in 15 of 15 datasets (median
advantage +0.109, exact sign test p = 6.1e-05). Under MACCS it leaks less in 7
and more in 6 (median advantage +0.010, p = 1.0). The advantage shrinks in all 15
datasets and reverses sign in 6.

So the general claim --- that this split rule reduces similarity leakage --- is
not supported. What survives is narrower and still useful: the rule partitions by
a stated, reproducible criterion, and the ECFP4 figures are correct for what they
measure. Any sentence implying a general leakage reduction overstates the
evidence, and the manuscript should carry the measure-dependence rather than the
headline.

Neither measure is ground truth, so this does not establish that the rule is
worse than the scaffold split either. A third similarity measure could rank them
differently again. The defensible position is that the comparison is
measure-dependent, which is enough to retire the general claim.

One consequence for the matched attribution comparison across split rules, which
is still running: if the two rules do not differ in leakage under an independent
measure, then a difference in attribution scores between them requires an
explanation other than leakage, and we should not reach for that one by default.

### Checkpoint split and seed provenance is not recorded 2026-12-26

The checkpoint payloads under `artifacts/checkpoints/` store a config hash, test
metrics, temperature and training history, but **no split rule and no seed**. The
same hash (`c4cc6bdaa0dbd4df`) appears under both MUTAG and SynthMotifs, so the
hash identifies the model configuration, not the training partition.

The consequence is concrete. Scoring a split's test partition establishes that
those graphs are held out from *that split*; it does not establish that the
checkpoint being scored was trained on that split's complement. Any held-out claim
resting on these checkpoints carries that gap, and it cannot be closed from the
committed artifacts — only by recording split and seed in the payload and
retraining, or by matching the hash against a run configuration that was never
committed.

This was found while fixing a worse defect in the same arm: the first edge
attribution run scored graph indices 0-199 with no split applied at all, which on
SynthMotifs is 159 training graphs and 17 test graphs under the random split, and
200 training graphs under the degenerate scaffold split.

### Five response-matrix sections were deleted by an edit, and restored 2026-12-26

A commit that described itself as correcting three results also destroyed 179
lines of `paper/RESPONSE_MATRIX.md`, taking it from 408 lines and ten sections to
229 and five. The sections for R2.9d, R2.9c, R1.3, R1.2 and R1.4 were lost.

The mechanism is worth recording because it is a general hazard, not a typo. The
edit located a section with `text.index("## R1.6 ...")` and replaced everything
from there to the next known heading. Two sections carried that exact title, so
the lookup matched the first, and the slice swallowed every section in between.
The corrections that same script had just applied to R1.3 and R1.2 were written
and then deleted in one run, so they never reached the committed file either.
Nothing failed and nothing warned.

All eleven sections are restored, the two R1.6 sections are retitled R1.6a (seed
variation) and R1.6b (matched comparison) so no title is ambiguous, and
`tests/test_response_matrix_integrity.py` now fails if a worked reviewer item
loses its section, if the section count drops, or if two sections share a
heading. The deeper fix -- edit structured documents by parsing them into blocks
rather than by slicing between string offsets -- is a practice, not a test.

### Two edge-attribution figures were computed on orphaned checkpoints 2026-12-26

The edge arm's second write-up reported that projecting bond scores onto atoms
flips a cell from above chance to below it in 10 of 25 cells, with a worst cost of
0.672 AUROC. Both figures were computed against checkpoints committed 2026-07-31,
which predate the partition entering the checkpoint hash and which no current run
would serve.

Re-run against five checkpoints trained on the scored partition and verified by
hash, the figures are **6 of 25** and **0.371**. The direction of the finding is
unchanged -- projection damages localisation and improves it in only 2 of 25 cells
either way -- but the magnitude was overstated, and anyone who independently
verified "10 of 25" against the committed artifact was verifying a number computed
on models whose training partition was unknown.

The provenance gap is closed for this arm only. The other 72 committed checkpoint
files remain unkeyed to any partition; no run would serve them, so nothing
currently rests on them, but they should not be scored by a future experiment
without the same hash check that `scripts/edge_attribution.py` now performs.

### A reported compatibility failure was this project's own harness 2026-12-27

An interim run of `scripts/mage_benchmark.py` reported that Saliency,
InputXGradient and GuidedBackprop all failed with "One of the differentiated
Tensors appears to not have been used in the graph", and that was written up as a
compatibility limit of the backbones under Captum. It was not.

The script shared a single model instance across the whole attributor pool. PyG's
GNNExplainer installs edge masks on the message-passing modules, so every gradient
method that ran *after* it tripped over them. With a fresh model per attributor --
which is what the audit's own `run_one_cell` has always done -- all three run on
all five backbones, and on GAT they are the strongest methods in the pool (0.906,
0.916, 0.911) rather than absent.

The audit's committed results are not affected, because `run_one_cell` builds one
model per (dataset, backbone, attributor). The defect was confined to the new
benchmark script. It is recorded here because the false claim was stated before it
was checked, and because it is a reminder that an explainer which mutates the model
is a hazard this project already documents in `attributors/base.py` for
GraphMaskExplainer and did not generalise.

### The new-explainer comparison rests on an unsuitable key 2026-12-27

The MAGE comparison in RESULTS.md is run on SynthMotifs, whose planted key is
answered perfectly (AUROC 1.000, every backbone) by a ring-membership rule that
never consults the model. The comparison is therefore evidence about
model-dependence and cost, and is *not* evidence about which attributor reads a
model better. Repeating it on a key no trivial baseline solves is outstanding, and
is the honest limit of what R1.2 currently establishes.

### The split-rule attribution comparison cannot isolate partition difficulty 2026-12-27

The matched comparison in RESULTS.md varies the split rule with dataset, backbone,
attributor and seed held fixed, but the two rules necessarily select different test
molecules. A difference between the arms therefore confounds how hard the partition
is with which molecules were scored, and pairing cannot separate them because the
same molecule is generally not in both test sets. The finding is that the rule
changes measured attribution quality -- and changes localisation and faithfulness in
opposite directions -- not that it makes attribution harder.

Two further limits: the 51 pairs span two datasets, five backbones and three seeds,
so they are not independent experiments and the sign-test p values are optimistic;
and the direction-agreement metric was not recorded in these payloads, so the signed
comparison across split rules was not run at all.

### GFlowExplainer is integrated but was never successfully run 2026-12-27

The wrapper exists, imports, and has its safety machinery under test, but no training
run ever completed: two training graphs did not finish within 28 minutes on the
4-core container, after ruling out the MDP construction and the model adapter as the
cost. No GFlowExplainer result is reported, and the integration should not be read as
evidence the method works or does not work on these models -- it was not run far
enough to find out.

The decision not to spend the compute is a judgement, and it rests on the key rather
than the method: the only panel available is one a model-blind ring-membership rule
answers at AUROC 1.000, so a further method scored on it could not be distinguished
from that baseline whatever it returned.

### "Arm" meant three different things, and one headline count was misread 2026-12-27

The manuscript used "arm" for a (dataset, backbone, attributor) combination (the
120 transfer arms), for a dataset (leave-one-out, the pooled macros), and
for a named experiment sweep (the archive), without defining it anywhere. A
definition added earlier in this revision asserted the dataset meaning for all of
them, which was wrong and would have told a reader the 120 arms were
120 datasets. All three are now defined in the Notation section, the
sensitivity check is named leave-one-dataset-out for what it drops, and the arm count
is written out as its product.

The statistical consequence is reported rather than absorbed: the registered
transfer p-value assumed independence the design does not have, and with
4 datasets no dataset-level test on this data could reach it.
The relationship itself survives the re-analysis; its stated precision does not.

### Neither wrapped explainer carries an upstream licence 2026-12-27

Checked, not assumed: at the commits used, **neither** `ngocbh/MAGE`
(`e7c4ba6d714a4f240e03ff5e42b1588e39fa57c9 2024-09-28`) nor `GraphFramEx/graphframex` (`546f8d6f90c82b9e0c086994ec9a2fb96a757a42 2024-04-08`)
tracks any licence file -- 0 of 165 and 0 of 85 tracked files respectively. Code
published without a licence is all-rights-reserved by default, so no redistribution
or derivative-work right is granted by either.

What this does and does not affect:

- MolSanity **does not redistribute** either codebase. What is committed here is
  adapters that import from a checkout the user supplies; `_graphframex_api.py` is
  this project's own adapter, named for the API it targets, not vendored code.
- The paths to those checkouts were hard-coded to this machine, which would have
  made the archive unreproducible for anyone else. They are now read from
  `MOLSANITY_MAGE_REPO` and `MOLSANITY_GRAPHFRAMEX`, defaulting to the old paths.
- Anyone reproducing the MAGE comparison must clone MAGE themselves, and is subject
  to whatever terms its authors set. The same applies to the RCExplainer and
  GFlowExplainer adapters via GraphFramEx.

**For the authors before submission:** this is worth raising with the upstream
authors, since a reader cannot legally reuse those components as things stand. It
does not affect any result in this paper, only the ability of a third party to
re-run two of its comparisons.

## The Benzene results require a GraphXAI source checkout 2026-12-27

`results/baseline_floor.json` recorded four of its nine answer keys as errors
until this date. Three of them, Benzene, FluorideCarbonyl and AlkaneCarbonyl,
failed with `No module named 'graphxai'`: GraphXAI's published wheel omits its
subpackages, so the package installs and does not import. The fourth suitability
check, whether a model-blind rule already reproduces the labels, was therefore
missing on exactly the real-molecule benchmarks a reader would ask about, and
the paper's model-blind finding rested on SynthMotifs alone.

It is now measured. GraphXAI is checked out from source at commit `a11e65f`
(MIT licensed) and put on `PYTHONPATH`:

    git clone https://github.com/mims-harvard/GraphXAI
    PYTHONPATH=<graphxai> python scripts/baseline_floor.py \
        --json results/baseline_floor.json

Every value the sweep had already measured is bit-identical after the re-run,
so this is an addition rather than a revision. Benzene's labels are recovered at
0.803 AUROC by ring membership, above the 0.70 threshold; FluorideCarbonyl's are
not recovered by any rule tried (best 0.497).

Two caveats stand:

- **AlkaneCarbonyl and AZ-SoM are still unmeasured.** Both are named in
  `scripts/baseline_floor.py`'s candidate list and neither is registered in
  `molsanity.data.datasets`, so the sweep cannot load them. This is an
  inconsistency between two lists in this repository, not an upstream block, and
  it predates this entry.
- **The Benzene head-to-head needed new checkpoints.** No committed checkpoint
  was keyed to the Benzene random seed-0 partition, so five were trained with
  `scripts/retrain_for_edge.py --dataset Benzene`. All five verify: the hash in
  each file name is a function of the partition digest. Held-out accuracy ranges
  from 0.85 (GCN) to 1.00 (GINE). They are a different training run from the
  main sweep's and are not interchangeable with it.

## AlkaneCarbonyl was unmeasured because of a missing spec, not a missing capability 2026-12-27

The model-blind floor was reported on six answer keys. One of the three
absentees, AlkaneCarbonyl, was absent for a reason that reflects badly on the
audit rather than on the data: `molsanity/data/datasets.py` has registered its
GraphXAI module since the loader was written, and `molsanity/data/manifest.py`
carried no `DatasetSpec` for it, so `load_dataset("AlkaneCarbonyl")` raised
`KeyError: Unknown dataset`. The sweep recorded that as a blocked cell and
carried on, which is the correct behaviour under Hard Rule 4 and also the reason
nobody looked at it for months: a blocked cell reads the same whether the data
is gated, the dependency is missing, or the audit forgot to register something
it could already read.

The spec is now there and the key is measured: 750 graphs, 375 with a usable
mask, best model-blind AUROC 0.498. Every value already in
`results/baseline_floor.json` is bit-identical after the re-run, so the new
number is an addition and not a revision.

Two caveats stand. AZ-SoM is still not a registered dataset and its floor is
still unmeasured. And MUTAG carries no mask that resolves to single atoms, so
there is nothing for a per-atom baseline to score there; that is a property of
the benchmark, not a gap in this sweep.

## The manuscript could not be built from a clean checkout of its own release tag 2026-12-28

Reproducing the PDF from a fresh clone of `v2.0.0-jcim-revision`, which is the
thing a reviewer or an archive would do, failed. The Supporting Information
stopped on an undefined `\dirArmResidual`.

The cause: `paper/figs/make_tables.py` read four values of the direction arm
from `data/CrippenLogP/provenance.json`, and `/data/` is gitignored because it
holds dataset caches that are meant to be rebuilt rather than shipped. On the
machine the paper was written on the file was present, so every build succeeded
and nothing in the test suite noticed. On any other machine the generator
emitted no `dirArm*` macros and LaTeX stopped.

Fixed by committing `results/crippen_provenance.json`, which the generator now
reads first, falling back to the untracked path only when it is absent.

The test that pins this took three attempts, and the first two are worth
recording because both were worthless in the same way. The first compared macro
names used in the prose against macro names emitted; it produced a long list of
false positives, because LaTeX built-ins share prefixes with generated names and
because plenty of macros are legitimately used only inside a conditional that is
false. The second checked whether any generator input is gitignored, but passed
absolute paths to `git check-ignore`, which echoes absolute paths, and compared
them against relative ones, so the ignored set never matched and the test passed
with the bug still in place. Only after checking that the test fails when
`results/crippen_provenance.json` is removed did it become a check rather than a
decoration.

## Most released checkpoints cannot be keyed to a split and seed 2026-12-28

Of 499 checkpoints in the manifest, 22 can be paired with the split and seed
that produced them by joining to the audit records on accuracy. For 61 the
accuracy is shared by more than one audited run, so the pairing is not
determined and no assignment is made. The remaining 416 are outside what the
released records cover.

The information is not lost in principle: the filename hash encodes it. It is
not recoverable in practice because a hash does not invert, and enumerating
candidates against the current config reproduces no stored filename, which means
these checkpoints predate the current config or split version.

Anyone who needs a specific model's partition should regenerate it from the
configuration rather than infer it from the file. Closing the gap properly needs
the training manifests re-emitted, which means re-running training. That is
recorded here rather than done, because the question it answers is bookkeeping
and the cost is a full retraining sweep.

## The checkpoint hash neither identifies the dataset nor has one canonical form 2026-12-28

Two defects in how checkpoints are keyed, both found while verifying the
training identities of the models behind the main conclusions. Neither
invalidates a reported number; both weaken what a filename can be relied on to
mean, and both would cost a full retraining sweep to fix properly.

`split_digest` hashes the train/val/test index lists and nothing about the
molecules they index. Two benchmarks of equal size split the same way therefore
produce the same digest and the same checkpoint filename. Benzene and
SynthMotifs both hold 1000 graphs and collide on all five backbones at the
random seed-0 split. The directory separates them, and every arm loads from the
right one, so no model was scored against the wrong benchmark. A filename alone
is still not a statement about which molecules a model saw.

The configuration is hashed in two different forms. `run_all` augments the model
config with the task and output width and the train config with the resolved
epoch budget before hashing; `scripts/edge_attribution.py` hashes the raw
configuration. A checkpoint written under one form is invisible to a lookup
under the other, which is why the first identity sweep reported 0 of 10
verifiable before both forms were searched.

Fixing either means changing the hash, which renames every checkpoint and
invalidates every `.done` marker, so it is recorded here rather than done.
