# RESULTS.md — validated numbers only

> Every number here is computed by code in this run and traceable to a
> logged artifact under `artifacts/`. No placeholders. See `LIMITATIONS.md`
> for caveats (notably: MUTAG ground truth is a chemically motivated
> nitro-motif *proxy*, not annotator labels).

## Pre-registration 5 — the reliability signal against an experimental per-atom key

Pre-registered at `a423dfb` before any arm ran, amended at `1485f14`, with an
interim look disclosed in `results/PREREGISTRATION_som.md`. Full protocol and
the three failure modes declared in advance are in that file.

**Answer key.** AstraZeneca site-of-metabolism annotations, human hepatocyte
incubation at a single protocol (Zenodo 10.5281/zenodo.15458631, CC-BY-4.0).
95 of 120 compounds carry exact per-atom annotations; 227 labelled atoms.
Unlike every other real-molecule key tried here, it is *structural* rather than
difference-based: it names the transformed atoms directly, so it carries no
requirement that an atom's effect have a portable sign across contexts.

**Design.** 5 hepatic-clearance training sets x 5 backbones x 5 attributors =
125 arms, each trained under both a random and a scaffold split and both models
scored on the same annotated molecules. 250 cell-runs, 0 failures, 0 arms
missing a split, 0 arms with an undefined metric.

**Pre-registered result: NOT CONFIRMED.**

| quantity | value |
| --- | --- |
| Spearman rho (signal drop vs localisation drop) | +0.136 |
| p, one-tailed, positive direction | 0.0646 |
| arms | 125 |
| achieved power against rho = 0.247 | 0.873 |

`refuted` is not an available outcome. A not-confirmed result at this power is
consistent with both no effect and the predicted effect unseen.

**Post hoc and descriptive — why the test could not have worked.** Reported in
`results/SOM_LOCALISATION.md`, computed by `scripts/som_localisation.py`, and
labelled descriptive because it was written after seeing the null. The
pre-registered test asks whether a *drop* in the signal tracks a *drop* in
localisation, which presumes localisation was present to lose. It was not:

| split | n | mean gt_auroc | 95% CI | above chance |
| --- | --- | --- | --- | --- |
| random | 125 | 0.491 | [0.466, 0.516] | 58/125 |
| scaffold | 125 | 0.489 | [0.463, 0.515] | 61/125 |
| **overall** | **250** | **0.490** | **[0.472, 0.508]** | **119/250** |

The interval includes chance. The clearance models predict hepatic clearance
without their attributions resting on the atoms experiment says are
transformed. This is the second failure mode the pre-registration declared
before the data existed -- where metabolism occurs is not how fast it occurs --
now measured rather than assumed.

**Per attributor, which the pooled mean hides.**

| attributor | n | mean gt_auroc | 95% CI | above chance |
| --- | --- | --- | --- | --- |
| GNNExplainer | 50 | 0.308 | [0.296, 0.320] | 0/50 |
| GuidedBackprop | 50 | 0.526 | [0.496, 0.555] | 29/50 |
| InputXGradient | 50 | 0.532 | [0.497, 0.567] | 28/50 |
| IntegratedGradients | 50 | 0.538 | [0.502, 0.574] | 32/50 |
| Saliency | 50 | 0.545 | [0.510, 0.581] | 30/50 |

GNNExplainer points away from the annotated sites in every one of its 50
cell-runs. The sign-convention explanation was checked and does not hold: the
same adapter scores 0.858 on MUTAG, 0.698 on SynthMotifs and 0.671 on
FluorideCarbonyl against planted ground truth. An audit reading only the pooled
0.490 would record chance performance and miss that one attributor is
systematically anti-localising while the gradient methods sit marginally above.

**Where the 0.308 comes from, measured.** Ranking atoms by ring membership
alone -- no model, no attribution -- scores 0.303 against this key
(`scripts/key_geometry.py`, full table in `results/KEY_GEOMETRY.md`). The
metabolism key marks mostly non-ring atoms: 30.1% of its labelled atoms sit in
a ring, so a scaffold-first ranking ranks them last almost by construction.
GNNExplainer's 0.308 and that 0.303 baseline agree to within 0.005.

This is a coincidence of means over cells, not a demonstration that the two
rankings are the same -- establishing that would need the per-atom attributions
and those are not persisted, which is recorded in `TASKS.md`. Two things keep it
from being an excuse rather than a finding. First, the agreement repeats on a
second, independent key: on the activity-cliff key the `in_ring` baseline is
0.128 and GNNExplainer's mean over all 50 cell-runs is 0.179. Second, and against the
hypothesis, geometry is **not sufficient** to depress a score: MUTAG's key is
more peripheral still (`in_ring` baseline 0.034, no labelled atom in any ring)
and attributions localise it at 0.858. A peripheral key does not have to defeat
an attributor. So the reversal is a property of this attributor *on these keys*
and is reported as such, not as a property of the method.

**What this does and does not establish.** It does not show the reliability
signal fails; it shows this model-key pairing cannot test it. It does sharpen
the requirement on any future real-molecule key: the experiment must name atoms
that the model's own target depends on, not merely atoms the molecule is known
to lose. Limitations that hold regardless, both declared in advance: the
annotations are hepatocyte while the endpoints are microsomal, and where
metabolism occurs is not how fast it occurs.

## Pre-registration 6 — the reliability signal against an activity-cliff key

Pre-registered before any arm ran, amended once (Amendment 1, the ordering
floor), with five interim looks disclosed in `results/PREREGISTRATION_cliff.md`.
Computed by `scripts/cliff_test.py`, which was written before the sweep
finished; full report in `results/CLIFF_TEST.md`.

**Answer key.** MoleculeACE matched molecular pairs on five ChEMBL kinase Ki
corpora. A pair differs at one position and differs in potency by a large
margin, so the differing atoms are causal *for that pair* by construction.
Across the five targets: 1061 pairs, 4089 labelled atoms, 64269 atoms total,
0 misaligned, 0 graph-build failures (`results/cliff_eval_set_stats.json`).

**Design.** 5 targets x 5 backbones x 5 attributors = 125 arms, each trained
under both a random and a scaffold split. 250 cell-runs, 0 failures, 0 arms
missing a split, 0 arms with an undefined metric.

**Pre-registered result: NOT CONFIRMED.**

| quantity | value |
| --- | --- |
| Spearman rho (signal drop vs localisation drop) | +0.044 |
| p, one-tailed, positive direction | 0.314 |
| arms | 125 |
| achieved power against rho = 0.247 | 0.873 |

`refuted` is not an available outcome. This is the second pre-registered test
of the same hypothesis to return not-confirmed at this power, after
Pre-registration 5's +0.136 (p = 0.065).

**Secondary, pre-declared in advance.** Unlike Pre-registration 5, where the
level of localisation was computed only post hoc, this one declared it before
the data existed:

| quantity | value |
| --- | --- |
| mean `gt_auroc` over 250 cell-runs | 0.397 |
| 95% CI | [0.374, 0.419] |
| above chance | 74/250 |

The interval **excludes** chance, below it. On the metabolism key the
equivalent interval included chance. Attributions on this key point away from
the atoms the pair differs at, consistently enough to be measured rather than
inferred.

**Ordering accuracy — Amendment 1 makes this a primary diagnostic.** Mean 0.621
over 250 cell-runs, range 0.506 to 0.758; **30 of 125 arms fall below the
declared floor of 0.55**. On those arms the selection rule retained an
arbitrary half of the pairs, so their localisation figures carry no evidence
about attribution faithfulness. They are counted, not filtered, as declared.
The floor's value here is that it separates arms where the test ran from arms
where it could not, which Pre-registration 5 had no way to do.

**Declared failure mode 1 is absent.** Mean per-cell median gap over all pairs
1.332, over retained pairs 1.346. Conditioning on correct ordering did not
select an easier subset.

**Per attributor, which the pooled mean hides.**

| attributor | n | mean gt_auroc | 95% CI | above chance |
| --- | --- | --- | --- | --- |
| GNNExplainer | 50 | 0.179 | [0.167, 0.191] | 0/50 |
| GuidedBackprop | 50 | 0.437 | [0.394, 0.479] | 15/50 |
| Saliency | 50 | 0.452 | [0.410, 0.494] | 20/50 |
| InputXGradient | 50 | 0.452 | [0.413, 0.491] | 16/50 |
| IntegratedGradients | 50 | 0.463 | [0.413, 0.514] | 23/50 |

GNNExplainer is above chance in 0 of 50 cell-runs here, as it was in 0 of 50 on
the metabolism key — two independent real keys, 100 cell-runs, never once above
chance, maximum 0.296. Its mean of 0.179 again sits near this key's `in_ring`
structural baseline of 0.128.

**Per backbone — the one result that is not flat, and its failure.** Mean over
the four gradient attributors, GNNExplainer excluded:

| target | AttentiveFP | GAT | GCN | GINE | MPNN |
| --- | ---: | ---: | ---: | ---: | ---: |
| CHEMBL214_Ki | **0.797** | 0.319 | 0.382 | 0.341 | 0.335 |
| CHEMBL233_Ki | **0.645** | 0.520 | 0.509 | 0.422 | 0.448 |
| CHEMBL234_Ki | **0.705** | 0.256 | 0.364 | 0.382 | 0.373 |
| CHEMBL244_Ki | **0.611** | 0.517 | 0.361 | 0.475 | 0.382 |
| CHEMBL264_Ki | 0.445 | 0.404 | 0.421 | **0.459** | 0.403 |

On four of five targets AttentiveFP is highest and every one of its eight
gradient cells clears chance (minima 0.710, 0.613, 0.639, 0.543). **On the
fifth it fails**: 0.445, below chance, with GINE higher, and only 2 of 8 cells
above 0.5. Pooled over all five targets AttentiveFP is 0.641 against 0.404 for
the other four backbones, above chance in 34 of 40 cells against 40 of 160.

The effective number of independent units is five, not 40: the eight cells
within a target share one trained model and differ only by attributor and
split. So this is *four of five targets*, not 34 independent successes, and
the one failure is a real failure and not noise around a true effect — nothing
here distinguishes those two readings.

**The shuffled-key control — post hoc, and the artefact is ruled out.** Computed
by `scripts/shuffled_key_control.py` after the sweep returned not-confirmed;
reports in `results/SHUFFLED_KEY_CONTROL*.md`. Not part of Pre-registration 6
and no number from it enters the result above. Each attribution is computed once
and scored against the real key and against 20 keys whose labelled positions are
permuted within each molecule, preserving the labelled-atom count, so prevalence
and the AUPRC baseline are unchanged and only the identity of the labelled atoms
differs.

| arm | attributor | real key | permuted mean | perms ≥ real |
| --- | --- | ---: | ---: | ---: |
| AttentiveFP / CHEMBL214_Ki | GuidedBackprop | **0.808** | 0.505 | 0/20 |
| AttentiveFP / CHEMBL214_Ki | Saliency | **0.808** | 0.503 | 0/20 |
| AttentiveFP / CHEMBL214_Ki | InputXGradient | **0.794** | 0.499 | 0/20 |
| AttentiveFP / CHEMBL214_Ki | IntegratedGradients | **0.710** | 0.500 | 0/20 |
| GCN / CHEMBL214_Ki | InputXGradient | 0.345 | 0.505 | 20/20 |
| GCN / CHEMBL214_Ki | Saliency | 0.379 | 0.505 | 20/20 |
| GCN / CHEMBL214_Ki | GuidedBackprop | 0.489 | 0.491 | 10/20 |
| AttentiveFP / CHEMBL264_Ki | IntegratedGradients | 0.472 | 0.506 | 20/20 |
| AttentiveFP / CHEMBL264_Ki | InputXGradient | 0.465 | 0.506 | 19/20 |
| AttentiveFP / CHEMBL264_Ki | Saliency | 0.524 | 0.501 | 2/20 |
| AttentiveFP / CHEMBL264_Ki | GuidedBackprop | 0.524 | 0.504 | 5/20 |

On the strong arm every permuted key lands at chance and none of 80 permuted
runs reaches the real score, the widest excursion being 0.534. The artefact the
control was built to expose — an attribution scoring well by tracking a
structural property the mask also tracks — is ruled out, because such an
attribution keeps scoring well when the labels move and the property does not.

**The procedure was then checked against itself on two arms where it should not
separate, and it did not.** GCN on the same target and split returns the
*opposite* sign: permuted keys beat the real key on every permutation for two
attributors. AttentiveFP on CHEMBL264_Ki, the one target where it failed,
returns real indistinguishable from permuted. One procedure, three outcomes,
each matching the arm's known behaviour. The separation on the strong arm is a
property of that arm and not of the measurement.

Two limits, stated here because the result came out favourably. The empirical p
floors at 1/21 = 0.048 at 20 permutations and cannot speak to smaller levels. A
collapse to chance does not prove the model uses the labelled atoms: permuting
destroys their structural position along with their identity, so chance is
equally what an attribution tracking nothing fixed would give. The control
excludes the artefact; it does not establish the mechanism.

One thing the CHEMBL264_Ki arm settles in passing: its ordering accuracy is
0.737, the highest of any arm in the control, so its failure is not a model that
could not do the task. The model ordered those pairs better than anywhere else
and the attributions still found nothing — the ordering-versus-localisation
dissociation again, now in a third form.

**What this does and does not establish.** It does not show that attributions
are unfaithful on real molecules: a backbone-level difference this large, with
GNNExplainer's two-key record beside it, is more consistent with the models
attending to different atoms than with the attributors misreporting them. What it
establishes is the narrower claim the suitability check was built on: the same
key, the same molecules and the same attributors give 0.80 under one backbone
and 0.26 under another, so a localisation score is not a property of a key or
of an attributor alone, and an audit that reports one without the other is
reporting an artefact of the pairing.

### A second attention backbone, run post hoc (GPS) 2026-12-25

The five backbones above were fixed before Pre-registration 6 ran and nothing
here enters that result. AttentiveFP led on four of its five targets, which
leaves two readings open: attention localises, or AttentiveFP localises. A
second attention architecture separates them. GPS (a graph transformer) was run
over the identical 50 cells — same key, same targets, same attributors, same
two splits, same 150 epochs — with `--backbones GPS`, which logs a `POST HOC
RUN` warning and sets `post_hoc_backbone_override` in the run config.

Gradient attributors only, mean `gt_auroc`:

| target | GPS | AttentiveFP | GAT | GCN | GINE | MPNN |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| CHEMBL214_Ki | 0.541 | **0.797** | 0.319 | 0.382 | 0.341 | 0.335 |
| CHEMBL233_Ki | 0.456 | **0.645** | 0.520 | 0.509 | 0.422 | 0.448 |
| CHEMBL234_Ki | 0.586 | **0.705** | 0.256 | 0.364 | 0.382 | 0.373 |
| CHEMBL244_Ki | 0.515 | **0.611** | 0.517 | 0.361 | 0.475 | 0.382 |
| CHEMBL264_Ki | 0.317 | **0.445** | 0.404 | 0.421 | 0.459 | 0.403 |
| **pooled** | 0.483 | **0.641** | 0.403 | 0.407 | 0.416 | 0.388 |
| 95% CI | [0.443, 0.523] | [0.601, 0.680] | [0.359, 0.447] | [0.360, 0.454] | [0.379, 0.453] | [0.366, 0.410] |
| above chance | 23/40 | 34/40 | 12/40 | 14/40 | 13/40 | 1/40 |

**Attention is not the explanation.** GPS does not replicate AttentiveFP: it
trails it on all five targets, its pooled interval [0.443, 0.523] *includes*
chance, and it beats all four message-passing backbones on only two of five
targets. On CHEMBL264_Ki it is 0.317, the lowest of all six backbones. GPS is
intermediate on the above-chance count (23/40 against 1–14/40 for
message-passing and 34/40 for AttentiveFP) but not consistently so per target.

The claim this supports is the paper's, not a weaker version of it: localisation
does not travel with architecture family any more than it travels with
attributor. Knowing a backbone uses attention does not predict whether
attributions on it will find the causal atoms. AttentiveFP is distinctive among
the six and this arm does not explain why.

GPS GNNExplainer: mean 0.148, above chance in **0 of 10**, maximum 0.199. That is
a third independent (key, backbone) setting in which GNNExplainer never clears
chance, alongside 0/50 on this key and 0/50 on the metabolism key.

Artifact: `results/gps_posthoc.json`. Interpretive note: an interim reading of
this arm at two complete targets is corrected in LIMITATIONS.md; the five-target
result above is the one that stands.

### The 120 transfer arms are not 120 experiments (R1.5) 2026-12-27

`scripts/transfer_clustering.py`, `results/transfer_clustering.json`.

The pre-registered transfer test reports Spearman rho = 0.286,
one-tailed p = 7.68e-04, over 120 arms. Those
arms are **4 datasets x 5 backbones x
6 attributors**, so every arm shares its dataset with 29
others. The registered p treats them as independent and therefore overstates the
evidence. The registered result stands as registered; this is the uncertainty it
does not carry.

| re-analysis | result |
| --- | --- |
| pooled rho (recomputed) | +0.286 |
| within dataset | median +0.350, positive in 3/4 |
| within backbone | median +0.237, positive in 4/5 |
| within attributor | median +0.185, positive in 4/6 |
| leave-one-dataset-out | +0.217 to +0.390 |
| cluster bootstrap (datasets) | 95% CI [+0.074, +0.423] |
| cluster bootstrap (backbones) | 95% CI [+0.084, +0.473] |
| naive bootstrap (arms) | 95% CI [+0.103, +0.450] |
| cluster permutation (datasets) | p = 0.3750 over 24 orderings |
| cluster permutation (backbones) | p = 0.0083 over 120 orderings |

**The relationship survives; the p-value does not.** It holds inside
3 of 4 datasets and survives
dropping any one dataset, so it is not an artefact of pooling, and all three
bootstrap intervals exclude zero. But permuting whole datasets gives
p = 0.3750, and with 4 datasets the
smallest attainable p is 0.0417 -- no arrangement of
these data could have reproduced the registered p at the dataset level.

**And it is heterogeneous.** On ShapeGGenT3 the coefficient is
-0.023 -- flat. Across attributors it is
positive in only 4 of 6. The pooled
number averages over units that disagree.

**Neither direction is overclaimed.** p = 0.3750 at the dataset
level is *not* evidence the relationship is absent: a test with only
24 possible outcomes has almost no power, and failing to
reject with it says nothing. The defensible summary is that the effect is real within
most datasets, absent in one, and estimated with 4 datasets'
worth of independent information rather than 120.

### The fingerprint split changes attribution quality in two directions (R1.4) 2026-12-27

`scripts/fingerprint_attribution.py`, `results/fingerprint_attribution.json`.
Review asked for a *matched attribution comparison* across split rules, not merely
an implemented alternative. This is it: 51 pairs in which
dataset, backbone, attributor and seed are held fixed and only the split rule
varies, over cells produced by the audit's own pipeline
(52 fingerprint, 51 random). The per-cell
payloads live on the GPU machine at `C:\Users\kiyer\Downloads\molsanity-gpu\repo\artifacts`; the committed artifact is
the paired summary, reproduced there by the committed script.

| metric | median Δ (fp − random) | sd | fp lower | sign-test p | MUTAG | MolMotif |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| GT AUROC | +0.030 | 0.241 | 12/51 | 2.0e-04 | +0.065 | +0.001 |
| GT AUPRC | +0.037 | 0.192 | 13/51 | 6.2e-04 | +0.072 | +0.001 |
| GT top-k | +0.042 | 0.234 | 13/51 | 9.4e-04 | +0.073 | +0.006 |
| Fidelity+ | -0.114 | 0.222 | 38/51 | 6.2e-04 | -0.233 | +0.041 |
| Fidelity− | -0.130 | 0.244 | 36/51 | 4.6e-03 | -0.238 | +0.019 |

**The two families move in opposite directions.** Under the fingerprint split,
every ground-truth *localisation* metric rises -- GT AUROC by a median
+0.030, lower in only
12 of 51 pairs -- while both
*occlusion faithfulness* metrics fall, Fidelity+ by a median
-0.114 and lower in
38 of 51. Attributions on the
harder partition agree *better* with the reference motif and *worse* with what
removing those atoms does to the model. That dissociation is this paper's subject
appearing in the split-rule experiment itself: matching an answer key and being
faithful to a model are not the same measurement, and a split rule can push them
apart.

**Three limits, each of which bounds the claim.**

*The arms score different molecules.* That is what a split rule is: the fingerprint
and random partitions do not share a test set, so a difference confounds how hard
the partition is with which molecules were scored. No pairing removes this, and it
is why the result is stated as "changes measured attribution quality" and not as
"makes attribution harder".

*The cells are not independent.* 51 pairs span 2 datasets, 5 backbones and a
handful of attributors across 3 seeds, so they are not 51 independent experiments
and every sign-test p above is optimistic. The same objection this project
accepted for the selection tables applies here.

*The effect is small against the spread.* Median shifts are 0.03--0.13 while
per-cell standard deviations are 0.19--0.24, and individual cells swing from
-0.486
(MolMotif/GINE/PGExplainer) to
+0.889
(MUTAG/GAT/IntegratedGradients). The
direction is consistent; the magnitude for any one cell is not predictable from it.

**Driven by MUTAG.** The localisation gain is
+0.065 on MUTAG against
+0.001 on MolMotif, and the
fidelity loss is -0.233 on
MUTAG against +0.041 --
*reversed* on MolMotif. On two datasets that is a description of these two
datasets, not a general property of the split rule.

**Not measured.** `dir_agree` is absent from these payloads (n = 0), so the signed
direction-agreement comparison across split rules was not run.

### MAGE against the pool and the model-blind floor (R1.2) 2026-12-27

`scripts/mage_benchmark.py`, `results/mage_benchmark.json`. MAGE (Bui et al., ICML
2024) wrapped from the authors' repository in `molsanity/attributors/mage.py`,
scored on the **same 40 held-out molecules**, the same five checkpoints and the
same planted key as the incumbent pool, with the model-blind baselines in the same
table. 45 cells, 0 failed. Checkpoints selected by recomputing the hash from the
partition digest, so held-out is verified by construction. Interval shown is a
95% normal interval on the per-molecule mean (n = 40).

| attributor | AttentiveFP | GAT | GCN | GINE | MPNN |
| --- | --- | --- | --- | --- | --- |
| MAGE | 0.782 ± 0.044 | 0.389 ± 0.063 | 0.583 ± 0.086 | 0.980 ± 0.014 | 0.782 ± 0.048 |
| IntegratedGradients | 0.833 ± 0.054 | 0.657 ± 0.098 | 0.981 ± 0.007 | 0.998 ± 0.002 | 0.837 ± 0.029 |
| GNNExplainer | 0.639 ± 0.045 | 0.701 ± 0.014 | 0.772 ± 0.019 | 0.757 ± 0.009 | 0.743 ± 0.041 |
| Saliency | 0.890 ± 0.055 | 0.906 ± 0.063 | 0.968 ± 0.016 | 0.955 ± 0.022 | 0.982 ± 0.009 |
| InputXGradient | 0.900 ± 0.061 | 0.916 ± 0.059 | 0.982 ± 0.009 | 0.962 ± 0.018 | 0.992 ± 0.005 |
| GuidedBackprop | 0.890 ± 0.055 | 0.911 ± 0.060 | 0.965 ± 0.017 | 0.996 ± 0.004 | 0.982 ± 0.010 |
| Degree | 0.781 ± 0.014 | 0.781 ± 0.014 | 0.781 ± 0.014 | 0.781 ± 0.014 | 0.781 ± 0.014 |
| Random | 0.504 ± 0.038 | 0.504 ± 0.038 | 0.504 ± 0.038 | 0.504 ± 0.038 | 0.504 ± 0.038 |
| RingMembership | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |

**The MAGE cells were recomputed, and the numbers are unchanged for a provable
reason.** The first version of this wrapper allocated interactions with
`off.sum(axis=1) + off.sum(axis=0)`, which double-counts a symmetric matrix and
handed each atom the whole interaction mass rather than half, breaking the
efficiency property the split was chosen for. That was a real defect and it is
fixed (`MAGE_VERSION` 2). All five MAGE cells were then recomputed on the same
molecules and checkpoints: every value is identical to **zero** difference.

That is the expected outcome, not a sign the fix failed to apply. MAGE's
interaction matrix has an exactly zero diagonal (verified: `max |diag| = 0`), so
with `own = 0` the two formulas are *proportional* -- the old is four times the new
-- and the Spearman rank correlation between them is exactly 1.000000. AUROC is a
rank statistic, so a positive rescaling cannot move it. The fix matters for the
magnitudes and for the efficiency property, and would matter numerically for any
configuration with a non-zero diagonal, but it cannot change this table. Both the
defect and its null effect are stated rather than either being hidden.

**Read the baseline row first.** `RingMembership` -- "is this atom in a ring",
which never consults the model -- scores **1.000 on every backbone**. No
attributor beats it anywhere in the table. Whatever else this table shows, it
cannot be used to rank attributors by how well they read a model, because a rule
that reads nothing answers the key perfectly. This is suitability test 4 firing on
a key this project itself constructed, and it corroborates the earlier
baseline-floor result from an independent direction.

**An internal check that the floor is a floor.** `Degree`, `Random` and
`RingMembership` each return exactly **one distinct value across all five
backbones** (0.781, 0.504, 1.000). That is what it looks like for a method not to
consult the model, and it confirms the baselines are wired as intended rather than
accidentally reading something.

**What the table does support: explanation quality is model-dependent.** MAGE's
score moves from 0.389 on GAT -- below chance -- to
0.980 on GINE, a spread of
0.591 on identical molecules against an
identical key. Integrated Gradients spans
0.657--0.998. The
gradient family is both strongest and most stable here
(0.890--0.996), and GNNExplainer
is the weakest non-random method on four of five backbones.

**What the table does NOT support.** MAGE sits at 0.782 and atom degree at 0.781 on
AttentiveFP, and MAGE exceeds degree on only two of five backbones. **No
equivalence test was run**, and none of these numbers licenses a claim that MAGE
and a structural baseline are statistically equivalent; the per-cell standard
deviations are large (MAGE ~0.164 across molecules) and the comparison is a
difference of two means on 40 shared molecules, not a paired equivalence
procedure. What is defensible is narrower and sufficient: on this key, MAGE does
not clear the model-blind floor on three of five backbones, and clears the ring
baseline on none.

**Cost.** MAGE runs at 25.0 s per molecule at 150 Monte-Carlo samples
(the authors' default is 1000), against ~0.014 s for a gradient method -- roughly
three orders of magnitude, and the reason it is registered but kept out of every
default pool.

### Native edge attributions on provenanced checkpoints (R1.3) 2026-12-26

`scripts/edge_attribution.py`, `results/edge_attribution.json`,
`results/edge_checkpoints.json`. **This is the third and first trustworthy version
of this table.** The first scored indices 0-199 with no split (159 training
graphs). The second scored the held-out partition but used checkpoints committed
2026-07-31, before commit `cb76ffc` put the partition digest into the checkpoint
hash --- orphans the pipeline's own cache key refuses. This one scores the
100 held-out graphs of the random split against five checkpoints trained
on that exact partition, each verified by recomputing the hash from the partition
digest (5 of 5, `scripts/retrain_for_edge.py`). The script now selects by that
hash and reported ignoring 7 files as not keyed to this partition.

| backbone | attributor | acc | edge | edge signed | node native | node projected |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| AttentiveFP | Saliency | 0.99 | 0.721 | n/a | 0.883 | 0.780 |
| AttentiveFP | InputXGradient | 0.99 | 0.721 | 0.694 | 0.918 | 0.780 |
| AttentiveFP | IntegratedGradients | 0.99 | 0.656 | 0.621 | 0.833 | 0.618 |
| AttentiveFP | GuidedBackprop | 0.99 | 0.721 | 0.694 | 0.883 | 0.780 |
| AttentiveFP | GNNExplainer | 0.99 | 0.366 | n/a | 0.580 | 0.412 |
| GAT | Saliency | 0.98 | 0.894 | n/a | 0.937 | 0.914 |
| GAT | InputXGradient | 0.98 | 0.894 | 0.516 | 0.941 | 0.914 |
| GAT | IntegratedGradients | 0.98 | 0.609 | 0.690 | 0.686 | 0.567 |
| GAT | GuidedBackprop | 0.98 | 0.899 | 0.523 | 0.946 | 0.926 |
| GAT | GNNExplainer | 0.98 | 0.295 | n/a | 0.685 | 0.417 |
| GCN | Saliency | 0.99 | 0.829 | n/a | 0.957 | 0.892 |
| GCN | InputXGradient | 0.99 | 0.829 | 0.529 | 0.971 | 0.892 |
| GCN | IntegratedGradients | 0.99 | 0.864 | 0.764 | 0.977 | 0.975 |
| GCN | GuidedBackprop | 0.99 | 0.783 | 0.576 | 0.959 | 0.878 |
| GCN | GNNExplainer | 0.99 | 0.310 | n/a | 0.760 | 0.415 |
| GINE | Saliency | 0.98 | 0.931 | n/a | 0.950 | 0.972 |
| GINE | InputXGradient | 0.98 | 0.931 | 0.790 | 0.957 | 0.972 |
| GINE | IntegratedGradients | 0.98 | 0.937 | 0.715 | 0.997 | 0.965 |
| GINE | GuidedBackprop | 0.98 | 0.983 | 0.983 | 0.983 | 0.982 |
| GINE | GNNExplainer | 0.98 | 0.316 | n/a | 0.761 | 0.420 |
| MPNN | Saliency | 0.99 | 0.826 | n/a | 0.961 | 0.940 |
| MPNN | InputXGradient | 0.99 | 0.826 | 0.560 | 0.972 | 0.940 |
| MPNN | IntegratedGradients | 0.99 | 0.623 | 0.529 | 0.849 | 0.478 |
| MPNN | GuidedBackprop | 0.99 | 0.850 | 0.570 | 0.977 | 0.949 |
| MPNN | GNNExplainer | 0.99 | 0.487 | n/a | 0.758 | 0.496 |

**The findings hold, and two of them are weaker than previously reported.** The
provenanced models are far more accurate than the orphans (every one 0.98-0.99
against 0.60-1.00), because `configs/full.yaml` uses 64 hidden channels where the
old files used 32.

- **Projection still damages localisation and still essentially never helps**:
  it improves the score in **2 of 25**
  cells, unchanged.
- **But it inverts fewer results.** Projection pushes a cell from above chance to
  below it in **6 of 25** cells, where the previous table reported 10 of
  25, and the worst single cost falls from 0.672 to **+0.371**
  (MPNN/IntegratedGradients). Anyone who checked the earlier "10 of 25" against
  the committed artifact was checking a number computed on unprovenanced
  checkpoints; the honest figure on provenanced ones is 6 of 25.
- **GNNExplainer is still below chance on edges on all five backbones**
  (0.295-0.487), on models that are now 98-99% accurate. This is
  the most robust result in the arm: it has survived a split fix, a checkpoint
  provenance fix and a near-doubling of model accuracy.

**What these AUROCs are, and are not.** Each cell's edge AUROC is computed by
*pooling* every edge of every scored molecule into one ranking
(`np.concatenate(e_s)` in `scripts/edge_attribution.py`). That compares edge scores
*between* molecules as well as within them, so it assumes score scales are
comparable across molecules, which no attributor guarantees. The consequence for
reading the result: "6 of 25 cells cross from above chance to below it under
projection" is a statement about 25 pooled, cell-level statistics. It is **not**
evidence that individual molecular explanations are below chance, and the
per-molecule distribution behind each cell is not reported.

### The per-molecule version of the edge statistic (R1.3) 2026-12-27

`scripts/edge_attribution.py` (EDGE_ATTRIBUTION_VERSION 2),
`results/edge_attribution.json`. The pooled statistic above compared edge
scores between molecules as well as within them. This run adds the statistic
that asks the question the audit actually cares about: rank the edges inside
each molecule, then summarise over molecules, with the interval resampling
molecules rather than edges.

**Every pooled value is reproduced bit-identically**, all 25 of 25, so the
per-molecule numbers are an addition and revise nothing.

- **The projection finding survives the change of sampling unit, slightly
  strengthened.** Pooled, 6 of 25 cells go from above chance on native edge
  scores to at or below chance once those scores are projected onto atoms. Per
  molecule, 7 of 25 do. The extra cell is MPNN with Integrated Gradients
  (median 0.864 native, 0.474 projected).
- **The crossing cells are not a scattered set.** Five of the seven are
  GNNExplainer, on every backbone, and their projected intervals sit clearly
  below chance (for example GINE, [0.380, 0.408]). The other two are Integrated
  Gradients on GAT and on MPNN.
- **One cell changes its sign between the two readings, and it is the one with
  no precision.** GAT with Integrated Gradients scores 0.609 pooled on edges,
  above chance, and 0.400 per molecule, below it. Its molecule-resampled
  interval is [0.306, 0.953], which is the honest description: that cell does
  not support a claim in either direction, and the pooled number concealed
  that by reporting a single value with no spread.
- **Everywhere else the two readings agree on direction.** The per-molecule
  median runs a little above the pooled value for the gradient family, which is
  what one expects when between-molecule score scales differ and within-molecule
  rankings are good.

What this does not do is make the edge arm a real-molecule result. The substrate
is still a planted benchmark, and no real molecular dataset in this study carries
a per-bond key.

**What is now settled that was not before.** These 100 molecules are held out from
the partition the scored checkpoints were trained on, and that is verifiable by
construction rather than asserted: the hash in each filename is a function of the
partition digest, so a file that loads under the recomputed hash is the model
trained on that partition.

### [SUPERSEDED, unprovenanced checkpoints] Native edge attributions on held-out molecules (R1.3) 2026-12-26

`scripts/edge_attribution.py`, `results/edge_attribution.json`. **Replaces the
superseded table below**, which scored graph indices 0-199 with no split applied
--- 159 of those 200 graphs were training molecules. This run scores the
**100 graphs of the random split's test partition** (800
train), with the scaffold rule refused because it is degenerate on this dataset.
25 cells, 0 failed. Edge labels recovered by deterministic regeneration,
alignment verified over all 1000 graphs.

| backbone | attributor | acc | edge | edge signed | node native | node projected |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| AttentiveFP | Saliency | 0.6 | 0.475 | n/a | 0.761 | 0.224 |
| AttentiveFP | InputXGradient | 0.6 | 0.475 | 0.490 | 0.776 | 0.224 |
| AttentiveFP | IntegratedGradients | 0.6 | 0.512 | 0.487 | 0.816 | 0.143 |
| AttentiveFP | GuidedBackprop | 0.6 | 0.475 | 0.490 | 0.761 | 0.224 |
| AttentiveFP | GNNExplainer | 0.6 | 0.333 | n/a | 0.737 | 0.421 |
| GAT | Saliency | 0.9 | 0.862 | n/a | 0.931 | 0.897 |
| GAT | InputXGradient | 0.9 | 0.862 | 0.558 | 0.941 | 0.897 |
| GAT | IntegratedGradients | 0.9 | 0.732 | 0.642 | 0.679 | 0.769 |
| GAT | GuidedBackprop | 0.9 | 0.867 | 0.558 | 0.942 | 0.901 |
| GAT | GNNExplainer | 0.9 | 0.343 | n/a | 0.730 | 0.444 |
| GCN | Saliency | 0.9 | 0.722 | n/a | 0.992 | 0.917 |
| GCN | InputXGradient | 0.9 | 0.722 | 0.544 | 0.968 | 0.917 |
| GCN | IntegratedGradients | 0.9 | 0.795 | 0.814 | 0.916 | 0.853 |
| GCN | GuidedBackprop | 0.9 | 0.715 | 0.547 | 0.985 | 0.889 |
| GCN | GNNExplainer | 0.9 | 0.328 | n/a | 0.739 | 0.395 |
| GINE | Saliency | 1.0 | 0.740 | n/a | 0.912 | 0.778 |
| GINE | InputXGradient | 1.0 | 0.740 | 0.804 | 0.907 | 0.778 |
| GINE | IntegratedGradients | 1.0 | 0.851 | 0.834 | 0.748 | 0.873 |
| GINE | GuidedBackprop | 1.0 | 0.817 | 0.819 | 0.885 | 0.797 |
| GINE | GNNExplainer | 1.0 | 0.317 | n/a | 0.736 | 0.397 |
| MPNN | Saliency | 0.85 | 0.511 | n/a | 0.852 | 0.575 |
| MPNN | InputXGradient | 0.85 | 0.511 | 0.557 | 0.875 | 0.575 |
| MPNN | IntegratedGradients | 0.85 | 0.364 | 0.520 | 0.798 | 0.220 |
| MPNN | GuidedBackprop | 0.85 | 0.512 | 0.640 | 0.776 | 0.532 |
| MPNN | GNNExplainer | 0.85 | 0.405 | n/a | 0.695 | 0.462 |

**The conclusions survive the correction**, which is worth saying plainly because
they could have failed to: every headline figure moves by at most about 0.03.

- **Projecting edge scores onto atoms can invert a localisation score, not merely
  blur it.** Worst case AttentiveFP/IntegratedGradients, **0.816 native against
  0.143 projected** (a cost of 0.672). Projection pushes a result from above
  chance to below it in **10 of 25 cells**, and *improves* the score in only
  **2 of 25** (best: GINE/IntegratedGradients, 0.748 to 0.873).
- **GNNExplainer is below chance on edges on all five backbones** (0.317-0.405)
  while reaching 0.695-0.739 at the atom level on the same molecules. Its edge
  mask is not a weaker version of its node mask; on this substrate it is
  anti-informative.
- **Signed and unsigned localisation come apart**, and signed scores exist for
  only 15 of 25 cells because the mask-based methods return no signed channel.
- **Saliency and InputXGradient are identical on edges for all five backbones**,
  to machine precision. That is a property of the substrate, not a finding about
  the methods: SynthMotifs sets every `edge_attr` to a constant 1.0, so
  input-times-gradient is gradient-times-one. Edge gradients remain informative
  --- GAT reaches 0.862 --- but they measure sensitivity to a feature that never
  varied in training.

**The provenance caveat stands and is not closed by this run.** The checkpoint
payloads record no split and no seed, and the same config hash appears under two
datasets, so these 100 graphs are held out from *this split* --- which
is not the same as proof that the checkpoint was trained on its complement.
Verifying that needs the training partition tied to the specific `.pt` file, which
`scripts/checkpoint_provenance.py` recovers for the seeded records but for none of
the 72 checkpoint files.

### [SUPERSEDED] Native edge attributions, scored against planted edge labels (R1.3) 2026-12-26

> **Superseded 2026-12-26.** The table in this section was computed on graph
> indices 0–199 with **no split applied**. On SynthMotifs that is **159 training
> graphs and 17 test graphs** under the random split (and 200 training graphs
> under the scaffold split, which is degenerate here anyway), so these numbers
> are overwhelmingly a measurement on molecules the models were fitted to. They
> are not test evidence and no conclusion in the manuscript should rest on them.
> `scripts/edge_attribution.py` now requires a split, refuses a degenerate rule,
> and records the partition in the artifact; the held-out re-run replaces the
> numbers below. The qualitative points this section makes about projection and
> about GNNExplainer must be re-checked against the re-run before being repeated.
>
> A second gap survives the fix: the checkpoint payloads record no split and no
> seed, and the same config hash appears under two datasets, so scoring a test
> partition shows those graphs are held out from *that split*, not that the
> checkpoint was trained on its complement. See LIMITATIONS.md.

`scripts/edge_attribution.py`, 200 graphs of SynthMotifs, five backbones from saved checkpoints, five attributors. Edge scores are the attributor's own, never projected.

| backbone | attributor | ckpt acc | edge AUROC | edge signed | node native | node projected |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| AttentiveFP | Saliency | 0.60 | 0.494 | --- | 0.770 | 0.225 |
| AttentiveFP | InputXGradient | 0.60 | 0.494 | 0.511 | 0.792 | 0.225 |
| AttentiveFP | IntegratedGradients | 0.60 | 0.517 | 0.504 | 0.825 | 0.142 |
| AttentiveFP | GuidedBackprop | 0.60 | 0.494 | 0.511 | 0.770 | 0.225 |
| AttentiveFP | GNNExplainer | 0.60 | 0.334 | --- | 0.743 | 0.432 |
| GAT | Saliency | 0.90 | 0.881 | --- | 0.943 | 0.910 |
| GAT | InputXGradient | 0.90 | 0.881 | 0.589 | 0.948 | 0.910 |
| GAT | IntegratedGradients | 0.90 | 0.752 | 0.687 | 0.724 | 0.789 |
| GAT | GuidedBackprop | 0.90 | 0.888 | 0.590 | 0.949 | 0.912 |
| GAT | GNNExplainer | 0.90 | 0.343 | --- | 0.728 | 0.447 |
| GCN | Saliency | 0.90 | 0.742 | --- | 0.992 | 0.928 |
| GCN | InputXGradient | 0.90 | 0.742 | 0.551 | 0.972 | 0.928 |
| GCN | IntegratedGradients | 0.90 | 0.794 | 0.789 | 0.924 | 0.854 |
| GCN | GuidedBackprop | 0.90 | 0.732 | 0.554 | 0.985 | 0.900 |
| GCN | GNNExplainer | 0.90 | 0.330 | --- | 0.739 | 0.410 |
| GINE | Saliency | 1.00 | 0.761 | --- | 0.932 | 0.809 |
| GINE | InputXGradient | 1.00 | 0.761 | 0.814 | 0.926 | 0.809 |
| GINE | IntegratedGradients | 1.00 | 0.864 | 0.828 | 0.795 | 0.896 |
| GINE | GuidedBackprop | 1.00 | 0.842 | 0.844 | 0.896 | 0.826 |
| GINE | GNNExplainer | 1.00 | 0.327 | --- | 0.729 | 0.404 |
| MPNN | Saliency | 0.85 | 0.539 | --- | 0.894 | 0.634 |
| MPNN | InputXGradient | 0.85 | 0.539 | 0.569 | 0.898 | 0.634 |
| MPNN | IntegratedGradients | 0.85 | 0.337 | 0.516 | 0.802 | 0.210 |
| MPNN | GuidedBackprop | 0.85 | 0.529 | 0.672 | 0.778 | 0.552 |
| MPNN | GNNExplainer | 0.85 | 0.387 | --- | 0.701 | 0.461 |

GNNExplainer edge AUROC: max 0.387, min 0.327, 5/5 below chance.
Projection cost (native minus projected): worst +0.683 (AttentiveFP/IntegratedGradients), best -0.101 (GINE/IntegratedGradients); 2/25 cells where projecting IMPROVES the score.
Saliency == InputXGradient on edges for 5/5 backbones (exactly).

**What this settles, and what it does not.**

*Projection is not a conservative simplification.* Pushing edge scores onto atoms
costs up to 0.683 AUROC (AttentiveFP with IntegratedGradients, 0.825 native
against 0.142 projected -- the projected score is far below chance, so the
operation does not merely blur the signal, it inverts it). In 2 of 25 cells
projection *improves* the score. A transformation that can move a localisation
score by two thirds of its range in either direction is not a reporting
convenience, and the published tables, which report only atom-level scores for
methods that natively score edges, cannot be read as if it were.

*GNNExplainer is below chance on edges on every backbone* -- 0.327 to 0.387,
5 of 5 -- while reaching 0.70 to 0.74 on the same molecules at the atom level.
This is the method's own native output, the edge mask it optimises, scored
against the labels the generator planted. It is consistent with this paper's
other GNNExplainer results rather than a new anomaly.

*Localisation and direction come apart.* GAT with InputXGradient scores 0.881
unsigned and 0.589 signed: it finds the motif's bonds and is close to chance on
which way they push. Reporting one number for both would hide that, which is
what review asked us to stop doing.

**Caveats, stated rather than buried.**

SynthMotifs sets ``edge_attr`` to a constant 1.0 on every edge. This forces
Saliency and InputXGradient to produce identical edge scores -- x*grad with x=1
is grad -- confirmed to machine precision on all 5 of 5 backbones, so their
agreement here is an artefact of the substrate and not a finding about the
methods. It does **not** make edge gradients uninformative: GAT reaches 0.881,
which chance does not, because the gradient measures how the output would move
were that edge's feature to change. An earlier note in this session called these
scores "void", which was too strong and is corrected here.

Edge performance tracks checkpoint quality: AttentiveFP, at 0.60 accuracy, sits
at chance on edges (0.494) while GINE at 1.00 reaches 0.761 to 0.864. Backbone
and accuracy are confounded in this arm exactly as R1.6 warns, and nothing here
separates them.

This is one dataset with planted labels. It does not establish anything about
edge attributions on real molecules, where no edge reference labels of comparable
validity were found, and it is reported as the suitability-bounded result it is.

### What a model-blind baseline scores on each answer key (R1.2) 2026-12-26

`scripts/baseline_floor.py`. Three baselines that never consult the model: uniform noise, atom degree, and ring membership computed from the graph's own cycle basis. No checkpoint is loaded and nothing is trained, so each number is a property of the dataset and its key alone.

| dataset | Random | Degree | RingMembership | labelled atoms | graphs with a key |
| --- | ---: | ---: | ---: | ---: | ---: |
| SynthMotifs | 0.498 | 0.786 | 1.000 | 16.7% | 1000 |
| MolMotif | 0.507 | 0.460 | 0.526 | 10.3% | 453 |
| MolMotifHard | 0.493 | 0.435 | 0.266 | 12.0% | 500 |
| MUTAG | n/a | n/a | n/a | n/a | 0 |
| CrippenLogP | 0.505 | 0.371 | 0.427 | 32.1% | 600 |

Blocked and logged rather than skipped silently: Benzene, FluorideCarbonyl, AlkaneCarbonyl, AZ-SoM. Benzene and FluorideCarbonyl need GraphXAI, whose published wheel omits its subpackages; AlkaneCarbonyl and AZ-SoM are not registered under those names in the loader.

**One key of the four is answered perfectly without a model.** RingMembership
reaches AUROC 1.000 on SynthMotifs, and degree alone reaches 0.786. The injected
house and cycle motifs *are* rings, so a detector that marks every atom on a
cycle reproduces the answer key exactly. Any attributor scoring well on
SynthMotifs has therefore demonstrated that it can find rings, which is not the
claim such scores are usually taken to support.

This is the fourth of the paper's own suitability tests --- does a trivial
structural baseline already answer the key? --- and this is its implementation.
SynthMotifs fails it. The test was specified, with its 0.70 threshold, before any
of these numbers were computed.

**The molecule-native keys pass.** MolMotif (best baseline 0.526), MolMotifHard
(0.493) and CrippenLogP (0.505) are all within a few points of chance on every
baseline, so a high attributor score on those keys is not available to a
structural heuristic. The distinction tracks something real: the key that fails
is the one built on an abstract graph, and the keys that pass are the ones built
on molecules.

**What this does and does not do to the published results.** It does not touch
any number already reported; the baselines are a new column beside them. It does
mean SynthMotifs scores cannot be read as evidence that an attributor reads the
model, which bears on the synthetic half of the transfer test and is recorded in
LIMITATIONS.md. It leaves the MolMotif, MolMotifHard and CrippenLogP arms
untouched by this objection.

**A correction, recorded where the number was.** The first run reported Random at
0.280 on SynthMotifs --- well below chance over 1000 graphs, which is not
something independent noise can do. The cause was in the baseline, not the data:
it keyed its seed off ``data.graph_id``, SynthMotifs graphs carry none, and every
graph therefore received the identical noise vector, so one unlucky draw became a
systematic result. With a per-molecule key the baseline lands at 0.498 here and
within 0.007 of chance on all four datasets, which is the behaviour that
validates it.

### A taxonomy of the answer keys, and what each one actually labels (R1.1) 2026-12-26

`scripts/key_taxonomy.py`, `results/key_taxonomy.json`. Provenance and what each
label asserts are declared judgements with a cited file per row (enforced by
`tests/test_key_taxonomy.py`, which exists because the first version cited two
filenames that had never existed). Every number is read from a committed
artifact.

| key | provenance | label asserts | model predicts | same quantity | best baseline |
| --- | --- | --- | --- | :-: | ---: |
| SynthMotifs | planted | atoms of an injected house or cycle motif | which motif was injected | yes | 1.000 |
| MolMotif | planted | atoms of an RDKit substructure match | presence of that substructure | yes | 0.526 |
| MolMotifHard | planted | atoms of a substructure under a harder decoy regime | presence of that substructure | yes | 0.493 |
| Benzene | planted | atoms of a benzene ring | presence of a benzene ring | yes | not measured |
| FluorideCarbonyl | planted | atoms of a fluoride or carbonyl group | presence of that group | yes | not measured |
| CrippenLogP | chemically motivated proxy | atoms with the largest Crippen per-atom logP contribution | the molecule's Crippen logP | yes | 0.505 |
| AZ-SoM | experimentally derived | experimentally annotated sites of metabolism | human liver microsomal intrinsic clearance | related | not measured |
| ActivityCliff | experimentally derived | the substituted position in a matched pair with at least a tenfold potency gap | potency on that target | yes | not measured |
| MMP-ADME | experimentally derived | the substituted position in a matched pair whose measured endpoint shifts | that endpoint | yes | not measured |

**The column that matters is "same quantity".** Of
3 experimentally derived keys,
2 label atoms that determine the property the
model is trained on. The exception is AZ-SoM, and it is the most-cited kind of
real key there is: a site of metabolism says where an enzyme acts, while the
model predicts how fast the whole molecule clears. Those are related quantities,
not the same one.

This is the distinction review asked for, and it changes how one null should be
read. A method that fails to localise annotated metabolism sites in a clearance
model has not been shown to be unfaithful; it may be faithfully reporting that
the model does not decide clearance from those atoms. Reporting that null as a
failure of the attributor is the inference we were asked to stop making, and
RESULTS.md now marks it as uninformative about the attributor rather than as
evidence against it.

**Planted does not mean sound.** All five planted keys label the generative cause
of their target, so each is correct by construction --- and SynthMotifs is still
answered at AUROC 1.000 by a model-blind ring detector. Correctness of the label
and suitability for testing an attributor are separate properties, and only the
first is guaranteed by planting.

**One proxy, and it is circular in a way worth naming.** CrippenLogP's label is
the per-atom contribution and its target is the sum of those contributions, so
label and target are the same quantity exactly. That makes it a strong test of
the audit machinery and a weak test of chemistry: agreement shows a model learned
an additive descriptor, not that it learned lipophilicity. The manuscript should
not, and after this does not, lean on it as evidence about direction learned from
chemistry.

Two keys are unmeasured here rather than measured and passed: Benzene and
FluorideCarbonyl need GraphXAI, which is not importable in this environment. A
ring detector would plausibly answer Benzene as it answers SynthMotifs; that is a
prediction and is labelled as one, not a result.

### The fingerprint split's leakage advantage is measured by its own kernel (R1.4) 2026-12-26

`scripts/leakage_independence.py`, `results/leakage_independence.json`, over the
15 datasets where both the scaffold and fingerprint rules are
non-degenerate. Nothing is trained or re-split: this reads
`results/split_rule_comparison.json`, which already recorded leakage under both
measures.

The fingerprint rule clusters molecules by ECFP4 Tanimoto at 0.65, and the
leakage column counts test molecules with a training neighbour at ECFP4 Tanimoto
0.65. Scoring a split with the kernel it optimises against restates what the
split was told to do. MACCS keys --- 166 predefined substructure patterns ---
are a different notion of similarity rather than a reparameterised one, so they
are the independent check review asked for.

| measure | fingerprint leaks less | leaks more | ties | median advantage | exact sign test |
| --- | ---: | ---: | ---: | ---: | ---: |
| ECFP4 (the clustering kernel) | 15 | 0 | 0 | +0.109 | p = 6.1e-05 |
| MACCS (independent) | 7 | 6 | 2 | +0.010 | p = 1 |

**Under its own kernel the fingerprint rule wins everywhere; under an
independent measure it wins nothing.** The advantage shrinks in all
15 datasets and reverses sign in 6. The
median advantage falls from +0.109 to
+0.010, and the sign test goes from
p = 6.1e-05 to p = 1, which is the weakest
result a two-sided sign test can return.

Per dataset, largest ECFP4 advantage first:

| dataset | ECFP4: scaffold | ECFP4: fingerprint | MACCS: scaffold | MACCS: fingerprint |
| --- | ---: | ---: | ---: | ---: |
| BACE | 0.639 | 0.347 | 0.652 | 0.523 |
| Lipophilicity | 0.299 | 0.071 | 0.363 | 0.210 |
| FreeSolv | 0.161 | 0.005 | 0.280 | 0.394 |
| OpenADMET-LogD | 0.622 | 0.468 | 0.856 | 0.801 |
| OpenADMET-KSOL | 0.620 | 0.469 | 0.851 | 0.802 |
| OpenADMET-MLM | 0.600 | 0.467 | 0.852 | 0.801 |
| Tox21 | 0.145 | 0.029 | 0.256 | 0.301 |
| ESOL | 0.129 | 0.021 | 0.277 | 0.368 |
| CrippenLogP | 0.100 | 0.022 | 0.156 | 0.189 |
| BBBP | 0.114 | 0.044 | 0.191 | 0.176 |
| MolMotif | 0.084 | 0.018 | 0.172 | 0.183 |
| MolMotifHard | 0.070 | 0.007 | 0.130 | 0.107 |
| SIDER | 0.077 | 0.016 | 0.126 | 0.140 |
| MUTAG | 0.283 | 0.228 | 0.641 | 0.632 |
| ClinTox | 0.079 | 0.025 | 0.137 | 0.140 |

**This is a negative result about a feature of this paper**, added in response to
earlier review, and it is reported as one. The fingerprint rule is not useless:
it partitions by a stated, reproducible criterion, and the ECFP4 numbers are
correct for what they measure. What cannot be claimed is that it reduces
similarity leakage in general. On the evidence of an independent measure it does
not, and any sentence implying otherwise overstates it.

The matched attribution comparison across the two split rules, which review also
asked for, is a separate question and is running; this result bears on how its
outcome should be read, not on whether to run it. If the two splits do not differ
in leakage under an independent measure, a difference in attribution scores
between them needs an explanation other than leakage.

**What this does not settle.** MACCS and ECFP4 disagree about similarity in
general, so neither is ground truth; a third measure could rank the rules
differently again. The conservative reading is that the leakage advantage is
measure-dependent, which is enough to retire the general claim without
establishing its opposite.

### Predictive quality is a confounder, and accuracy is the part that bites (R1.6) 2026-12-26

`scripts/calibration_confound.py`, `results/calibration_confound.json`. The
SynthMotifs checkpoints record held-out accuracy and expected calibration error;
`results/edge_attribution.json` records localisation per (backbone, attributor)
over the same molecules. Joining them gives each backbone a predictive-quality
pair and a localisation score, with nothing retrained.

| backbone | test accuracy | test ECE | node AUROC (mean) | edge AUROC (mean) |
| --- | ---: | ---: | ---: | ---: |
| AttentiveFP | 0.60 | 0.091 | 0.780 | 0.466 |
| GAT | 0.90 | 0.241 | 0.858 | 0.749 |
| GCN | 0.90 | 0.271 | 0.922 | 0.668 |
| GINE | 1.00 | 0.000 | 0.856 | 0.711 |
| MPNN | 0.85 | 0.267 | 0.815 | 0.466 |

| relationship | Spearman rho | n |
| --- | ---: | ---: |
| accuracy ~ node localisation | +0.667 | 5 |
| accuracy ~ edge localisation | +0.718 | 5 |
| calibration (ECE) ~ node localisation | +0.500 | 5 |
| calibration (ECE) ~ edge localisation | -0.300 | 5 |

**Accuracy tracks localisation; calibration does not consistently.** The two
accuracy correlations are positive and of similar size, while the two ECE
correlations disagree in sign. On this arm the backbone that localises better is
the backbone that predicts better, which is the confounder review raised, now
measured rather than conceded.

This bears directly on the manuscript's backbone claim. "Holding molecules and
attributors fixed and changing only the backbone moves localisation" is true as
stated, but *changing the backbone also changes its accuracy*, and accuracy moves
with localisation. The claim should be that localisation varies across backbones
**and that their predictive quality varies with it**, not that architecture is
the cause.

**No p-values, deliberately.** Five backbones is five points, and held-out
accuracy here takes only 4
distinct values, so ties dominate the ranking. A non-significant p at this n
would invite precisely the "failure to reject means no effect" reading review
objected to, so the script withholds p below n = 6
and says why.

**What this measures and what it does not.** It measures the confound. It does
not *match* on accuracy or calibration, which needs several checkpoints per
backbone trained into a common performance band; these were trained once each.
GINE's ECE of exactly 0.000 at accuracy 1.00 is a warning about the test split's
size rather than a calibration triumph, and is a further reason to treat the ECE
column as indicative.

### The split comparison at four train/test ratios (R1.4) 2026-12-26

`scripts/split_ratio_sweep.py`, `results/split_ratio_sweep.json`. Every leakage
number in the manuscript comes from one ratio, 80/10/10. This re-splits four
representative benchmarks --- two planted, one proxy, one measured-property set
--- at 80/10/10, 70/15/15, 60/20/20 and 50/25/25 under all three rules, and
remeasures leakage under both similarity measures. 48 cells,
0 failed, 0 degenerate. Nothing is
trained.

| measure | fingerprint leaks less | of | datasets with one consistent ordering across ratios |
| --- | ---: | ---: | ---: |
| ECFP4 (the clustering kernel) | 16 | 16 | 4 of 4 |
| MACCS (independent) | 7 | 16 | 3 of 4 |

**The circularity result replicates at every ratio.** Under its own kernel the
fingerprint rule leaks less in 16 of
16 comparisons, in all four datasets, at all four ratios. Under
the independent measure it leaks less in 7 of
16, and one dataset changes its answer depending on the ratio.
So the finding above is not an artefact of 80/10/10.

**Leakage levels are strongly ratio-dependent, in the direction arithmetic
predicts.** A wider test set means fewer training molecules to be near, so
leakage falls for every rule. On ESOL the scaffold rule's MACCS leakage runs
0.386, 0.359, 0.300, 0.093 as the training fraction drops from 0.8 to 0.5. Any
absolute leakage figure quoted in the manuscript is therefore a statement about
80/10/10 and should be labelled as one; what survives re-ratioing is the
comparison between rules, not the levels.

**One ordering reverses outright.** On ESOL under MACCS the scaffold rule leaks
less than the fingerprint rule at all four ratios (0.386 against 0.395 at
80/10/10, widening to 0.093 against 0.301 at 50/25/25). A reader taking the ECFP4
column at face value would have the ordering backwards on that dataset at every
ratio tested.

**Scope.** Four datasets, one seed per cell, three rules. This varies the split
itself, not the attribution comparison across splits, which needs trained models
and is running separately. No rule degenerated at any ratio, so no cell here is
excluded for that reason.

### Backbones compared at matched accuracy and calibration (R1.6) 2026-12-26

`scripts/backbone_matched.py`, `results/backbone_matched.json`, over the
142 committed cells that carry localisation, accuracy and calibration
together, across 8 datasets and five backbones. Nothing is
trained.

**This supersedes the five-backbone result reported above, and reverses its
conclusion.** That analysis averaged localisation per backbone on one dataset,
leaving five points in which accuracy and architecture are perfectly confounded,
and reported Spearman +0.667. Within SynthMotifs itself, over its
22 cells rather than five averages, the same relationship
is +0.038. The earlier figure was five points two
swaps away from nothing; it should not have been read as a relationship, and the
section above is kept, with this correction attached, rather than deleted.

Within each dataset --- so dataset difficulty cannot drive it:

| dataset | cells | rho, accuracy ~ localisation | rho, ECE ~ localisation | distinct accuracies |
| --- | ---: | ---: | ---: | ---: |
| BA-2Motifs | 12 | +0.291 | -0.291 | 2 |
| Benzene | 14 | -0.089 | +0.089 | 2 |
| FluorideCarbonyl | 14 | +0.053 | -0.053 | 2 |
| MUTAG | 22 | -0.120 | -0.113 | 10 |
| MolMotif | 22 | -0.159 | +0.160 | 9 |
| MolMotifHard | 22 | +0.015 | -0.041 | 10 |
| ShapeGGen | 14 | -0.089 | -0.089 | 2 |
| SynthMotifs | 22 | +0.038 | -0.157 | 10 |

Median rho is -0.037 for accuracy, positive in
4 of 8 datasets, and
-0.071 for calibration, positive in
2 of 8. **Neither
predictive quality nor calibration explains localisation within a benchmark.**

**The matched comparison review asked for.** Within a fixed (dataset, attributor,
split) --- same molecules, same method, same split rule --- every pair of
backbones whose accuracies fall within 0.02 is a matched pair, so the
localisation gap across it cannot be an accuracy effect.

| comparison | pairs | median absolute localisation gap | gap > 0.10 |
| --- | ---: | ---: | ---: |
| any two backbones (unmatched) | 80 | 0.084 | 41% |
| matched on accuracy (within 0.02) | 20 | 0.079 | 30% |
| matched on accuracy and ECE (within 0.05) | 19 | 0.079 | 26% |
| matched on accuracy, looser (0.05) | 43 | 0.093 | 44% |

**The backbone effect survives matching.** The median localisation gap between
comparably accurate backbones (0.079) is essentially the
gap between any two backbones (0.084), and matching on
calibration as well leaves it unchanged (0.079). So the
manuscript's backbone claim stands on this evidence: holding the molecules, the
attributor, the split *and* the model's predictive quality fixed, which backbone
produced the model still moves how well the attribution localises.

The tolerances were fixed before the numbers were computed, and the looser cut is
reported as a sensitivity check; it does not change the reading.

## Correction: the matched comparison does not establish what I said it did. 2026-12-26

The matched-pair result above was checked independently and does not support the
conclusion drawn from it. Three defects, all verifiable in
`results/backbone_matched.json`:

**Every one of the 20 matched pairs uses IntegratedGradients.** Not one other
attributor survives matching. The write-up presented "same attributor" as a
control, which it is, while not reporting that the control collapsed the panel to
a single method across four datasets. A result about one attributor was stated as
a result about backbones.

**The matching is on seed means, not on checkpoints.** The `acc` field in the
committed rows is a mean over three seeds, with `acc_sd` running as high as 0.047.
Requiring two cells' means to agree within 0.02 therefore does not make their
underlying checkpoints comparable: two cells can match on the mean while holding
individual models far apart. The largest surviving contrast is GAT against MPNN
on MUTAG scaffold, matched at 0.824 against 0.837 in the means, with a
localisation gap of 0.533 against 0.163 — and that pair is not reliably matched
once the per-seed spread is taken into account.

**The pairs are not independent and nothing conditioned on the predicted class.**
On the saved MUTAG scaffold records, a matched pair can explain different
predicted classes on a substantial minority of the shared molecules, so "the same
molecules" does not mean the same prediction being explained.

**Status: R1.6 is unresolved, in both directions.** The first pass over five
backbones claimed accuracy explains localisation; that was five confounded points.
This pass claimed the backbone effect survives matching; the matching is too weak
to show it. Neither conclusion is supported, and the honest statement is that the
confounder has been *measured imperfectly twice* and not yet separated. Doing it
properly needs per-checkpoint accuracy and calibration rather than seed means, the
predicted class held fixed per molecule, and more than one attributor — which
means re-deriving from per-seed records, not from the pooled table.


**Scope and limits.** Matching shrinks the sample hard --- 20 matched
pairs from 80 --- so this is a modest-sample result, and no p-value
is attached to the gap because the pairs share cells and are not independent.
Every dataset here is a planted or proxy benchmark, since those are the ones with
node-level keys, so this says nothing about matched behaviour on a real
experimental key. Three of the eight datasets have only two distinct accuracy
values, which makes their within-dataset correlation nearly uninformative on its
own.

### Backbones matched at checkpoint level, on shared same-prediction molecules (R1.6) 2026-12-26

`scripts/backbone_matched_v2.py`, `results/backbone_matched_v2.json`. **Supersedes
both earlier attempts**, each of which was withdrawn: the first correlated five
per-backbone averages, the second matched on means over three seeds using one
attributor with nothing holding the predicted class fixed.

This one matches on **per-checkpoint** accuracy, pairs backbones within a fixed
(dataset, split, seed, attributor) so the seed is identical on both sides, joins
the two sides **per molecule on `graph_id`**, and keeps only molecules where both
models predict the same class. Built from the 930 seeded records
recovered by `scripts/checkpoint_provenance.py`; nothing retrained.

| comparison | pairs | attributors | median absolute localisation gap | gap > 0.10 |
| --- | ---: | ---: | ---: | ---: |
| any two backbones | 1800 | 6 | 0.092 | 48% |
| matched on per-checkpoint accuracy (0.02) | 432 | 6 | 0.072 | 44% |
| matched, looser (0.05) | 744 | 6 | 0.069 | 42% |

The panel is balanced — **432 pairs, 72 per attributor across all six**,
over five datasets — and the matching is tight: the median accuracy gap inside a
matched pair is **0.005**.

**Accuracy explains part of the backbone difference, not all of it.** Matching
cuts the median gap from 0.092 to 0.072,
about a fifth, and **44% of matched pairs still differ by
more than 0.10 AUROC**. So the manuscript may say the backbone moves localisation
beyond what predictive quality accounts for; it may not say predictive quality is
irrelevant, and the earlier draft of this section said both at different times.

**Holding the predicted class fixed is doing real work.** Among matched pairs a
median 1.7% of shared molecules
are dropped for disagreeing predictions; among unmatched pairs that figure is
14.5%. Models of differing
accuracy disagree about predictions far more often, which is exactly the
contamination the control removes.

**The size of the backbone effect depends on the attributor, and that is the
finding here:**

| attributor | matched pairs | median absolute localisation gap |
| --- | ---: | ---: |
| PGExplainer | 72 | 0.381 |
| GNNExplainer | 72 | 0.138 |
| IntegratedGradients | 72 | 0.094 |
| InputXGradient | 72 | 0.030 |
| Saliency | 72 | 0.028 |
| GuidedBackprop | 72 | 0.023 |

The gradient methods are close to backbone-invariant at matched accuracy
(GuidedBackprop 0.023, Saliency 0.028, InputXGradient 0.030) while the
learned-mask methods are strongly backbone-dependent (PGExplainer 0.381,
GNNExplainer 0.138). IntegratedGradients sits in the middle at 0.094, which is why
the earlier IntegratedGradients-only panel reported a middling 0.079 and read it
as a result about backbones in general.

**Limits.** Pairs share datasets and seeds and are not independent, so no p-value
is attached. Every dataset here carries a planted or proxy key, so this says
nothing about matched behaviour on a real experimental key. Calibration is
recorded per seed as `calibration_linkage` but is not matched on here.

### Calibration matched too, and the exemplar that carries the point (R1.6) 2026-12-26

Added to `scripts/backbone_matched_v2.py`. `aggregate.json`'s
`calibration_linkage` is **not** a calibration metric --- it correlates confidence
against reliability metrics --- so matching on it would not have been matching on
calibration. Expected calibration error is instead computed per checkpoint from
that checkpoint's own per-molecule `confidence` and `correct` rows.

| comparison | pairs | median absolute localisation gap | gap > 0.10 |
| --- | ---: | ---: | ---: |
| any two backbones | 1800 | 0.092 | 48% |
| matched on per-checkpoint accuracy | 432 | 0.072 | 44% |
| matched on accuracy **and** ECE | 396 | 0.068 | 43% |

Adding calibration to the match changes almost nothing
(0.072 to 0.068 on
396 pairs), so calibration is not the hidden variable behind the
backbone gap either.

**A correction to how the previous section put it.** It said accuracy "explains a
fifth" of the backbone difference. Matching is not an identification strategy and
that phrasing claims a causal decomposition this design cannot support. What is
true is narrower and purely descriptive: *conditioning* on comparable accuracy
reduces the median gap from 0.092 to
0.072. Backbones differ in many ways besides accuracy and
calibration --- receptive field, aggregation, parameter count, optimisation path
--- and nothing here isolates which of them drives the residual.

**The exemplar, which is the strongest single piece of evidence in this work.**
MolMotif, scaffold split, seed 2, PGExplainer, AttentiveFP against GAT:

| | AttentiveFP | GAT |
| --- | ---: | ---: |
| accuracy | 0.990 | 1.000 |
| expected calibration error | 0.014 | 0.007 |
| mean per-molecule GT AUROC | **0.958** | **0.087** |

Both models predict essentially perfectly, are matched on accuracy and on
calibration, and agree on the predicted class for 198 of 200 shared molecules. On
the 89 molecules where the key is scorable for both, the same explainer locates
the planted motif almost perfectly on one and lands **far below chance** on the
other. It replicates: the random split gives 0.999 against 0.162 at seed 2 and
1.000 against 0.244 at seed 0.

This is the paper's thesis in one row. A model can be accurate, confident and
well-calibrated, and the explanation of its correct predictions can still point at
the wrong atoms --- so predictive performance cannot be used as a proxy for
explanation quality, and an explainer's score cannot be reported without the
backbone it was computed on.

**Status: partially resolved, not resolved.** Accuracy and calibration are now
matched at checkpoint level with the predicted class held fixed, which is what was
asked. What remains open: the residual gap is not attributed to anything, no
p-value is appropriate because pairs share datasets and seeds, implementation
differences between backbones are not separated from architecture, and every key
in the panel is planted or proxy.

## Benchmark validity: does the model use the answer key?

Computed by `scripts/validity_gate.py` from the committed per-molecule records;
full report in `results/VALIDITY_GATE.md`. A molecule **passes** when occluding
its ground-truth atoms moves the prediction more than occluding everything else
(`rationale_reliance > 0.5`, the rule in `molsanity/audit/rationale.py`). On a
molecule that fails, a low attribution score is a fact about the model, not
about the attribution — the Faber et al. (KDD 2021) objection.

Counts are of distinct (model, molecule) pairs: a molecule is audited once per
attributor, but its reliance does not depend on the attributor, so the raw
appearances are deduplicated. That independence is now checked rather than
assumed, and on **51 molecules it fails** — see *Arms that were not comparing
the same thing* below; the median reliance over a molecule's arms is used, so no
single arm can flip a verdict.

### Precondition: the instrument does not work everywhere

The gate removes atoms and watches the prediction move, so it means nothing
where nothing moves. Total movement is recoverable exactly from the records as
`|rationale_delta_gt| / |rationale_reliance|`:

| dataset | mean total movement | instrument |
| --- | ---: | --- |
| MolMotifHard | 1.0668 | works |
| FluorideCarbonyl | 0.7423 | works |
| MolMotif | 0.7110 | works |
| Benzene | 0.6895 | works |
| SynthMotifs | 0.6260 | works |
| MUTAG | 0.3446 | works |
| BA-2Motifs | 0.0337 | **inert** |
| ShapeGGen | 0.0105 | **inert** |

On **BA-2Motifs, zeroing the features of 20 of a graph's 25 nodes changes the
predicted probability by 0.020**, while the model classifies at 93.2% accuracy
and is not saturated (mean confidence 0.697). Occlusion here zeroes node
*features* and leaves `edge_index` intact (`molsanity/audit/occlusion.py`), so a
model that classifies from topology alone is invisible to it. BA-2Motifs and
ShapeGGen therefore get **no survival claim either way**: a near-zero numerator
over a near-zero denominator is not evidence that the benchmark is invalid, and
reading it as such would be a mistake. They are excluded from every total below.

### Survival on the six benchmarks where the instrument works

**53.7% of 5,031 molecules survive the gate** (75.0% under the weaker rule that
the ground truth need only move the prediction in the right direction).

| dataset | molecules | survive | survival | survival (weak) |
| --- | ---: | ---: | ---: | ---: |
| FluorideCarbonyl | 254 | 243 | 95.7% | 98.8% |
| Benzene | 262 | 193 | 73.7% | 73.7% |
| SynthMotifs | 2,000 | 1,207 | 60.4% | 82.2% |
| MolMotif | 955 | 523 | 54.8% | 67.3% |
| MolMotifHard | 1,005 | 489 | 48.7% | 77.3% |
| MUTAG | 555 | 48 | 8.6% | 47.4% |
| **all** | **5,031** | **2,703** | **53.7%** | **75.0%** |

The two rules rank these similarly but not identically (Spearman rho = 0.714,
n = 6); the best and worst are the same under both, so only the extremes should
be read as rank claims.

Losing molecules is not losing the benchmark, so the arms and groups that stay
usable are counted separately — an attributor arm needs five surviving
molecules, and ranking attributors against each other needs four surviving arms
in a group:

| dataset | arms kept | rankable groups, before → after |
| --- | ---: | ---: |
| Benzene | 14/14 | 2 → 2 |
| FluorideCarbonyl | 14/14 | 2 → 2 |
| SynthMotifs | 21/22 | 2 → 2 |
| MolMotif | 19/22 | 2 → 2 |
| MUTAG | 15/22 | 2 → 2 |
| MolMotifHard | 15/22 | 2 → 1 |

**MUTAG survives as a rankable benchmark, but on 48 molecules rather than 555.**
MolMotifHard loses its random-split group. No other benchmark here loses a group.

### Validity depends on the model, and is not predictable from the architecture

Over the **same 903 molecules** (the four datasets every backbone was run on,
inert ones excluded), pooled survival differs sharply by backbone:

| backbone | molecules | survival |
| --- | ---: | ---: |
| AttentiveFP | 903 | 63.7% |
| GCN | 903 | 58.6% |
| GINE | 903 | 51.5% |
| MPNN | 903 | 40.3% |
| GAT | 903 | 37.0% |

The comparison is paired, so the extremes are tested directly: AttentiveFP and
GAT disagree about 249 molecules, 245 used by AttentiveFP alone against 4 by GAT
alone, exact McNemar **p = 3.5e-67**.

**That pooled ordering is an aggregation artefact and must not be reported as an
architecture effect.** Within each benchmark it does not hold:

| dataset | AttentiveFP | GCN | GINE | MPNN | GAT |
| --- | ---: | ---: | ---: | ---: | ---: |
| MUTAG | 0.0% | 13.5% | 27.9% | 1.8% | 0.0% |
| MolMotif | 98.4% | 41.4% | 36.1% | 0.0% | 97.9% |
| MolMotifHard | 99.0% | 25.4% | 25.9% | 69.7% | 23.4% |
| SynthMotifs | 47.0% | 96.0% | 78.2% | 55.5% | 25.0% |

Three different backbones lead at least one benchmark, and the per-benchmark
rankings are essentially uncorrelated with each other (**mean pairwise Spearman
rho = −0.017** over the 6 dataset pairs). AttentiveFP relies on the key for 99.0%
of MolMotifHard and 0.0% of MUTAG; MPNN for 0.0% of MolMotif and 69.7% of
MolMotifHard.

What is supported is a statement about the **(model, benchmark) pair**: whether a
benchmark's answer key is valid ranges from 0% to 99% depending on which model
was trained on it, and cannot be read off the benchmark alone or predicted from
the architecture. That makes a single-number validity claim for a benchmark
underspecified — this project's own included — which is the point that matters.
It is weaker than an ordering of architectures, and is not written as one.

### Does gating change which attributor you would pick?

Re-running the selection test on surviving molecules only (11 cells, GINE, inert
datasets excluded) lowers the mean selection cost from 0.295 to 0.169 and raises
exactly-correct picks from 4/11 to 6/11, helping in 4 cells and hurting in 2. An
exact paired sign-flip test over the 6 cells that moved gives **p = 0.219**: the
direction is consistent but this does not clear 0.05, so the gate is a motivated
procedure with a suggestive effect, **not a demonstrated fix**.

### Arms that were not comparing the same thing

Found 2026-12-19 while checking the gate's deduplication premise. Reliance is
computed from the model and the ground-truth mask alone
(`molsanity/audit/rationale.py` takes no attribution), so sibling arms must
report the same value for the same molecule. On 51 molecules they do not. The
cause is not reliance: two arms were audited against a **different predictor and
a different molecule sample** from the rest of their block.

Measured by `msdata.odd_sample_arms` / `msdata.prediction_consensus` over the
committed records, and confirmed independently by
`molsanity.benchmark.crossed.prediction_consensus`, the implementation built for
the GraphMask defect, run here with every attributor as the suspect rather than
only GraphMask:

| family | arm | molecules outside the shared sample | shared molecules | predicted class differs | max confidence gap |
| --- | --- | ---: | ---: | ---: | ---: |
| Benzene / GINE / random | PGExplainer | 145 of 200 | 55 | **20** | 0.464 |
| FluorideCarbonyl / GINE / random | SubgraphX | 145 of 200 | 55 | 1 | 0.436 |

In each family the other six arms agree with each other exactly
(`n_consensus = 1`), which is the premise that makes the comparison meaningful;
2 of 116 comparable arms diverge. The odd arm differs per dataset, so this is
not an attributor-specific bug: it is the sampler and the predictor state of
whichever cell was run separately.

Consequences, all applied: those two arms are printed in Table 1 but marked and
excluded from the bolded within-block comparison, which assumes a common
molecule set; the Faber partition takes the median reliance per molecule; and
the cells are queued for a re-run under the frozen predictor and the shared
sample (`TASKS.md`). The existing consensus check could have caught this at any
time — it was only ever pointed at GraphMask.

### Comparability census over every records root

The check is now a gate rather than something run by hand
(`molsanity/audit/consensus_gate.py`, `make consensus-gate ROOT=<root>`), it runs
at the end of every sweep from `run_all`, and it tests both preconditions at
once: that an arm shares its family's molecules — in **both** directions, so an
arm *missing* some of the block's molecules is caught as well as one that adds
its own — and that it agrees with its siblings about the predicted class and
confidence. Families are keyed by (dataset, backbone, split, **seed**), because
two seeds are two checkpoints and ought to disagree.

Run over every committed records root:

| root | arms | families | flagged as stored | flagged as published |
| --- | ---: | ---: | ---: | ---: |
| `audit` | 116 | 18 | 2 | **2** |
| `crossed` | 48 | 8 | 4 | 0 |
| `crossed_hard` | 48 | 8 | 4 | 0 |
| `crossed_mm` | 48 | 8 | 0 | 0 |
| `crossed_repro` | 24 | 4 | 0 | 0 |
| `crippen` | 20 | 4 | 0 | 0 |
| `crippen_gps` | 20 | 4 | 0 | 0 |
| total | 324 | 54 | — | **2** |

Two readings per root because the GraphMask repair was published as an overlay,
not an in-place rewrite: the defective records are still on disk under
`crossed/` and `crossed_hard/`, and the recomputed cells live in
`gm_revalidation/`. Reading the root alone flags all 8 pre-repair GraphMask arms
(MUTAG and MolMotifHard, GINE and GPS, two seeds each); reading it with the
overlay applied clears every one of them. That is the paper's repair claim
checked by a third, independently written implementation rather than asserted —
and the same eight arms are *not* flagged in `crossed_mm`, where GraphMask was
run without the defect at all.

So across 324 arms in 54 families, exactly the two arms in the table above are
not comparable with their block as published. A further 66 families in the
`audit` root hold fewer than three arms, where a disagreement names no culprit —
but they are not one case: **62 hold a single arm**, so no within-block
comparison exists there to be wrong, and the remaining **4 hold two arms**,
which the gate compares directly against each other. Two of those four record a
real predicted class and confidence (ClinTox) and agree; the other two are
regression cells (ESOL), which record `confidence: NaN` and a constant
placeholder `pred`, so agreement about the model cannot be established for them
in either direction and they are reported as un-checkable rather than as
passing. The full report, regenerated by the same code the manuscript's macros
read, is `results/CONSENSUS_GATE.md` (`make consensus-census`).

Threshold headroom, measured rather than chosen: the largest confidence gap any
*agreeing* arm shows anywhere in the repository is 3.1e-07, and the smallest a
flagged arm reaches is 0.19 — three orders of magnitude of clearance on each
side of the 1e-4 cut, and every tolerance in [1e-6, 1e-3] gives identical
verdicts on every root (pinned by `tests/test_consensus_gate.py`).

The per-seed selection re-run is **complete and clean**: all **210 arms in 30
families, nothing flagged**, landed at `results/artifacts/selection/` and now
the eighth root in the census above. Both arms flagged above have defect-free
three-seed replacements in it. `Benzene__GINE__PGExplainer__random` agrees with
its block exactly at all three seeds (200 of 200 molecules shared, zero class or
confidence differences), and so does
`FluorideCarbonyl__GINE__SubgraphX__random`. Whether Table 1 should quote those
replacements is a decision, not a computation, and is open in `TASKS.md`.

The check also runs on the way in: `scripts/land_arm.py` refuses to land a run
holding an uncomparable arm. Nothing stood between the two defective arms and
every downstream table the first time.

### The selection test asked once per checkpoint

Reviewer 1 asked for the headline seed by seed rather than pooled. The completed
re-run makes that askable properly: 70 cells × 3 seeds, every arm of a (cell,
seed) audited over the same 200 molecules against the same frozen predictor.
`scripts/selection_rerun.py` runs the selection test once per (dataset,
backbone, split, **seed**) instead of once per cell, because a practitioner
holds a checkpoint, not an across-seed mean. Full report in
`results/SELECTION_RERUN.md` (`make selection-rerun`); 21 tests in
`tests/test_selection_rerun.py` pin it.

- **30 families, all 30 tested**, none excluded by the chance floor — the
  weakest checkpoint in the re-run tests at AUC **0.752**
  (`MUTAG/GINE/scaffold` seed 2, accuracy 0.585).
- **78 of 90 per-seed selections pick an attributor the ground truth does not
  rank best.** 71 of those 78 survive Benjamini–Hochberg at 0.05 (p ≤ 0.0455)
  on the paired ground-truth gap over the shared molecules.
- **But 19 of those 71 have a median paired gap of exactly 0** — significant by
  rank, no difference on the median molecule. Counting all 71 as the cost of a
  wrong selection would credit a rank rejection with a difference it did not
  measure. The defensible count is **51 of 90**: both BH-significant and at
  least 0.10 AUROC worse on the median shared molecule.
- **0 of 10 families reach the same verdict at every seed.** Not one cell gives
  the same answer three times.
- **Only 2 of 10 families even agree on which attributor the ground truth ranks
  best.** For the other eight, the quantity the selection test is trying to
  recover is itself a property of the checkpoint rather than of the attributor.
  Families whose *pick* is stable across all three seeds, by metric: occlusion ρ
  2, Fidelity+ 1, characterization 2, of 10.

This is a negative result for the pooled framing, and it is the strongest
caveat the re-run produced: a selection verdict reported per cell is an average
over genuine per-checkpoint disagreement, not a point estimate with seed noise
around it. It does not move any published number — `msdata` reads
`results/artifacts/audit` and nothing else, and this root is separate on
purpose — but what the paper should say in light of it is open in `TASKS.md`.

### The gating result does not depend on the attributor pool

Two attributors are missing from parts of the design for reasons that have
nothing to do with the result: SubgraphX was omitted from the cross-backbone
extension because it cost 14.12 of the GINE re-run's 15.44 hours, and
PGExplainer cannot be instantiated on AttentiveFP at all (LIMITATIONS.md). So
the gating comparison was re-asked on the GINE records with the pool cut from
seven attributor arms to six and then to five, dropping those two in turn.
Computed by `selection_rerun.attributor_insensitivity`, printed in
`results/SELECTION_RERUN.md`:

| arms in pool | dropped | paired cells | stable, ungated → gated | improved / worsened | McNemar _p_ |
|---|---|---|---|---|---|
| 7 | — | 8 | 2 → 6 | 5 / 1 | 0.219 |
| 6 | SubgraphX | 8 | 2 → 6 | 5 / 1 | 0.219 |
| 5 | SubgraphX, PGExplainer | 8 | 2 → 6 | 5 / 1 | 0.219 |

Identical in every column. The direction is a property of the gate, not of
which attributors happened to be affordable. This does not make the effect
significant — _p_ = 0.219 either way — it removes one way the eventual number
could have been an artefact.

**On GINE.** The same question re-asked on the four-backbone extension gives a
different answer: there the counts move with the pool and the invariance does
not hold. See the next section.

### The gate's direction does not survive the extension across backbones — a negative result

The paragraph above, and the gating paragraph in the manuscript, rest on one
backbone. The manuscript says so and names the cross-backbone extension as
outstanding. That extension has now run: `configs/selection_backbones.yaml`,
four backbones (GCN, GAT, AttentiveFP, MPNN) × five ground-truth datasets ×
six attributors × two splits × three seeds = 720 cell-runs, landed at
`results/artifacts/selection_backbones/` with 0 failed cells and a
comparability gate that passes over 120 families of 6 arms with 0 flagged and
0 disagreeing pairs.

**It does not reproduce the direction. It reverses it.** Computed by
`scripts/selection_rerun.py`, printed in `results/SELECTION_BACKBONES.md`:

| records root | backbones | paired families | stable, ungated → gated | improved / worsened | McNemar _p_ |
|---|---|---|---|---|---|
| `selection` | GINE | 8 | 2 → 6 | 5 / 1 | 0.219 |
| `selection_backbones` | GCN, GAT, AttentiveFP, MPNN | 29 | 15 → 13 | **0 / 2** | 0.500 |

Not one family of the 29 improved under gating, and two worsened
(`FluorideCarbonyl/MPNN/scaffold`, `MolMotifHard/GCN/random`). On GINE, five of
eight improved. The two backbone sets are disjoint — GINE is not in the
extension — so this is not a failure to replicate the same cells but a finding
that the effect is absent on every other backbone tested.

Three things that bear on how to read it, none of which rescue the direction:

- **The baseline differs.** Ungated, 15 of 29 families (52%) were already
  stable on the four backbones against 2 of 8 (25%) on GINE, so there was less
  room to improve. That is a ceiling consideration, not an explanation of why
  *zero* improved and two got worse.
- **The gate empties more cells here**: 11 of 40 families, including all four
  backbones' MUTAG arms on both splits. Those are reported as emptied, not
  dropped, exactly as on GINE.
- **Pool invariance fails on this root.** Cutting the pool from six arms to
  five moves the counts (15 → 16 ungated, 13 → 14 gated), where on GINE all
  three subsets were identical. `attributor_insensitivity` returns
  `invariant: False`.

| arms in pool | dropped | paired | stable, ungated → gated | improved / worsened | McNemar _p_ |
|---|---|---|---|---|---|
| 6 | — | 29 | 15 → 13 | 0 / 2 | 0.500 |
| 6 | SubgraphX (absent anyway) | 29 | 15 → 13 | 0 / 2 | 0.500 |
| 5 | SubgraphX, PGExplainer | 29 | 16 → 14 | 0 / 2 | 0.500 |

**What this does and does not establish.** It does not show the gate is
worthless: _p_ = 0.500 is no more a claim of harm than _p_ = 0.219 was a claim
of benefit, and 0/2 on 29 families is consistent with no effect. What it
establishes is that the GINE direction is **backbone-specific and does not
generalise**, which is the one thing the extension was run to find out. Any
statement that gating stabilises the ground-truth ranking is a statement about
GINE, and the manuscript must say so or drop it.

No published number moved on its own: `paper/figs/msdata.py` reads only
`results/artifacts/audit`, and `make_tables.py` computes the GINE gating macros
from `results/artifacts/selection`. Landing this arm changed nothing in the
manuscript by itself except, on the next regeneration, the count of arms on
disk that are outside the archived release tag, which genuinely grew by one.

**The manuscript now reports both,** at the author's direction (2026-12-20):
the gating paragraph names GINE, a new paragraph gives the extension's numbers
in full, and the abstract states `6 of 8` on GINE beside `improves 0 of 29` on
the other four backbones. A second macro block reads this root into `nGateBB*`,
so none of those figures is typed by hand. Pooling the two roots was considered
and rejected — different attributor pools, and baselines of 25% against 52%
already-stable — because it would average away the backbone-specificity that is
the finding.

### Model selection in the completed re-run

30 distinct trainings (one per dataset × split × seed; every attributor of a
seed shares the checkpoint, verified by `config_hash` and by the comparability
gate). `MODEL_SELECTION_VERSION = 2` sets `min_select_epoch = 7` for all 30.

- Selected epochs: 7, 7, 7, 7, 7, 9, 10, 10, 14, 17, 19, 19, 20, 21, 23, 25, 25,
  27, 32, 79, 86, 89, 121, 122, 126, 136, 138, 142, 143, 150. **None inside the
  warmup**, by construction.
- **The warmup guard is binding on 5 of the 30**, not inert. All five are
  Benzene/GINE, whose validation AUC reaches 1.000 at epoch 4–6; the unguarded
  argmax sat inside the warmup and the guard moved selection to epoch 7. All
  five test at AUC 1.000 either way, so the guard changed which checkpoint was
  selected without changing any conclusion — but the earlier claim that it
  "cannot move a run whose best epoch already sits past the warmup, which is
  every healthy cell observed" is not true of this run. Corrected in
  `LIMITATIONS.md`.
- Test AUC spans 0.752 to 1.000; **nothing at or below chance**, so the chance
  floor excludes nothing here. The pre-guard pass of this same re-run had
  `MUTAG/GINE/scaffold` seed 2 at 0.240 — that is what the guard fixed.
- Three config hashes are each shared by three families (Benzene,
  FluorideCarbonyl and MolMotifHard at the same seed on the random split). The
  hash covers the training configuration, which is identical across those
  datasets; the checkpoint paths are namespaced by dataset and the models
  differ (selected epochs 9/138/20 at seed 0, test AUC 1.000/0.974/0.999). No
  checkpoint is shared between families. Recorded because it looks alarming and
  is not.

## Classification audit matrix (dataset × backbone × attributor)

| dataset | backbone | attributor | split | n_mol | acc | auc | gt_auroc | gt_auprc | motif_top1 | occ_spearman | occ_top1 | fid+ | fid- | sparsity | ece |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BACE | GCN | IntegratedGradients | scaffold | 30 | 0.133 | 0.224 | — | — | 0.776 | 0.766 | 0.900 | 0.597 | 0.597 | 0.785 | 0.398 |
| BACE | GINE | GNNExplainer | scaffold | 30 | 0.433 | 0.434 | — | — | 0.835 | -0.128 | 0.167 | 0.064 | 0.214 | 0.786 | 0.189 |
| BACE | GINE | InputXGradient | scaffold | 30 | 0.433 | 0.434 | — | — | 0.841 | -0.159 | 0.167 | 0.079 | 0.171 | 0.783 | 0.189 |
| BACE | GINE | IntegratedGradients | scaffold | 30 | 0.433 | 0.434 | — | — | 0.884 | -0.252 | 0.167 | 0.074 | 0.202 | 0.780 | 0.189 |
| BACE | GINE | Saliency | scaffold | 30 | 0.433 | 0.434 | — | — | 0.873 | -0.174 | 0.167 | 0.097 | 0.173 | 0.785 | 0.189 |
| BBBP | GAT | IntegratedGradients | scaffold | 30 | 0.967 | 0.888 | — | — | 0.810 | -0.808 | 0.000 | -0.069 | -0.069 | 0.778 | 0.024 |
| BBBP | GCN | IntegratedGradients | scaffold | 30 | 0.833 | 0.888 | — | — | 0.781 | -0.316 | 0.233 | 0.005 | -0.096 | 0.773 | 0.016 |
| BBBP | GINE | GNNExplainer | scaffold | 30 | 0.967 | 0.805 | — | — | 0.823 | -0.367 | 0.067 | 0.021 | -0.077 | 0.778 | 0.059 |
| BBBP | GINE | GuidedBackprop | scaffold | 30 | 0.967 | 0.805 | — | — | 0.876 | -0.530 | 0.000 | -0.016 | -0.037 | 0.775 | 0.059 |
| BBBP | GINE | InputXGradient | scaffold | 30 | 0.967 | 0.805 | — | — | 0.839 | -0.620 | 0.000 | -0.016 | -0.047 | 0.769 | 0.059 |
| BBBP | GINE | IntegratedGradients | scaffold | 30 | 0.967 | 0.805 | — | — | 0.773 | -0.430 | 0.000 | 0.006 | -0.054 | 0.775 | 0.059 |
| BBBP | GINE | PGExplainer | scaffold | 30 | 0.967 | 0.805 | — | — | 0.422 | -0.185 | 0.367 | -0.055 | -0.059 | 0.635 | 0.059 |
| BBBP | GINE | Saliency | scaffold | 30 | 0.967 | 0.805 | — | — | 0.826 | -0.627 | 0.000 | -0.029 | -0.033 | 0.773 | 0.059 |
| ClinTox | GINE | GNNExplainer | scaffold | 30 | 0.567 | 0.820 | — | — | 0.483 | 0.927 | 0.700 | 0.375 | 0.356 | 0.848 | 0.207 |
| ClinTox | GINE | InputXGradient | scaffold | 30 | 0.567 | 0.820 | — | — | 0.793 | 0.139 | 0.567 | 0.356 | 0.356 | 0.749 | 0.207 |
| ClinTox | GINE | IntegratedGradients | scaffold | 30 | 0.567 | 0.820 | — | — | 0.724 | 0.085 | 0.633 | 0.356 | 0.356 | 0.755 | 0.207 |
| ClinTox | GINE | Saliency | scaffold | 30 | 0.567 | 0.820 | — | — | 0.790 | 0.145 | 0.567 | 0.356 | 0.356 | 0.749 | 0.207 |
| DILI | GINE | GNNExplainer | scaffold | 30 | 0.800 | 0.824 | — | — | 0.826 | -0.044 | 0.433 | 0.080 | 0.154 | 0.782 | 0.141 |
| DILI | GINE | InputXGradient | scaffold | 30 | 0.800 | 0.824 | — | — | 0.858 | -0.126 | 0.433 | 0.075 | 0.122 | 0.780 | 0.141 |
| DILI | GINE | IntegratedGradients | scaffold | 30 | 0.800 | 0.824 | — | — | 0.847 | -0.101 | 0.433 | 0.073 | 0.128 | 0.781 | 0.141 |
| DILI | GINE | Saliency | scaffold | 30 | 0.800 | 0.824 | — | — | 0.851 | -0.128 | 0.433 | 0.056 | 0.134 | 0.782 | 0.141 |
| MUTAG | AttentiveFP | IntegratedGradients | scaffold | 20 | 0.650 | 0.967 | 0.132 | 0.150 | 0.993 | -0.880 | 0.000 | 0.002 | 0.012 | 0.771 | 0.235 |
| MUTAG | GAT | IntegratedGradients | scaffold | 20 | 0.750 | 0.890 | 0.130 | 0.151 | 0.992 | 0.268 | 0.600 | 0.189 | 0.247 | 0.771 | 0.155 |
| MUTAG | GCN | IntegratedGradients | scaffold | 20 | 0.750 | 0.912 | 0.203 | 0.222 | 0.989 | 0.175 | 0.600 | 0.123 | 0.228 | 0.767 | 0.138 |
| MUTAG | GINE | GNNExplainer | scaffold | 20 | 0.800 | 0.857 | 0.491 | 0.347 | 0.987 | 0.279 | 0.350 | 0.113 | 0.278 | 0.771 | 0.117 |
| MUTAG | GINE | GuidedBackprop | scaffold | 20 | 0.800 | 0.857 | 0.112 | 0.144 | 0.990 | 0.341 | 0.350 | 0.272 | 0.229 | 0.771 | 0.117 |
| MUTAG | GINE | InputXGradient | scaffold | 20 | 0.800 | 0.857 | 0.042 | 0.134 | 0.998 | 0.398 | 0.350 | 0.251 | 0.225 | 0.771 | 0.117 |
| MUTAG | GINE | IntegratedGradients | random | 20 | 0.700 | 0.781 | 0.075 | 0.183 | 0.967 | 0.587 | 0.800 | 0.211 | 0.200 | 0.776 | 0.271 |
| MUTAG | GINE | IntegratedGradients | scaffold | 20 | 0.800 | 0.857 | 0.540 | 0.405 | 0.979 | 0.414 | 0.350 | 0.252 | 0.245 | 0.771 | 0.117 |
| MUTAG | GINE | PGExplainer | scaffold | 20 | 0.800 | 0.857 | 0.401 | 0.211 | 1.000 | 0.118 | 0.350 | 0.026 | 0.294 | 0.755 | 0.117 |
| MUTAG | GINE | Saliency | random | 20 | 0.700 | 0.781 | 0.022 | 0.176 | 0.983 | 0.541 | 0.800 | 0.209 | 0.203 | 0.770 | 0.271 |
| MUTAG | GINE | Saliency | scaffold | 20 | 0.800 | 0.857 | 0.026 | 0.131 | 0.997 | 0.376 | 0.350 | 0.267 | 0.230 | 0.771 | 0.117 |
| MUTAG | MPNN | IntegratedGradients | scaffold | 20 | 0.750 | 0.868 | 0.356 | 0.274 | 0.985 | 0.191 | 0.600 | 0.263 | 0.312 | 0.768 | 0.129 |
| SIDER | GCN | IntegratedGradients | scaffold | 30 | 0.500 | 0.668 | — | — | 0.843 | -0.512 | 0.333 | 0.014 | -0.059 | 0.716 | 0.073 |
| SIDER | GINE | GNNExplainer | scaffold | 30 | 0.633 | 0.661 | — | — | 0.816 | 0.490 | 0.833 | 0.038 | 0.196 | 0.732 | 0.110 |
| SIDER | GINE | InputXGradient | scaffold | 30 | 0.633 | 0.661 | — | — | 0.878 | 0.576 | 0.867 | 0.088 | 0.196 | 0.716 | 0.110 |
| SIDER | GINE | IntegratedGradients | scaffold | 30 | 0.633 | 0.661 | — | — | 0.836 | 0.493 | 0.800 | 0.068 | 0.196 | 0.715 | 0.110 |
| SIDER | GINE | Saliency | scaffold | 30 | 0.633 | 0.661 | — | — | 0.887 | 0.571 | 0.867 | 0.093 | 0.201 | 0.720 | 0.110 |
| SynthMotifs | AttentiveFP | IntegratedGradients | scaffold | 20 | 0.600 | 0.510 | 0.821 | 0.453 | 0.141 | 0.643 | 0.300 | 0.014 | 0.072 | 0.793 | 0.091 |
| SynthMotifs | GAT | IntegratedGradients | scaffold | 20 | 0.900 | 0.990 | 0.718 | 0.549 | 0.177 | 0.527 | 0.500 | 0.102 | 0.047 | 0.790 | 0.241 |
| SynthMotifs | GCN | IntegratedGradients | scaffold | 20 | 0.900 | 1.000 | 0.920 | 0.687 | 0.168 | 0.096 | 0.300 | 0.055 | 0.040 | 0.793 | 0.271 |
| SynthMotifs | GINE | GNNExplainer | scaffold | 20 | 1.000 | 1.000 | 0.498 | 0.246 | 0.043 | -0.017 | 0.050 | 0.101 | 0.099 | 0.800 | 0.000 |
| SynthMotifs | GINE | GuidedBackprop | scaffold | 20 | 1.000 | 1.000 | 0.966 | 0.845 | 0.152 | 0.059 | 0.050 | 0.118 | 0.086 | 0.797 | 0.000 |
| SynthMotifs | GINE | InputXGradient | scaffold | 20 | 1.000 | 1.000 | 0.964 | 0.866 | 0.220 | 0.014 | 0.100 | 0.114 | 0.102 | 0.795 | 0.000 |
| SynthMotifs | GINE | IntegratedGradients | random | 20 | 1.000 | 1.000 | 0.590 | 0.489 | 0.194 | -0.026 | 0.050 | 0.102 | 0.211 | 0.785 | 0.001 |
| SynthMotifs | GINE | IntegratedGradients | scaffold | 20 | 1.000 | 1.000 | 0.742 | 0.633 | 0.225 | 0.073 | 0.050 | 0.109 | 0.100 | 0.792 | 0.000 |
| SynthMotifs | GINE | PGExplainer | scaffold | 20 | 1.000 | 1.000 | 0.360 | 0.220 | 0.393 | 0.106 | 0.000 | 0.064 | 0.126 | 0.787 | 0.000 |
| SynthMotifs | GINE | Saliency | scaffold | 20 | 1.000 | 1.000 | 0.983 | 0.935 | 0.199 | 0.022 | 0.050 | 0.123 | 0.074 | 0.778 | 0.000 |
| SynthMotifs | MPNN | IntegratedGradients | scaffold | 20 | 0.850 | 0.910 | 0.807 | 0.400 | 0.224 | -0.104 | 0.300 | 0.041 | 0.030 | 0.798 | 0.267 |
| SynthMotifsXL | GINE | GNNExplainer | random | 120 | 1.000 | 1.000 | 0.501 | 0.259 | 0.041 | 0.033 | 0.167 | 0.364 | 0.472 | 0.800 | 0.000 |
| SynthMotifsXL | GINE | GuidedBackprop | random | 120 | 1.000 | 1.000 | 1.000 | 0.998 | 0.164 | 0.529 | 0.517 | 0.495 | 0.006 | 0.800 | 0.000 |
| SynthMotifsXL | GINE | InputXGradient | random | 120 | 1.000 | 1.000 | 0.989 | 0.958 | 0.239 | 0.393 | 0.150 | 0.493 | 0.089 | 0.798 | 0.000 |
| SynthMotifsXL | GINE | IntegratedGradients | random | 120 | 1.000 | 1.000 | 0.987 | 0.945 | 0.257 | 0.403 | 0.375 | 0.493 | 0.021 | 0.797 | 0.000 |
| SynthMotifsXL | GINE | PGExplainer | random | 120 | 1.000 | 1.000 | 0.269 | 0.165 | 0.389 | -0.227 | 0.000 | 0.050 | 0.487 | 0.773 | 0.000 |
| SynthMotifsXL | GINE | Saliency | random | 120 | 1.000 | 1.000 | 0.990 | 0.962 | 0.214 | 0.424 | 0.150 | 0.492 | 0.127 | 0.798 | 0.000 |
| Tox21 | GINE | GNNExplainer | scaffold | 30 | 1.000 | 0.827 | — | — | 0.719 | 0.010 | 0.367 | -0.066 | -0.061 | 0.786 | 0.054 |
| Tox21 | GINE | InputXGradient | scaffold | 30 | 1.000 | 0.827 | — | — | 0.704 | -0.409 | 0.167 | -0.075 | -0.060 | 0.780 | 0.054 |
| Tox21 | GINE | IntegratedGradients | scaffold | 30 | 1.000 | 0.827 | — | — | 0.713 | -0.339 | 0.200 | -0.080 | -0.062 | 0.779 | 0.054 |
| Tox21 | GINE | Saliency | scaffold | 30 | 1.000 | 0.827 | — | — | 0.697 | -0.391 | 0.167 | -0.073 | -0.063 | 0.780 | 0.054 |
| hERG | GCN | IntegratedGradients | scaffold | 30 | 0.900 | 0.802 | — | — | 0.665 | 0.711 | 0.867 | 0.589 | 0.590 | 0.776 | 0.098 |
| hERG | GINE | GNNExplainer | scaffold | 30 | 0.733 | 0.784 | — | — | 0.725 | 0.066 | 0.633 | 0.094 | 0.408 | 0.786 | 0.070 |
| hERG | GINE | InputXGradient | scaffold | 30 | 0.733 | 0.784 | — | — | 0.633 | 0.342 | 0.600 | 0.410 | 0.408 | 0.779 | 0.070 |
| hERG | GINE | IntegratedGradients | scaffold | 30 | 0.733 | 0.784 | — | — | 0.673 | 0.431 | 0.700 | 0.411 | 0.408 | 0.784 | 0.070 |
| hERG | GINE | Saliency | scaffold | 30 | 0.733 | 0.784 | — | — | 0.626 | 0.343 | 0.533 | 0.409 | 0.408 | 0.784 | 0.070 |

## Regression audit matrix

| dataset | backbone | attributor | split | n_mol | rmse | mae | r2 | motif_top1 | occ_spearman | occ_top1 | fid+ | fid- | sparsity |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ESOL | GAT | IntegratedGradients | scaffold | 20 | 1.092 | 0.880 | 0.694 | 0.799 | -0.481 | 0.150 | -0.115 | -0.995 | 0.730 |
| ESOL | GCN | IntegratedGradients | scaffold | 20 | 1.142 | 0.868 | 0.665 | 0.821 | -0.820 | 0.100 | -1.321 | -1.996 | 0.720 |
| ESOL | GINE | GNNExplainer | scaffold | 20 | 1.132 | 0.918 | 0.671 | 0.828 | -0.770 | 0.100 | -0.798 | -1.288 | 0.772 |
| ESOL | GINE | GuidedBackprop | scaffold | 20 | 1.132 | 0.918 | 0.671 | 0.659 | -0.741 | 0.150 | -0.582 | -1.326 | 0.789 |
| ESOL | GINE | InputXGradient | scaffold | 20 | 1.132 | 0.918 | 0.671 | 0.881 | -0.793 | 0.100 | -1.016 | -1.219 | 0.722 |
| ESOL | GINE | IntegratedGradients | scaffold | 20 | 1.132 | 0.918 | 0.671 | 0.834 | -0.798 | 0.100 | -1.044 | -1.235 | 0.731 |
| ESOL | GINE | Saliency | scaffold | 20 | 1.132 | 0.918 | 0.671 | 0.878 | -0.798 | 0.100 | -0.996 | -1.234 | 0.727 |
| FreeSolv | GCN | IntegratedGradients | scaffold | 20 | 2.567 | 2.048 | 0.538 | 0.782 | -0.434 | 0.400 | -0.046 | -0.935 | 0.745 |
| FreeSolv | GINE | GNNExplainer | scaffold | 20 | 2.347 | 1.733 | 0.614 | 0.766 | -0.600 | 0.350 | -0.424 | -0.985 | 0.755 |
| FreeSolv | GINE | InputXGradient | scaffold | 20 | 2.347 | 1.733 | 0.614 | 0.805 | -0.370 | 0.450 | -0.364 | -0.943 | 0.714 |
| FreeSolv | GINE | IntegratedGradients | scaffold | 20 | 2.347 | 1.733 | 0.614 | 0.782 | -0.582 | 0.400 | -0.543 | -0.922 | 0.738 |
| FreeSolv | GINE | Saliency | scaffold | 20 | 2.347 | 1.733 | 0.614 | 0.789 | -0.425 | 0.450 | -0.371 | -0.939 | 0.736 |
| Lipophilicity | GAT | IntegratedGradients | scaffold | 20 | 0.940 | 0.746 | 0.391 | 0.762 | 0.458 | 0.900 | -0.144 | 0.482 | 0.785 |
| Lipophilicity | GINE | GNNExplainer | scaffold | 20 | 0.932 | 0.740 | 0.402 | 0.845 | -0.499 | 0.000 | -0.251 | -0.500 | 0.788 |
| Lipophilicity | GINE | InputXGradient | scaffold | 20 | 0.932 | 0.740 | 0.402 | 0.699 | -0.439 | 0.000 | -0.281 | -0.510 | 0.787 |
| Lipophilicity | GINE | IntegratedGradients | scaffold | 20 | 0.932 | 0.740 | 0.402 | 0.758 | -0.149 | 0.000 | -0.203 | -0.524 | 0.785 |
| Lipophilicity | GINE | Saliency | scaffold | 20 | 0.932 | 0.740 | 0.402 | 0.705 | -0.469 | 0.000 | -0.299 | -0.468 | 0.788 |

### Metric legend
- **acc/auc**: classification test accuracy / ROC-AUC (AUC is the honest signal on imbalanced sets, where accuracy tracks the majority class). **gt_auroc/gt_auprc**: attribution vs ground-truth motif mask (Tier-1 only; chance AUROC = 0.5; below 0.5 = *anti-aligned* with the motif).
- **rmse/mae/r2**: regression test-set error metrics (original units).
- **motif_top1**: fraction of attribution mass in the single top RDKit motif. **occ_spearman/occ_top1**: occlusion-vs-attribution faithfulness.
- **fid+/fid-**: Fidelity+ (predicted prob/value drop removing salient atoms; higher is better) / Fidelity- (removing non-salient; lower is better). **ece**: test-set expected calibration error (temperature-scaled).

## Cross-backbone attributor transport (the full crossed grid)

Computed by `scripts/attributor_transport.py` from `results/artifacts/selection`
(GINE × 7 attributors) and `results/artifacts/selection_backbones`
(GCN, GAT, MPNN, AttentiveFP × 6), which cover the same 5 molecular
ground-truth datasets, both splits and 3 seeds. Full report:
`results/ATTRIBUTOR_TRANSPORT.md`; machine-readable:
`results/attributor_transport.json`. **930 cell runs**, fully crossed on the
**6 attributors common to all 5 backbones**. SubgraphX ran on GINE only and is
excluded rather than compared across unequal pools.

Mean GT AUROC, 30 cell runs per entry (5 datasets × 2 splits × 3 seeds):

| attributor | AttentiveFP | GAT | GCN | GINE | MPNN |
| --- | --- | --- | --- | --- | --- |
| GNNExplainer | 0.604 | 0.490 | 0.501 | 0.577 | 0.563 |
| GuidedBackprop | 0.653 | **0.751** | 0.737 | 0.758 | 0.746 |
| InputXGradient | 0.642 | 0.683 | 0.715 | 0.773 | 0.748 |
| IntegratedGradients | 0.720 | 0.717 | 0.658 | **0.853** | **0.755** |
| PGExplainer | **0.798** | 0.441 | 0.521 | 0.409 | 0.435 |
| Saliency | 0.653 | 0.749 | **0.756** | 0.776 | 0.751 |

**4 different attributors lead on the 5 backbones.**

| comparison | metric | n | mean rho | same leader | vs chance (1/6 = 16.7%) |
| --- | --- | --- | --- | --- | --- |
| across backbones vs GINE | gt_auroc | 120 | 0.480 | 22/120 (18.3%) | p = 0.624, **not distinguishable** |
| across backbones vs GINE | occ_spearman | 120 | 0.200 | 19/120 (15.8%) | p = 0.903, **not distinguishable** |
| **control**: same backbone, different seed | gt_auroc | 150 | 0.753 | 88/150 (58.7%) | — |
| **control**: same backbone, different seed | occ_spearman | 150 | 0.447 | 50/150 (33.3%) | — |

The control is what makes this a backbone effect rather than seed noise:
changing the seed leaves the leader intact 58.7% of the time, changing the
architecture 18.3% — at chance. Note the control on `occ_spearman` is itself
weak (33.3%): the faithfulness ordering is barely reproducible across seeds of
a single backbone, which is a negative result in its own right.

Leave-one-attributor-out (gt_auroc; cross % vs control %): without
GNNExplainer 18.3/65.3, GuidedBackprop 26.7/66.0, InputXGradient 26.7/62.7,
IntegratedGradients 26.7/54.0, PGExplainer 25.0/60.0, Saliency 20.8/68.0. The
control exceeds the crossed comparison in **every** subset and the crossed
agreement stays at chance in **every** subset, on both metrics — so no single
attributor carries the effect.

**Caveat, recorded rather than smoothed over.** PGExplainer on AttentiveFP runs
through a modified node-embedding selection (the reference implementation's
last-message-passing-layer rule returns a graph-level row on AttentiveFP and
the arm fails outright); it is 1 of the 30 (attributor, backbone) combinations
and it is the one that leads on AttentiveFP. Without PGExplainer, AttentiveFP's
leader is IntegratedGradients — the same as GINE's — so this arm does
contribute to the measured disagreement. The leave-one-out row above is the
check that the conclusion survives its removal.

<!-- BEGIN CROSSED RESULTS (generated by scripts/crossed_results.py) -->

## Crossed design (attributor x backbone, same molecules)

Recomputed from `results/artifacts/crossed*/` by `scripts/crossed_results.py`, not copied from the manuscript. **Five attributors** throughout: GraphMask is excluded from every coefficient below because its committed cells on two of the three arms predate the frozen-predictor guard (see the revalidation table). `p` is a permutation p-value throughout: enumerated over all rank permutations where *n* allows it, and Monte Carlo over 200,000 relabellings otherwise, marked `~`. The t-approximation is used nowhere.

### Rank transport between backbones (gt_auroc, five attributors)

| arm | dataset | seed | n | rho | p | exact | tie | best GINE | best GPS |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `crossed` | MUTAG | 0 | 5 | -0.400 | 0.517 | yes | no | IntegratedGradients | GNNExplainer |
| `crossed` | MUTAG | 1 | 5 | -0.900 | 0.083 | yes | no | GNNExplainer | Saliency |
| `crossed` | MUTAG | 2 | 5 | +0.300 | 0.683 | yes | no | GNNExplainer | GNNExplainer |
| `crossed_hard` | MolMotifHard | 0 | 5 | +0.900 | 0.083 | yes | no | IntegratedGradients | IntegratedGradients |
| `crossed_hard` | MolMotifHard | 1 | 5 | +0.700 | 0.233 | yes | no | Saliency | Saliency |
| `crossed_hard` | MolMotifHard | 2 | 5 | +0.100 | 0.950 | yes | no | IntegratedGradients | Saliency |
| `crossed_mm` | MolMotif | 0 | 5 | +0.600 | 0.350 | yes | no | Saliency | InputXGradient |
| `crossed_mm` | MolMotif | 1 | 5 | -0.359 | 0.633 | yes | yes | Saliency | GNNExplainer |
| `crossed_mm` | MolMotif | 2 | 5 | +1.000 | 0.017 | yes | no | GuidedBackprop | GuidedBackprop |

### Within-backbone faithfulness-correctness coupling (five attributors)

| arm | dataset | backbone | n | rho | p | enumerated |
| --- | --- | --- | --- | --- | --- | --- |
| `crossed` | MUTAG | GINE | 15 | -0.207 | ~0.459 | no |
| `crossed` | MUTAG | GPS | 15 | -0.543 | ~0.039 | no |
| `crossed_hard` | MolMotifHard | GINE | 15 | +0.179 | ~0.523 | no |
| `crossed_hard` | MolMotifHard | GPS | 15 | +0.307 | ~0.265 | no |
| `crossed_mm` | MolMotif | GINE | 15 | -0.100 | ~0.723 | no |
| `crossed_mm` | MolMotif | GPS | 15 | +0.118 | ~0.675 | no |

### Model fit per arm (test AUC, so a non-transporting ranking is not just a worse model)

| arm | dataset | backbone | seed | test AUC |
| --- | --- | --- | --- | --- |
| `crossed` | MUTAG | GINE | 0 | 0.943 |
| `crossed` | MUTAG | GINE | 1 | 0.929 |
| `crossed` | MUTAG | GINE | 2 | 0.947 |
| `crossed` | MUTAG | GPS | 0 | 0.939 |
| `crossed` | MUTAG | GPS | 1 | 0.947 |
| `crossed` | MUTAG | GPS | 2 | 0.937 |
| `crossed_hard` | MolMotifHard | GINE | 0 | 0.997 |
| `crossed_hard` | MolMotifHard | GINE | 1 | 0.990 |
| `crossed_hard` | MolMotifHard | GINE | 2 | 0.993 |
| `crossed_hard` | MolMotifHard | GPS | 0 | 0.918 |
| `crossed_hard` | MolMotifHard | GPS | 1 | 0.953 |
| `crossed_hard` | MolMotifHard | GPS | 2 | 0.985 |
| `crossed_mm` | MolMotif | GINE | 0 | 1.000 |
| `crossed_mm` | MolMotif | GINE | 1 | 1.000 |
| `crossed_mm` | MolMotif | GINE | 2 | 1.000 |
| `crossed_mm` | MolMotif | GPS | 0 | 0.984 |
| `crossed_mm` | MolMotif | GPS | 1 | 0.992 |
| `crossed_mm` | MolMotif | GPS | 2 | 0.983 |

### Audit-schema provenance per arm

Records carry no schema version, so the generation of the audit code that wrote each seed is identified by its set of record fields. This matters because the third seed on the primary arm was landed long after the first two and was described in an earlier draft as "nothing changed but the seed": the *configuration* differs only in the seed, but the *code* does not match. An arm marked `split` has its seed and its code version confounded; the manuscript says so where it reports that arm.

| arm | fields per seed | uniform | added | renamed |
| --- | --- | --- | --- | --- |
| `crossed` | 0:30, 1:30, 2:36 | **split** | dir_chance, dir_n_scored, dir_sign_agreement, dir_signed_spearman, dir_weighted_chance, dir_weighted_sign_agreement, gt_topk_n_tied | gt_topk_tied |
| `crossed_hard` | 0:36, 1:36, 2:36 | yes | — | — |
| `crossed_mm` | 0:36, 1:36, 2:36 | yes | — | — |

### The reproduction control

The schema table above says the third seed was written by later code. It cannot say whether that code moved any number the earlier seeds already reported. This arm measures that: it re-runs the primary arm's seeds 0 and 1 under the later code, from a configuration whose non-comment lines are byte-identical to the original's. It is excluded from every coefficient in the manuscript -- its cells are duplicates -- and carries a `REPRODUCTION_CONTROL` marker so `discover_crossed_roots()` and `schema_provenance()` skip it. Counts below are field-molecules: one record field of one molecule.

| control | compared against | cells | records | shared fields | differing |
| --- | --- | --- | --- | --- | --- |
| `crossed_repro` | `crossed/` (non-GraphMask) | 20 | 800 | 29 | 0 |
| `crossed_repro` | `crossed/` (GraphMask only) | 4 | 160 | 29 | 1666 |
| `crossed_repro` | `gm_revalidation/crossed/` | 4 | 160 | 36 | 0 |

The non-GraphMask cells reproduce exactly, so the fields the later code added are additive and the shared schema computes the same values it did before. The GraphMask cells do not, and match the revalidation overlay instead -- which is the frozen-predictor guard, and makes that overlay reproducible from its configuration rather than a single unrepeatable run.

### Ties in the exact nulls

An exact permutation test enumerated over tie-free rankings is the wrong null as soon as two attributors land on an identical cell-mean score. The first version of this audit covered the transport comparisons only; the couplings are included here because one of them is tied as well, by the same pair of attributors. The correction has no fixed direction and is reported rather than reasoned about: on this design it widened one p-value (0.517 to 0.633) while moving both affected resolution limits *down*, so the tie-free critical value quoted beside a tied comparison is not optimistic -- at n=5 it is simply unreachable by those ranks.

| arm | comparison | backbone | n | tied | critical rho (tie-aware) | critical rho (tie-free) | largest rho reachable |
| --- | --- | --- | --- | --- | --- | --- | --- |
| MUTAG | transport, seed 0 | both | 5 | no | 1.0000 | 1.0000 | 1.0000 |
| MUTAG | transport, seed 1 | both | 5 | no | 1.0000 | 1.0000 | 1.0000 |
| MUTAG | transport, seed 2 | both | 5 | no | 1.0000 | 1.0000 | 1.0000 |
| MolMotifHard | transport, seed 0 | both | 5 | no | 1.0000 | 1.0000 | 1.0000 |
| MolMotifHard | transport, seed 1 | both | 5 | no | 1.0000 | 1.0000 | 1.0000 |
| MolMotifHard | transport, seed 2 | both | 5 | no | 1.0000 | 1.0000 | 1.0000 |
| MolMotif | transport, seed 0 | both | 5 | no | 1.0000 | 1.0000 | 1.0000 |
| MolMotif | transport, seed 1 | both | 5 | yes | 0.9747 | 1.0000 | 0.9747 |
| MolMotif | transport, seed 2 | both | 5 | no | 1.0000 | 1.0000 | 1.0000 |
| MolMotif | coupling | GINE | 15 | yes | — | — | — |

### GraphMask prediction-consensus defect, and its repair

Within one (dataset, backbone, split, seed) the checkpoint and the molecules are identical, so every attributor must record the same predicted classes. A PyG explainer that leaves its `explain` flag set does not. `disagree` counts cells where GraphMask's prediction vector differs from the other five's consensus.

| arm | dataset | disagree | comparable |
| --- | --- | --- | --- |
| `crossed` | MUTAG | 2 | 6 |
| `crossed_hard` | MolMotifHard | 4 | 6 |
| `crossed_mm` | MolMotif | 0 | 6 |
| **pooled** | — | **6** | **18** |

### Revalidation of GraphMask against the frozen predictor

Prediction disagreement over the arms the revalidation covers: **6 of 12 before, 0 of 12 after**. `rank` is GraphMask's position among the six attributors by cell-mean `occ_spearman`, best first. A cell marked `recomputed: no` was never replaced by an overlay -- it was run under the guard already -- and is listed so the unchanged rows are visible rather than implied.

| arm | backbone | seed | recomputed | occ rho before | after | rank before | after | gt_auroc before | after |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `crossed` | GINE | 0 | yes | +0.912 | +0.670 | 1 | 5 | +0.226 | +0.214 |
| `crossed` | GINE | 1 | yes | +0.672 | +0.127 | 1 | 5 | +0.279 | +0.268 |
| `crossed` | GINE | 2 | no | +0.868 | +0.868 | 2 | 2 | +0.257 | +0.257 |
| `crossed` | GPS | 0 | yes | +0.738 | +0.619 | 1 | 5 | +0.140 | +0.140 |
| `crossed` | GPS | 1 | yes | +0.915 | +0.756 | 1 | 3 | +0.062 | +0.062 |
| `crossed` | GPS | 2 | no | +0.767 | +0.767 | 1 | 1 | +0.195 | +0.195 |
| `crossed_hard` | GINE | 0 | yes | +0.460 | -0.327 | 1 | 5 | +0.512 | +0.515 |
| `crossed_hard` | GINE | 1 | yes | -0.102 | -0.144 | 5 | 6 | +0.490 | +0.529 |
| `crossed_hard` | GINE | 2 | no | +0.100 | +0.100 | 5 | 5 | +0.555 | +0.555 |
| `crossed_hard` | GPS | 0 | yes | -0.145 | +0.109 | 6 | 1 | +0.474 | +0.472 |
| `crossed_hard` | GPS | 1 | yes | +0.155 | +0.158 | 6 | 5 | +0.495 | +0.517 |
| `crossed_hard` | GPS | 2 | no | -0.252 | -0.252 | 5 | 5 | +0.514 | +0.514 |

<!-- END CROSSED RESULTS -->

## The occlusion operator: does the instrument make the result?

The occlusion operator used throughout this paper sets a node's input
features to zero. On a topology-carried label that is close to inert: a
"removed" node still passes messages to its neighbours and still occupies a
slot in mean pooling, so the model can route around the removal. A deleting
operator, which takes the node out of the graph entirely, was implemented and
every cell of the selection sweep was re-run with both operators computed on
the same molecules, against the same checkpoint, in the same pass.

Source: `results/artifacts/selection_delete` (180 cell runs, 5 datasets x 6
attributors x 2 splits x 3 seeds), analysed by
`scripts/occlusion_operator_matrix.py`. Full report in
`results/OCCLUSION_MATRIX.md`, numbers in
`results/occlusion_operator_matrix.json`.

### Per molecule the operator changes a great deal

28,971 molecules carry both operators. Mean change **+0.1024**, median
+0.0000, mean absolute change **0.6204**. **11,740 of 28,971 (40.5%)** change
the *sign* of their faithfulness score: the two operators disagree about
whether the attribution is faithful at all.

| dataset | mean absolute change |
| --- | --- |
| Benzene | 0.4333 |
| FluorideCarbonyl | 0.5192 |
| MUTAG | 0.6891 |
| MolMotif | 1.0901 |
| MolMotifHard | 0.4021 |

### In aggregate it changes nothing

Seeds of a cell are pooled into one point before correlating; three seeds of
one cell are three measurements of one cell, not three independent
observations.

| split | n | rho (zeroing) | p | rho (deleting) | p |
| --- | --- | --- | --- | --- | --- |
| both splits | 60 | +0.042 | 0.748 | +0.043 | 0.743 |
| scaffold | 30 | -0.092 | 0.628 | -0.095 | 0.616 |
| random | 30 | +0.101 | 0.596 | +0.166 | 0.381 |

Indistinguishable from zero under both operators on every split. **The
paper's headline is not a property of the instrument.**

The attributor a faithfulness-only ranking picks does move: it changes in
**15 of 30** families (50.0%), and matches the ground-truth best **7 times
under zeroing and 8 under deleting** out of 30. Choosing an attributor by
faithfulness alone is operator-dependent; concluding that faithfulness and
localisation are uncorrelated is not.

### The reproduction control failed, and what that costs

`gt_auroc` and the zeroing `occ_spearman` series do not involve the deleting
operator at all, so they must reproduce the committed zeroing-only root
exactly. They do not:

| field | n | differing | max abs diff | reproduces |
| --- | --- | --- | --- | --- |
| `gt_auroc` | 180 | 70 | 4.98e-01 | no |
| `occ_spearman` | 180 | 72 | 6.13e-01 | no |

| dataset | cells | differing | every cell differs |
| --- | --- | --- | --- |
| Benzene | 36 | 0 | no |
| FluorideCarbonyl | 36 | 0 | no |
| MUTAG | 36 | 36 | yes |
| MolMotif | 36 | 34 | no |
| MolMotifHard | 36 | 0 | no |

A dataset whose cells *all* differ across *every* attributor is a model
difference, not attributor noise, because the attribution is a function of the
checkpoint. Those two arms remain valid within this run -- both operators saw
the same molecules and the same checkpoint -- but their numbers cannot be
placed beside the committed ones.

The direction of that statement is the opposite of what was first recorded
here. **Every** dataset retrained in this run, six training events each, not
only these two; training is bit-reproducible within a process on all four
datasets tested; and the checkpoint identity today's code computes for
MUTAG/scaffold/seed 0 is present in this run and absent from the committed
store, which in fact holds no checkpoint matching any cell of any committed
arm. So it is the committed MUTAG and MolMotif numbers that are not
reproducible. Three datasets retrain to identical numbers, which is why this
went unseen. See `LIMITATIONS.md` for the full post-mortem and
`configs/selection_repro_mm.yaml` for the replacement run.

### The lead question on the three arms that do reproduce

| split | n | zeroing | deleting | gap in rho |
| --- | --- | --- | --- | --- |
| both splits | 36 | +0.347 (p=0.038) | +0.343 (p=0.040) | 0.004 |
| scaffold | 18 | +0.067 (p=0.791) | +0.191 (p=0.448) | 0.124 |
| random | 18 | +0.558 (p=0.016) | +0.461 (p=0.054) | 0.097 |

On Benzene, FluorideCarbonyl and MolMotifHard the relationship is positive
and marginally significant on the pooled and random splits, where on all five
arms it is indistinguishable from zero. **The two operators agree to within
0.124 in rho on every split of this subset.** Where the subset and the full
set differ, they differ from each other under *both* operators. That makes it
a claim about which datasets are in the pool, not a claim about the occlusion
operator -- but it is a real disagreement between arm subsets and it is not
resolved here. Sign flips on this subset: 5,830 of 20,165 (28.9%).

## Real ADMET endpoints audited without an answer key

OpenADMET publishes real, multi-centre, measured ADMET data and **no per-atom
rationales**. Three endpoints were added (LogD, kinetic solubility, mouse
liver microsomal clearance) and audited with the ground-truth axis switched
off. Source: `results/artifacts/openadmet` (90 cell runs), analysed by
`scripts/openadmet_audit.py`; report in `results/OPENADMET_AUDIT.md`.

All four ground-truth fields are NaN on all 90 cells -- checked, not assumed,
because a single number there would mean a rationale had been invented. All
ten answer-key-free axes populate on all 90 cells.

### Faithfulness collapses under scaffold shift while accuracy barely moves

Both columns are losses, so a larger number is a bigger loss in both.

| endpoint | r2 random to scaffold | accuracy loss | top-1 occlusion agreement, random to scaffold | faithfulness loss | ratio |
| --- | --- | --- | --- | --- | --- |
| OpenADMET-KSOL | 0.484 to 0.434 | +10.3% | 0.841 to 0.151 | +82.0% | 8.0x |
| OpenADMET-LogD | 0.765 to 0.748 | +2.3% | 0.933 to 0.947 | -1.4% | -0.6x |
| OpenADMET-MLM | 0.467 to 0.422 | +9.8% | 0.764 to 0.541 | +29.2% | 3.0x |

On two of three real endpoints the attribution stops being faithful far
faster than the model stops being accurate. A practitioner checking held-out
error would see a healthy model in all three cases. **No answer key was
needed to show this.** LogD loses neither and is recorded as the negative
result it is.

### The benchmark's choice of attributor half-transports to real data

The synthetic benchmarks rank attributors by ground-truth AUROC. Real
endpoints can only be ranked by occlusion faithfulness.

| endpoint | split | rho | best on real | best on benchmark | agree |
| --- | --- | --- | --- | --- | --- |
| OpenADMET-KSOL | random | +0.000 | GuidedBackprop | IntegratedGradients | no |
| OpenADMET-KSOL | scaffold | +0.200 | InputXGradient | IntegratedGradients | no |
| OpenADMET-LogD | random | +1.000 | IntegratedGradients | IntegratedGradients | yes |
| OpenADMET-LogD | scaffold | +0.100 | IntegratedGradients | IntegratedGradients | yes |
| OpenADMET-MLM | random | +0.400 | GuidedBackprop | IntegratedGradients | no |
| OpenADMET-MLM | scaffold | +0.000 | IntegratedGradients | IntegratedGradients | yes |

The benchmark's top attributor is also top on real data in **3 of 6**
comparisons; mean rank correlation **+0.283**. This is the cross-backbone
transport finding again, now measured between synthetic benchmarks and real
ADMET data.

### The operator question, replicated on real molecules

90 cells carry both operators; mean absolute change 0.1949, 5 cells change
sign. The faithfulness-only pick changes in **1 of 6** endpoint-split
families (MLM scaffold: IntegratedGradients under zeroing, GuidedBackprop
under deleting). The operator is far less disruptive on real molecules than
on the synthetic arms, where the pick changed in half of all families.



## Can lost explanation quality be detected without an answer key? Not yet

The OpenADMET arms showed faithfulness collapsing under scaffold shift while
accuracy held. That is suggestive but unvalidated: with no ground truth on
those endpoints, "the attribution stopped tracking the model" cannot be
checked against "the attribution stopped pointing at the right atoms". Those
are different claims and only the second matters to a practitioner.

This is that validation, run on the arms that *do* have an answer key.
Source: `results/artifacts/selection` + `results/artifacts/selection_backbones`
(930 cell runs, 155 arms), analysed by `scripts/shift_detector.py`; report in
`results/SHIFT_DETECTOR.md`, numbers in `results/shift_detector.json`.

Each arm is one (dataset, backbone, attributor), seeds pooled, compared
between its random and scaffold splits. The target is the drop in
ground-truth localisation, which needs the answer key and is never an input.
Changes are absolute, not fractional: all three quantities live on a bounded
0--1 scale, and dividing by a ground-truth AUROC that reaches 0.0036 on some
arms turns a move from far-below-chance to merely-poor into a 77-fold
"improvement" that dominates any ranking it enters.

| candidate | needs | rho vs lost localisation | p | n |
| --- | --- | --- | --- | --- |
| accuracy drop alone | property labels | +0.080 | 0.324 | 155 |
| faithfulness drop alone | nothing | -0.006 | 0.940 | 155 |
| excess (faithfulness beyond accuracy) | property labels | -0.070 | 0.387 | 155 |

**None of the three predicts lost localisation.** The same holds under
fractional changes (+0.060, +0.009, -0.035) and within every dataset
separately.

### Every label-free signal, corrected for having tried them all

Fixing one faithfulness metric and reporting it would be a forking path --- the
first pass here tried three by hand, found one significant, and that number
would have been reported as a discovery. So all 13 label-free signals in the
audit were tried: 26 tests, Bonferroni alpha = 0.00192.

| signal | candidate | rho | p | survives |
| --- | --- | --- | --- | --- |
| `fidelity_ratio` | faithfulness drop | +0.247 | 0.00196 | no |
| `fidelity_minus` | excess | -0.233 | 0.00351 | no |
| `unfaithfulness` | excess | -0.247 | 0.00546 | no |
| `fidelity_ratio` | excess | +0.190 | 0.01776 | no |

**4 of 26 nominally significant; 0 of 26 survive correction.**

The nearest miss is `fidelity_ratio`: rho=+0.247, p=0.00196 against
alpha=0.00192 --- it fails a threshold fixed before the sweep by a margin
smaller than the threshold itself, and is reported at that precision rather
than rounded either way. Against over-reading the correction: the 26 tests are
not independent, so Bonferroni is conservative, and the three fidelity-family
signals move together rather than one lucky draw standing alone. Against
over-reading the signal: rho=+0.247 is about 6% of rank variance, and it did
not clear a bar set in advance. **The defensible statement is that
`fidelity_ratio` is the candidate worth testing on data that has not been
looked at, not a detector that works.**

A pre-registered out-of-sample test of exactly that candidate is fixed in
`results/PREREGISTRATION_shapeggen.md` and implemented by
`scripts/preregistered_test.py`. Its power was stated before the run so the
result would be readable whichever way it fell: against the predicted
rho=0.247, 25 arms give power 0.32, and 80% power would need 101 arms, which
no out-of-sample data this project holds can supply. A confirmation would
therefore be informative and a null would **not** be evidence against the
signal. See the 2026-12-20 entry in `LIMITATIONS.md` for the correction to
the pre-registration's original, invalid, outcome rule, and Amendment 3 for
why the registered 30 arms became 25.

#### The pre-registered test has now run, and it did not confirm

Run 2026-12-21 on `results/artifacts/crippen_oos`, 150 cell runs, 25 arms.

| quantity | value |
|---|---|
| Spearman rho (registered, one-tailed positive) | **-0.749** |
| one-tailed p | **1.0000** |
| arms | 25 |
| power against the predicted rho=0.247 | 0.32 |
| outcome | **NOT CONFIRMED** |

**No label-free detector is validated.** The registered outcome is
not-confirmed, and by the amended outcome rule that is not a refutation: at
0.32 power this test was likelier to miss a real effect of the predicted size
than to find it.

Two things found after the fact, recorded in
`results/POSTHOC_crippen_test.md` and generated by
`scripts/crippen_posthoc.py`. Neither is pre-registered and neither changes
the outcome above.

1. **The association is not absent; it runs the other way.** Two-tailed
   rho = -0.749, p = 1.6e-05. The registered test is one-tailed in the
   predicted direction, so it returns p = 1 the moment the sign flips and
   says nothing about magnitude. Centring both quantities within each
   backbone leaves rho = -0.545, p = 0.0048, so it is not purely the
   backbone-level confound it partly is.
2. **The target never rose above chance, which limits what either
   coefficient means.** Ground-truth AUROC runs 0.357 to 0.562 across all 25
   arms and both splits, median 0.438, with **0 of 25 arms** clearing even
   0.60 on either split. The registered target is the *drop* in that
   quantity, so the test correlated its signal against a median movement of
   0.022 in a quantity sitting at chance throughout. The pre-registration
   asserted CrippenLogP "carries exact per-atom ground truth" and never asked
   whether any attributor could recover it. **This test set cannot settle the
   question in either direction.**

The honest summary is therefore narrower than a null: the question remains
open, and the answer is not in these arms. The second pre-registration
(`results/PREREGISTRATION_synthetic_transfer.md`) carries a validity gate for
exactly this failure mode, written before this run existed.

#### The second pre-registered test confirmed, on planted ground truth

Run 2026-12-21 on `results/artifacts/synthetic_transfer`: 720 cell runs,
0 failed, **120 arms** --- the count fixed in advance --- over four
independently generated ShapeGGen parent graphs, five backbones and six
attributors, split by motif holdout against a random control over the same
retained pool.

| quantity | value |
|---|---|
| Spearman rho (registered, one-tailed positive) | **+0.286** |
| one-tailed p | **0.0008** |
| arms | 120 |
| power against the predicted rho=0.247 | **0.86** |
| arms whose target is measurable (control split >= 0.60) | **90 of 120** |
| best control-split `gt_auroc` on any arm | 0.873 |
| outcome | **CONFIRMED** |

The observed effect, rho = +0.286, sits close to the rho = +0.247 the
original 13-signal search reported --- the quantity this test existed to
check, measured on data the search never saw.

**What makes this readable where the first test was not.** Amendment 1's
measurability condition passed: ground-truth AUROC runs 0.464 to 0.873 across
all 240 arm-halves, median 0.705, with 90 of 120 arms clearing 0.60 on the
unshifted control and 116 of 120 above chance on both splits. The registered
target is the *drop* in that quantity, and here it is a drop in something that
was being recovered. On CrippenLogP the same table read 0 of 25 and a maximum
of 0.562.

Post hoc, in `results/POSTHOC_synthetic_transfer.md` and not pre-registered:
centring both quantities within each backbone leaves rho = +0.267,
p = 0.0032, with 4 of 5 backbones carrying the association in the registered
direction internally. The effect is therefore not an artefact of backbones
differing from one another. The declared secondary --- the same test
restricted to target-measurable arms --- gives rho = +0.239, p = 0.0115,
n = 90, and is reported as underpowered at that count.

**What this licenses, and what it does not.** `fidelity_ratio` predicted lost
ground-truth localisation on data it was not selected from, in a test powered
to detect the predicted effect, on a target demonstrably recoverable. That is
the first validated label-free indicator in this work. It is **weak**:
rho = +0.286 is 8.2% of rank variance, an indicator and not a decision rule.
It is **synthetic**: planted graph motifs, not chemistry. And the transport
result below shows that a signal's behaviour does not carry across attributor
families, so no claim is made that this transfers to a different attributor
set. A matched test on real molecules with derived atom rationales is the next
requirement, not an optional extension; it is open in `TASKS.md`.

### What this does to the OpenADMET claim

The OpenADMET measurement stands --- top-1 occlusion agreement really does
fall from 0.841 to 0.151 on KSOL while r2 falls only 0.484 to 0.434. What
fails is the *inference* from it. On 155 molecular arms where an answer key is
nominally available, the same gap shows no demonstrable information about
whether attributions still point at the right atoms --- and, as the
pre-registered tests below establish, on those arms the answer key was itself
not recoverable, so "no information found" must not be read as "no
information exists".

So on real molecules the gap detects that an explanation stopped tracking the
model, not that it stopped being right. That is this paper's central finding
--- faithfulness is not correctness --- recurring one level up: it holds for
the *change* in faithfulness under shift, not only for its *level*.

**This is now qualified, not overturned, by the synthetic transfer result
above.** On 120 arms of planted graph ground truth the same family of signal
*does* carry information about lost localisation (rho = +0.286, p = 0.0008).
The two findings are not in conflict, and the difference between them is the
honest result:

* On the molecular arms the answer key itself was not recoverable --- 0 of 25
  arms above 0.60 --- so those arms cannot show the gap carries no
  information. They show the question could not be asked there.
* On the synthetic arms the answer key was recoverable, the question could be
  asked, and the answer was yes but weak.

What survives for a practitioner is therefore narrower than either result
alone. The audit tells them something moved. On data where ground-truth
localisation is recoverable at all, that movement carries a weak statistical
association with the rationale having degraded --- enough to rank arms, not
enough to judge a single molecule. On the real-molecule benchmarks in this
paper, no such association is demonstrated, because no attributor recovered
the answer key well enough for the question to have a measurable answer. The
claim this arm still forbids is the strong one: that the gap tells a
practitioner a specific rationale is now wrong.

## Attention weights against a known answer key

`configs/attention.yaml`, 2026-12-22: 60 cell-runs, 60 landed, 0 skipped, 0
failed. Five datasets with certain per-atom ground truth × {GAT, AttentiveFP}
× {scaffold, random} × 3 seeds. Records at `results/artifacts/attention`, full
report in `results/ATTENTION_ARM.md`.

Over all 60 cells: **median accuracy 0.897, median ground-truth AUROC 0.496.**
(The accuracy is the median over the landed per-seed aggregates, which carry it
unrounded. An earlier version of this section said 0.900, taken from the run
log, which prints accuracy to two decimals -- so that figure was a median of
already-rounded values. The conclusion is unchanged; the number is corrected
to the one the artifact carries.)
Twenty-eight of 60 above chance; **7 of 60 at or above the 0.60 floor.** The
MolMotif AttentiveFP cells carry accuracy 0.98–1.00 against GT AUROC
0.447–0.451: a task effectively solved whose planted answer key the attention
weights locate no better than chance.

MUTAG inverts on both architectures. Eleven of its twelve cells fall between
0.331 and 0.352, one at 0.481 — both backbones, both splits, every seed,
ranking the mutagenic atoms *below* the molecule's other atoms with a spread of
a few thousandths.

This is not a property of the datasets. Restricted to the same five datasets,
the same two backbones, the same two splits and the same three seeds — 60 cells
per attributor:

| attributor | cells | GT AUROC median | ≥ 0.60 |
|---|---:|---:|---:|
| IntegratedGradients | 60 | 0.839 | 47 |
| GuidedBackprop | 60 | 0.785 | 43 |
| Saliency | 60 | 0.746 | 44 |
| InputXGradient | 60 | 0.719 | 42 |
| PGExplainer | 60 | 0.626 | 32 |
| GNNExplainer | 60 | 0.526 | 24 |
| **Attention** | **60** | **0.496** | **7** |

Head-to-head on identical (dataset, backbone, split) cells, out of 20 each: the
four gradient attributors each beat attention **16–4**; PGExplainer 13–7;
GNNExplainer 11–9.

GAT on MolMotif is a genuine success at 0.749–0.756 and is not averaged away.
The validated claim is that attention's agreement with ground truth is erratic
across datasets in a way the gradient attributors' is not — not that attention
is always wrong, and not any mechanism for why.

## Pre-registered test 3 on the matched-pair key: VOID

`scripts/mmp_shift_test.py` over the 240-cell arm in
`results/artifacts/mmp_shift`; report in `results/MMP_SHIFT_TEST.md`,
pre-registration in `results/PREREGISTRATION_mmp_shift.md`.

The validity gate requires ≥ 12 of 20 arms per endpoint to have a target
recoverable at ≥ 0.60 on the control split:

| endpoint | arms | target-measurable | median control lift | passes |
|---|---:|---:|---:|---|
| KSOL | 20 | 20 | +0.297 | yes |
| LogD | 20 | **10** | +0.096 | **no** |

Outcome **void**, not null. On half the LogD arms the target is not readable on
the control split, so a change in it is a change in noise. The failure is
concentrated by backbone: AttentiveFP 4 of 4 measurable, GINE 3 of 4, then GAT,
GCN and MPNN 1 of 4 each.

The coefficient the run produced was **ρ = +0.389, one-tailed p = 0.0066, n =
40, 15.1% of rank variance** — in the registered direction and larger than the
registered prediction of 0.247. It is recorded so that it cannot be computed
again later and presented as new, and nothing is claimed from it. The 0.60
floor was fixed before the run and Amendment 2 recorded in advance that LogD
might fail at it; lowering the floor afterwards, or restricting the analysis to
KSOL, would each have yielded a positive result from this run and neither is
available.

## Matched-pair key recoverability: a fourth endpoint

`results/mmp_recoverability_hlm.json`, 2026-12-22. HLM CLint, 70.6% coverage,
added by the pre-committed coverage rule and probed on GINE under the published
parameters. It **clears** the floor: median AUROC 0.607 against a control of
0.505, median lift +0.069, 16 of 24 gradient arms above zero lift, 13 of 24
above 0.60.

On this endpoint the gradient attributor ranking **reverses**: InputXGradient
0.763 and Saliency 0.742 clear the floor on 5 of 6 checkpoints each, while
IntegratedGradients — the strongest gradient attributor on the other three
endpoints at 0.655 — manages 0.410 and clears it on 1 of 6. All five
attributors read the same six checkpoints, so this is not the endpoint's weak
model fit (test r² 0.230–0.324) showing through.

GNNExplainer's inversion of this key now holds on four endpoints of four,
across two separate runs: KSOL −0.305, MLM CLint −0.343, LogD −0.084, HLM CLint
−0.226.

### Caco-2: a fifth endpoint in, a sixth out

`results/mmp_recoverability_caco2.json`, 2026-12-22, same parameters. The log10
transform on both was fixed in `results/CACO2_TRANSFORM_DECISION.md` and
committed before the dataset specs existed.

| endpoint | 4-gradient AUROC | control | lift | ≥ 0.60 | verdict |
|---|---:|---:|---:|---:|---|
| Caco-2 Papp A>B | **0.767** | 0.502 | +0.222 | 21/24 | admissible |
| Caco-2 Efflux | 0.523 | 0.502 | +0.008 | 10/24 | not admissible |

Papp A>B is the strongest endpoint of the five measured, above KSOL's 0.748,
and the only one where all four gradient attributors clear the floor on five or
six checkpoints each (GuidedBackprop 0.811, Saliency 0.790, InputXGradient
0.741, IntegratedGradients 0.695).

Efflux is an absence rather than an inversion. Its models are weak (scaffold r²
0.240–0.243), so a weak fit and a failed attributor are not separable from the
null score; what the probe establishes is that the endpoint has not earned a
paid-for arm. Inside it, GuidedBackprop clears the floor on 6 of 6 checkpoints
at 0.678 while IntegratedGradients inverts at 0.261 — the third endpoint on
which the gradient ranking reorders.

### Two candidate attributors, measured and both rejected

`results/mmp_recoverability_candidates_{hlm,papp}.json`. The admission rule —
clears the 0.60 floor with positive median lift — was committed before either
number existed.

| candidate | HLM CLint | Caco-2 Papp A>B | undefined | verdict |
|---|---:|---:|---:|---|
| Deconvolution | 0.778 (lift +0.253) | **0.596** (lift +0.036) | 0 | rejected |
| GraphMask | 0.336 (lift −0.178) | 0.391 (lift −0.128) | 0 | rejected |

Deconvolution is the best single attributor measured on HLM CLint and misses
the floor on Papp A>B by 0.004. Pooled over both endpoints it returns 0.636 and
would be admitted; the per-endpoint reading rejects it and is the one taken,
because the choice between readings was being made after seeing which one
admits, and because per-endpoint admission would produce the non-uniform arm
set the draft pre-registration refuses. Reasoning in full in
`results/MMP_RECOVERABILITY.md`.

GraphMask inverts on both endpoints with `n_undefined` 0 on every arm — a real,
varied mask pointing the wrong way, not the degenerate-mask artefact that
affected this file's first GNNExplainer rows. Two mask-learning methods now
invert this key while the gradient methods do not; no mechanism is claimed.

**Consequence.** The clean endpoint pool for any replacement real-molecule test
is HLM CLint and Caco-2 Papp A>B, at four gradient attributors and five
backbones: **40 arms, power 0.456** by
`scripts/preregistered_test.py::power` at the registered ρ of 0.247 — the same
size and the same power as the test that came back void.

### Run-to-run and seed-to-seed reproducibility of the attributors 2026-12-27

`scripts/determinism_probe.py` (DETERMINISM_PROBE_VERSION 2),
`results/determinism_probe.json`. Benzene, 40 molecules carrying a usable mask,
five provenanced checkpoints, five attributors, 25 cells, CPU.

Each cell is run three times: twice from the same global seed, and once from a
different one. The first pair asks whether the audit reproduces itself; the
second asks how much of a score is the seed.

- **All 25 cells reproduce bit-identically between the two same-seed runs**,
  GNNExplainer included.
- **All 25 are also bit-identical when the global seed is changed.** This is a
  design property rather than luck: `BaseExplainerAttributor` reseeds before
  every molecule with `attribution_seed + graph_id`
  (`molsanity/attributors/base.py`), so a stochastic attributor's fit depends on
  which molecule it is looking at and not on global RNG state.
- Consequently `max_abs_auroc_delta_across_seed` is null: no cell moved, so
  there is no spread to report.

**What this replaces.** The manuscript previously asserted that the gradient
family is bit-identical on GPU and CPU while GNNExplainer "moves by 0.003 to
0.012". No artifact in this repository produced those numbers and no
device-parity experiment exists. The range has been removed from the paper.

**What this does not establish.** Agreement between devices. There is no second
device in this environment, the probe runs on CPU only, and the manuscript now
says plainly that GPU-against-CPU agreement was not measured and is not claimed.

### How much checkpoint provenance is recoverable from stored artifacts 2026-12-28

The released checkpoints are content-addressed: each filename is a hash of the
model config, the train config, the split kind, a digest of the realised
partition, the seed, the backbone and the model-selection version. That is
enough to stop the audit reusing a model whose configuration changed. It is not
enough for a reader to tell which partition a given file was fitted to, because
a hash does not invert and the files record no split or seed of their own.

Two recovery routes were tried. Inverting the filename by enumerating
backbone x split kind x seed against `configs/full.yaml` and hashing each
candidate recovered nothing: no candidate reproduces any stored filename, which
means the checkpoints predate the current config or split version. That is a
fact about the checkpoints rather than a failure of the method, and it is
recorded in `results/checkpoint_keys.json` under `hash_inversion`.

Joining `results/artifacts/checkpoints/MANIFEST.json` to
`results/checkpoint_provenance.json` on dataset, backbone and test accuracy does
recover some of it, over 499 manifest entries and 930 audit records spanning 25
(dataset, backbone) cohorts:

| outcome | n | why |
|---|---|---|
| recovered | 22 | one audited run of that cohort has that accuracy |
| ambiguous | 61 | more than one candidate; no assignment made |
| unmatched | 416 | 292 have no audited cell for their cohort; 124 report an accuracy no audited run of their cohort reports |

The uniqueness condition has to hold on both sides. A first version checked only
that the accuracy was unique among the candidate runs and reported 36
recoveries, 14 of which assigned the same split and seed to two different
checkpoints. One configuration names one model, so those were contradictions,
and all 14 are now demoted to ambiguous.
`tests/test_paper_checks.py::test_recovered_checkpoint_keys_hold_no_contradiction`
pins the property, and was itself checked by planting a duplicate assignment and
confirming it fails.

Recovering the remainder needs the training manifests re-emitted, which means
re-running training rather than re-reading artifacts. The manuscript states the
counts in the reproducibility section rather than describing the released
weights as reusable without qualification.

### Correction: the bond-to-atom crossing count was the wrong comparison 2026-12-28

The Supporting Information reported that 6 of 25 cells pooled, and 7 of 25 per
molecule, go from above chance when scored on bonds to below chance when scored
on atoms. Both counts were computed from `node_auroc_native` against
`node_auroc_projected`. Those are two atom scores: one obtained by scoring atoms
directly, one by projecting bond scores onto atoms. Neither count touched
`edge_auroc`, so neither was a bond-to-atom comparison at all.

Recomputed correctly, as `edge_auroc` against `node_auroc_projected`:

| comparison | pooled | per molecule |
|---|---|---|
| bond above chance, projected atom at or below (the claim made) | 1/25 | 1/25 |
| native atom above chance, projected atom at or below (what was computed) | 6/25 | 7/25 |

The single crossing cell is MPNN with Integrated Gradients: 0.623 on bonds
against 0.478 on projected atoms pooled, and 0.611 against 0.474 per molecule.
Its molecule-resampled interval on the projected side is [0.370, 0.556], which
contains 0.5. One crossing out of 25, whose interval contains chance, does not
establish that projection reverses the reading, and the manuscript no longer
says it does.

The native-against-projected result is kept and reported as its own finding,
correctly labelled: scoring atoms directly beats projecting bond scores onto
them on 6 cells pooled and 7 per molecule. That is a statement about the
projection, not about bonds against atoms.

`tests/test_paper_checks.py::test_the_bond_to_atom_count_compares_bonds_with_atoms`
recomputes both counts from the artifact and fails if a macro is computed from
two atom scores again. It was checked by restoring the original expression and
confirming it reproduces 6 and fails.

### Correction: the protocol illustration did not run the protocol 2026-12-28

The figure explaining the four-part suitability protocol had two faults.

It computed its own occlusion, zeroing node features and passing a molecule when
the labelled-atom drop exceeded the rest-of-molecule drop. The audit calls
`molsanity.audit.rationale.rationale_use` and passes at
`reliance = delta_gt / (|delta_gt| + |delta_complement|)` above
`validity_gate.RELIANCE_THRESHOLD`. The two agree only while both drops are
positive. On the drawn molecule `delta_complement` is negative (-0.0005), which
is exactly the regime where they can diverge; here they agree, but the figure
could have shown a verdict the audit would not give. It now calls the audit
function.

It also marked check 2 pass or fail at "under half the molecule is labelled".
No threshold on labelled fraction exists in the analysis: the taxonomy records
it as a measurement. That verdict was invented for the figure and is removed;
the fraction is now shown against the benchmark median with no verdict.

Check 4's verdict was a binary "does a ring rule select the same atoms". It is
now the measured model-blind floor, 0.803 AUROC against the sweep's own 0.70
threshold, so the illustration fails that check for the same reason and by the
same number as the analysis does.

### Verified training identities for the main-conclusion checkpoints 2026-12-28

Three places in the sources said a checkpoint's "training partition is
recoverable from the hash in the file name". A hash does not invert, so that
sentence was never true as written. What is possible is to rebuild a candidate
configuration and check that it reproduces the hash, which is a stronger claim
than the accuracy join reported earlier: it identifies the configuration rather
than pairing the file with a run that happens to report the same accuracy.

`scripts/verify_checkpoint_identity.py` does that for the checkpoints the
conclusions rest on: the 5 backbones of the Benzene head-to-head, the 5 of the
SynthMotifs bond-attribution arm, and the one the protocol illustration draws.
Searching 28 configuration files crossed with 2 split kinds and 3 seeds,
**10 of 10 are verified**, all under `tier2.yaml`, random split, seed 0.

Two things had to be right before any of them matched.

The first attempt searched only the configuration form `run_all` builds, which
augments the model config with the task and output width and the train config
with the resolved epoch budget. `scripts/edge_attribution.py` recomputes its
expected hash from the raw configuration instead. Searching one form reported
0 of 10 verifiable; searching both reports 10 of 10. The two forms are a real
inconsistency in the codebase, recorded in LIMITATIONS.md.

The second is that the hash does not identify the dataset.
`split_digest` hashes the partition's index lists and nothing about the
molecules, so Benzene and SynthMotifs, which both hold 1000 graphs, produce the
identical digest `186ee6da268731b7` under a random seed-0 split and therefore
identical checkpoint filenames. All 5 backbone hashes collide across the two
benchmarks. Nothing is mixed up, because every arm loads from the benchmark's
own directory, but a checkpoint's identity is the directory together with the
filename. The manuscript now says so.

### The matched-backbone interval at three resampling units 2026-12-28

The RQ2 median absolute gap of 0.068 AUROC was reported with a 95% interval
obtained by resampling model pairs. That is better than resampling comparisons,
which would treat six attributors sharing one pair of checkpoints as six
independent observations, but it is still not the exchangeable unit. A single
trained model appears in several pairs: with five backbones there are ten
ordered pairs per cohort, and across the 396 comparisons the 74 distinct models
appear in 6 comparisons each at the median and up to 24.

`scripts/matched_pair_dependence.py` computes the interval at all three units on
the headline stratum, which it reconstructs from the recorded tolerances and
checks against the artifact's own median (0.0675 over 396 comparisons) before
proceeding:

| resampling unit | n | 95% interval | width |
|---|---|---|---|
| comparisons | 396 | [0.053, 0.088] | 0.035 |
| model pairs | 66 | [0.050, 0.095] | 0.045 |
| **trained models (cluster)** | **74** | **[0.037, 0.137]** | **0.100** |

The correct interval is 2.2 times the width previously reported. The finding
survives it: the model-level lower bound is 0.037, clearly above zero. The
manuscript now quotes the model-level interval and names the unit.

### The 27% narrowing is a between-population comparison 2026-12-28

The text said the gap narrows by 27% of the unmatched median at the first
matching step, "achieved while the accuracy difference falls by more than an
order of magnitude", and concluded that most of the disagreement "survives the
control". That reads as an estimate of how much predictive quality explains.

It is not one. The matched strata are selected subsets of the unmatched set, so
the difference between strata confounds the matching with whatever else
distinguishes a pair of models that can be matched from a pair that cannot.
Nothing in the design isolates the contribution of predictive quality. The
manuscript now states the narrowing descriptively and says explicitly that the
percentage is not an estimate of the share predictive quality explains, keeping
only the weaker claim the strata do support: requiring two models to agree
closely as predictors leaves most of the disagreement about atoms in place.

### Correction: a matched stratum was described by its name, not its definition 2026-12-28

The RQ2 text said the median "does not fall monotonically" because "requiring
the two models to make the same prediction on every scored molecule" leaves the
median at 0.072. That read the stratum's key name, `matched_same_prediction`,
rather than what `scripts/backbone_matched_v2.py` builds it from.

Every stratum in that figure, the unmatched one included, is built with
`same_pred_only=True`. What distinguishes `matched_same_prediction` is a tighter
accuracy tolerance, 0.02 against the loose 0.05. The stratum that actually
relaxes the same-prediction requirement is `matched_all_shared_molecules`, which
was computed but never reported.

The five strata, all on the same comparison population:

| stratum | n | median abs gap |
|---|---|---|
| unmatched | 1,800 | 0.092 |
| accuracy within 0.05 | 744 | 0.069 |
| accuracy within 0.02 | 432 | 0.072 |
| accuracy within 0.02, all shared molecules scored | 432 | 0.075 |
| accuracy within 0.02 and ECE within 0.05 | 396 | 0.068 |

The non-monotonicity is real and stays; its cause is the tighter accuracy
tolerance, with the calibration constraint bringing the median down again. The
macro is renamed from `bbmSamePred*` to `bbmAccTight*` so the name cannot
mislead the prose again, and the previously unreported all-shared-molecules
stratum is now reported.

The figure was correct throughout. Only the sentence was wrong, and it was found
by rendering the figure and checking its axis labels against the artifact rather
than against the text.

### The verified checkpoint set covers RQ1, not RQ2 2026-12-28

The identity verification of `scripts/verify_checkpoint_identity.py` reproduces
the filename hash for 10 checkpoints. All 10 are Benzene and SynthMotifs, five
backbones each. They support the protocol illustration and the bond-level
comparison. They do not cover the 74 trained models behind the matched RQ2
analysis, whose configurations are recorded by the pipeline but whose weight
files have not been tied back to a reproduced hash.

The manuscript said "the checkpoints the conclusions in this paper rest on",
which reads as all of them. It now names the two benchmarks, states that the
matched RQ2 models are outside the set, and says what reproducibility claim
does hold for them: the configurations and seeds are recorded for every run, so
the result is reproducible from them, but no claim is made that each released
weight file has been identified. Extending the check to those models is
mechanical and is not asserted as done.

### Editorial compression of the main text 2026-12-28

| | before | after |
|---|---|---|
| main text | 47 pages | 43 pages |
| Supporting Information | 28 pages | 33 pages |
| RQ1 / RQ2 / RQ3 (words) | 3,865 / 7,792 / 3,642 | 3,865 / 3,859 / 3,642 |

RQ2 was more than double either of the other research questions, which also
worked against RQ1 being the lead contribution. The arm-by-arm crossed-design
account (primary arm, the replication that does not reproduce its sign, the
third arm on which the seeds split, and the adversarial case with its
recomputation) moved to Supporting Information, leaving the finding and the
coefficients in the main text. Resumability, caching and device policy moved
with it. The three research questions now carry comparable weight.

### Two defects found by reading the rendered pages 2026-12-28

Neither was visible to the build, which stayed green throughout.

**The Supporting Information had no bibliography.** It cites four works
(`graphxai`, `sanchez2020`, `schlichtkrull2021`, `wildman1999`) and the two
documents are compiled separately, so each rendered as `[?]` in the released
PDF, six times across five pages. An undefined citation is a LaTeX warning
rather than an error, and the freeze check counted undefined *references* only.
The four entries are now repeated in the SI and both checks are in the suite.

**A possessive rendered as an accented letter.** A pointer paragraph written
from a Python raw string reached LaTeX as `GraphMask\'s`, where `\'` is the
acute-accent command, so the page read "GraphMaskś". It compiled, resolved
every reference and passed the text-equivalence check, because the frozen build
contained the same error. Found on a visual read of page 19.

### Figure 4 graded benchmarks against thresholds that do not exist 2026-12-28

Panel (c) of the RQ1 figure drew a pass/fail verdict per benchmark on each of
the four suitability checks. Only one of those four thresholds exists in the
analysis: the model-blind floor at 0.70. The other three were cuts at 0.5
written into the figure code and used nowhere else:

| check | cut drawn | where it comes from |
|---|---|---|
| usable label | coverage >= 0.5 | the figure only |
| atom specificity | labelled fraction < 0.5 | the figure only |
| model reliance | valid share >= 0.5 | the figure only |
| not solved blind | best blind AUROC < 0.70 | `baseline_floor.json` |

The facing column of the same page says that acceptance thresholds are not
proposed, "because we have four keys and thresholds drawn from four
observations would be invented rather than derived". The figure contradicted
its own page.

It also contradicted its caption. Under those cuts MolMotif (coverage 0.500,
labelled fraction 0.103, reliance 0.548, blind 0.526) and FluorideCarbonyl
(0.500, 0.152, 0.957, 0.497) pass all four, while the caption said no benchmark
passes all four.

Panel (c) now shows the three continuous readings as measured, on a common
0 to 1 axis, with no verdict and no threshold. The fourth check keeps its one
real threshold in panel (b), where it is drawn. The caption states the three
quantities and says explicitly that no acceptance threshold is drawn.

### Two further corrections 2026-12-28

Figure 5's title said explanation scores move "by more than their predictive
quality accounts for", the causal reading withdrawn from the body text earlier
today. It now says scores differ between architectures whose predictions are
similarly accurate and similarly calibrated, which is what the matched strata
show.

The table-of-contents graphic said 53.7% "of molecules". The denominator is
molecule-model evaluations: 5,031 of them over 1,330 distinct molecules. It
also said "Delete the labelled group", where the experiment zeroes the atoms'
features and leaves the graph intact. Both corrected, and naming the
intervention properly made the line overflow the panel, so it is set smaller.

### The MAGE comparison, reported 2026-12-28

45 cells ran to completion in this revision and reached the manuscript only as
a sentence about MAGE's missing licence file. The experiment scores nine
attributors across five backbones on 40 eligible held-out molecules of
SynthMotifs, random split, seed 0, with 150 samples per attribution.

| attributor | mean GT AUROC | range | s/molecule |
|---|---|---|---|
| RingMembership (blind) | 1.000 | 1.000–1.000 | 0.00 |
| Input×Gradient | 0.951 | 0.900–0.992 | 0.42 |
| GuidedBackprop | 0.949 | 0.890–0.996 | 0.39 |
| Saliency | 0.940 | 0.890–0.982 | 0.42 |
| IntegratedGradients | 0.861 | 0.657–0.998 | 0.12 |
| Degree (blind) | 0.781 | 0.781–0.781 | 0.00 |
| GNNExplainer | 0.723 | 0.639–0.772 | 5.36 |
| **MAGE** | **0.703** | **0.389–0.980** | **4.77** |
| Random (blind) | 0.504 | 0.504–0.504 | 0.00 |

MAGE places eighth of nine, below five model-reading attributors, at roughly
forty times the cost of a gradient method.

That ordering is not reported as a result and the manuscript says so.
RingMembership, which never consults the model, scores a perfect 1.000 on this
benchmark: by the suitability protocol the benchmark fails check four, so no
ordering on it, MAGE's included, is evidence about explanation quality. The
experiment is an instance of this paper's own argument — a comparison executed
cleanly that carries no evidence, because the key was not checked first.

The Benzene arm of the same experiment ran the pool without MAGE (40 cells,
eight attributors), so MAGE's comparison rests on SynthMotifs alone. Stated in
the Supporting Information rather than left to be inferred.

Three methods produced no score and are accounted for by name: GFlowExplainer
(adapter implemented, no training run completed in budget), GraphCFE (never
wired into the uniform adapter), and the MAGE paired equivalence test (not
computable from stored artifacts, because the per-molecule records for the pool
and for MAGE came from different runs).

### Two stale statements removed, and the late tables moved 2026-12-28

Table 1 printed `SEED_VARIANCE.md` as a capability, a repository filename in a
table comparing this work with published frameworks. The cell now reads
"3 seeds".

The data-availability statement excepted "the GPU-versus-CPU drift quoted under
Device policy, which was measured once off-pipeline". This revision does not
make that measurement: the Supporting Information says GPU-against-CPU
agreement was not measured and no claim is made. The drift values appear
nowhere in the prose, so the exception had nothing left to except. Deleted, and
the test that required the disclosure now requires its absence.

Main text 43 pages to 38, Supporting Information 34 to 41: the two full
classification inventories and the three crossed-design tables moved, the
latter joining the arm-by-arm text that discusses them.

### The submission folder did not contain the Supporting Information 2026-12-28

Reviewing the archive before submission found that `paper/submission/` held the
four supplementary data files and the LaTeX source zip, and not the Supporting
Information document. `Additional_file_1.pdf` is a separate 4-page file of
summary tables; the Supporting Information the manuscript cites is `si.pdf`, 41
pages, and roughly forty `\siref{}` pointers in the main text resolve into it.

A submission assembled from that folder would have shipped a manuscript whose
S-numbered cross-references point at a document the publisher never received.
The manuscript's own Supporting Information list did not name it either: it
listed the four additional files and stopped.

The packaging script now copies it as `Supporting_Information.pdf`, warns
loudly if `si.pdf` is absent rather than quietly omitting it, and the
manuscript lists it first. A test checks that the script ships it, that the
list names it, and that the shipped bytes match the built document.

Two further leftovers from the Journal of Cheminformatics submission were
corrected while there: the per-file size check raised "over BMC's 20 MB
per-file limit", and a test required every listed item to match the BMC
`Additional_file_N` naming, which rejected the Supporting Information itself.

### Generative AI disclosure, reviewed 2026-12-28

Checked against the manuscript and found accurate: the assistant wrote and
revised most of the analysis code, drafted and revised manuscript and SI text,
generated figures and tables from computed artifacts, and proposed analyses;
no reported quantity came from it. It sits inside the Acknowledgements section,
which is where ACS asks for it.

One consistency point closed today: the disclosure says no number in the text,
figures or tables was written by hand, and until this morning the
data-availability statement excepted a hand-typed GPU-versus-CPU drift. That
exception is gone, so the two statements now agree.

### Final pre-submission edits 2026-12-28

**MAGE is cited.** The Supporting Information reported MAGE's results without
its source. Added, verified against the publisher's page: N. Bui, H. T. Nguyen,
V. A. Nguyen and R. Ying, "Explaining graph neural networks via structure-aware
interaction index", ICML 2024, PMLR 235:4854–4883. The entry is in both
bibliographies, since the two documents compile separately.

**The blind-rule consequence was stated backwards.** Two places said a
benchmark whose labels a model-blind rule recovers "can still ask whether an
attributor is faithful to a model, and it cannot rank attributors against each
other". That is the wrong way round. Agreement with the labels is perfectly
rankable; what the ranking cannot do is establish faithfulness to the model,
because the same agreement is reachable without consulting the model at all.
Corrected in the Figure 3 caption and in the RQ1 text.

**One more hash overclaim.** The Figure 3 caption still described the example
checkpoint as one "whose training partition is recoverable from the hash in its
file name" — the claim removed from the reproducibility section. It now says
the training configuration is verified rather than assumed.

**Pagination.** The bibliography ran two entries onto a page of its own.
Bibliography item spacing reduced from 1.5 pt to 0 pt; it now ends on one page
and the main text is 37 pages. Checked visually: still legible, 37 entries.

**The bundle now refuses to ship without the Supporting Information.** A
missing `si.pdf` only warned, which is how the omission went unnoticed. It now
raises. Verified by hiding `si.pdf` and confirming a non-zero exit, and the
test comparing shipped bytes to built bytes immediately caught a stale staged
copy, which is the failure mode it exists for.

### Preprint deposits, checked 2026-12-28

Asked to update the preprint drafts, and found two deposits where the
repository recorded one.

**Research Square was unrecorded.** `10.21203/rs.3.rs-10621100/v1`, posted
2 November 2026 under CC BY 4.0 as a Method Article, both authors listed at La
Trobe University. Research Square is BMC's preprint server and BMC posts "In
Review" preprints automatically, so this is almost certainly a by-product of
the Journal of Cheminformatics submission rather than a deliberate deposit.
Nothing in this repository mentioned it. The repository had also recorded a
decision not to create a second deposit, because two identifiers would
complicate disclosure; that decision assumed one existed, and a second already
did.

**ChemRxiv is real, and the DOI needs its version path.**
`10.26434/chemrxiv.15007184/v2` resolves, as does `/v1`; `/v3` does not, so v2
is current. The bare `10.26434/chemrxiv.15007184` returns 404, and so do the
dotted `.v1` and `.v2` forms. Research Square behaves identically: the bare
identifier 404s and `/v1` resolves. A cover letter carrying a version-less DOI
would give an editor a dead link, and the version-less form is the one that
looks canonical.

**A wrong finding, recorded and withdrawn.** An earlier entry in this file
reported that the ChemRxiv DOI did not resolve in any form and that the
deposit might not exist. That was wrong. The bare and dotted forms were tested
and the slash form was not; CrossRef's index then showed both versions
registered. Nothing in the manuscript depended on it, and the identifier
appears in neither document.

Both drafts now carry resolving DOIs, the files to upload include the 41-page
Supporting Information for the first time, and the cover letter's preprint
paragraph discloses both deposits. One open point for the authors: the
Research Square deposit lists K.I. at La Trobe, while the manuscript carries
the UTS present address.

### Contribution statement and AI disclosure corrected 2026-12-28

**N.S.'s contribution was overstated.** The statement claimed supervision of
the work and advice on study design and interpretation. Settled by the author:
N.S. reviewed the finished manuscript. Both claims are removed from the
manuscript and the paste-ready copy rather than softened, and a test fails if
either returns.

Flagged for the authors, not resolved here: ACS, like most publishers, expects
an author to have contributed to the conception, design, execution or
interpretation of the work as well as reviewing it. Review and approval alone
is thinner than the usual bar. That is a judgement for the authors; the
statement is accurate either way, which is the part this repository controls.

**The AI disclosure was unbalanced in two directions.** It credited "the
authors" with setting the research questions and checking the values, when
K.I. did that work. And it said only that values were checked, which is weaker
than what happened: author review of assistant-drafted material corrected
reported values, figures and framing before submission, including the
bond-to-atom comparison, the MAGE omission, the RQ2 interval, the checkpoint
coverage claim and Figure 4's invented thresholds.

Nothing describing the assistant's role was softened. It still says the tool
was used extensively, wrote and revised most of the analysis code, drafted
manuscript and SI text, generated the figures and tables, and proposed
analyses. A test fails if that wording is weakened.

The deposit sheets are generated from these same blocks, so both inherited the
correction when regenerated.

### ChemRxiv validator warnings answered 2026-12-28

The deposit's validator raised seven, all metadata rather than content:
keywords, funder information, and one missing supplement caption per
supplementary item. The update sheets now carry all three.

**Keywords.** Three copies existed and two disagreed: `SUBMISSION.md` and
`.zenodo.json` held different lists, and the generated sheets had no keyword
field at all. Unified to one list of ten, taken from `SUBMISSION.md` by the
generator so the sheets cannot drift. The list itself changed: the earlier one
led with scaffold split and distribution shift, which the reorganised paper no
longer leads with, and omitted the benchmark-suitability framing that is now
the contribution.

**Funder information.** The validator wants the section to exist even when
there is no funder. The manuscript already states no external funding; the
sheet now gives it as a field to paste.

**Supplement captions.** Each of the five items needs a caption title and
caption text. The four additional files already carried both in
`make_additional_files.py`'s `FILES` table, so the generator imports them from
there rather than restating them; only the Supporting Information's caption is
written in the generator, mirroring the manuscript's SI listing.

A test holds the sheets to all three, including exactly five captioned items,
and a second test fails if the two keyword lists diverge again.

## Three package inconsistencies found in review (2026-12-29)

All three were raised against the ChemRxiv package and all three were
confirmed against the artifacts before any change was made.

**The fingerprint arm was denied, not merely unreported.** SI S13 stated "No
audit cell has yet been run across it, so nothing in this paper reports what
attributions do under it." `results/fingerprint_attribution.json` holds 52
cells under the fingerprint rule and 51 under the random rule, giving 51 pairs
matched on dataset, backbone, attributor and seed. No macro in the manuscript
read that file. The arm is now reported: ground-truth localisation is higher
under the fingerprint rule by a median +0.030 AUROC, lower in 12 of 51 pairs,
with Fidelity+ at a median -0.114 and Fidelity- at -0.130. The artifact's own
recorded confound travels with the numbers: the two rules select different
test molecules, so no molecule appears on both sides of a pair, and partition
difficulty cannot be separated from which molecules were scored. The arm shows
that the fingerprint rule yields a scorable audit, nothing more.

**Additional file 1 reverted to the denominator error.** It reported "molecules
where the model reads the ground truth: 2703" and "molecules where it does
not: 2328". Those sum to 5031, and `_molecule_key` in
`molsanity/audit/rationale.py` keys on (dataset, backbone, split, seed,
graph_id), so the unit is a molecule-model evaluation. The counts are correct
and match the manuscript's gate exactly (`nGateValid` 2,703 of `nGateMolecules`
5,031, 53.7%); only the name was wrong. The generator, the key's docstring and
the shipped report now say molecule-model evaluation, and the distinct count of
1,330 molecules ships alongside.

**A label-requiring signal was described as deployable.** The abstention report
said "Each signal below is available at inference time". One of the five,
`rationale_reliance`, asks whether the model reads the ground-truth
substructure and therefore needs the reference mask. It is now marked (needs
labels), and the recommended rule is drawn only from signals that do not need
them, so the report cannot recommend an undeployable rule. The current
recommendation, `occ_spearman`, was already in that set, so no recommendation
changed.

**Additional file 2 was described as the source of everything.** Its caption
read "the table every figure and every quoted statistic in the manuscript is
computed from". The file has 558 data rows, which is the main sweep under the
scaffold and random rules. The later targeted arms write their own artifacts
under `results/` and are not rows of it. The caption now says so and names
them.

**Not regenerable in this container.** `artifacts/audit/` is empty here: the
per-molecule records live on the GPU machine. The two shipped reports could
therefore not be rebuilt from records, and their labels were corrected in
place with every number left untouched and verified against the committed
gate artifact. The generators are fixed, so the next run from the records
produces the corrected text directly.

## Errors found in author review, and their corrections

This is the record the manuscript's generative AI disclosure points at. It is
kept here rather than in the paper: a reader of the paper needs the material
limitations, which are stated there and in LIMITATIONS.md, not the correction
history, which belongs to the audit trail.

Each item was identified by K.I. during review of assistant-produced code,
results, figures or text, and each was corrected and verified before
submission.

| What was wrong | How it was corrected |
| --- | --- |
| A comparison method was excluded on the basis of the wrong paper | The correct method was obtained, run, and reported; the citation now points at the ICML paper that defines it |
| An interaction index double-counted contributions | The computation was fixed and the affected cells recomputed, not patched in the text |
| Two explainer adapters passed the original label to the upstream policy | The label leak was removed and the affected arms rerun |
| An edge-attribution experiment scored graphs without confirming they were held out | Rerun against the verified held-out partition |
| 120 configurations were described as independent experiments | Redefined as four datasets by five backbones by six explainers, and the power and uncertainty claims reassessed for shared datasets and models |
| The bond-to-atom comparison reported 6/25 and 7/25 sign changes | Recomputed as 1/25 on the true bond-to-atom comparison; the stronger phrasing was removed |
| A figure invented pass and fail thresholds for atom-level specificity | Replaced with the measured quantities shown as continuous values |
| A benchmark property was stated as the inverse of the correct one, in two places | Corrected: a model-blind benchmark can still rank agreement with its labels, but that ranking cannot establish faithfulness to the model |
| A checkpoint's training partition was said to be recoverable from the hash in its file name | The claim was removed from the manuscript and, later, from the Supporting Information |
| The Supporting Information denied that an experiment had been run when its artifact was committed | The fingerprint-split arm is now reported, with the confound the artifact records |
| Supplementary counts called molecule-model evaluations molecules | Relabelled, with the distinct-molecule count alongside; the numbers themselves were already correct |
| An abstention signal requiring reference labels was described as available at inference time | Marked as needing labels, and excluded from any recommended rule |
| The per-cell matrix was described as the source of every figure and statistic | Described as the main sweep, with the later arms named as separate artifacts |
| Reproduction was described as a single invocation | Corrected: the main sweep is one invocation and the targeted arms are their own |
| The release tag lagged the revision the manuscript was built from | The tag was moved and the build verified to reproduce from a clean checkout of it |
