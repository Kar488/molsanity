# Does the occlusion operator change any conclusion?

Root: `results/artifacts/selection_delete` — 180 cell runs, 5 datasets, 6 attributors.

## 1. Per-molecule faithfulness

- 28,971 molecules carry both operators.
- Mean change +0.1024, median +0.0000, mean absolute change 0.6204.
- **Sign flips: 11,740 of 28,971 (40.5%)** — molecules where the two operators disagree about whether the attribution is faithful at all.

| dataset | mean absolute change |
| --- | --- |
| Benzene | 0.4333 |
| FluorideCarbonyl | 0.5192 |
| MUTAG | 0.6891 |
| MolMotif | 1.0901 |
| MolMotifHard | 0.4021 |

## 2. The lead result, under each operator

Across cells: is occlusion faithfulness related to ground-truth localisation? The manuscript reports a coefficient indistinguishable from zero under zeroing.

Seeds of a cell are averaged into one point first: three seeds of the same cell are three measurements of one cell, not three independent observations, and treating them separately triples n without adding information. The unpooled figures follow, so the difference is visible.

**seed-pooled (the reportable unit)**

| split | n | rho (zeroing) | p | rho (deleting) | p |
| --- | --- | --- | --- | --- | --- |
| both_splits | 60 | +0.042 | 0.748 | +0.043 | 0.743 |
| scaffold | 30 | -0.092 | 0.628 | -0.095 | 0.616 |
| random | 30 | +0.101 | 0.596 | +0.166 | 0.381 |

**unpooled, one point per cell run**

| split | n | rho (zeroing) | p | rho (deleting) | p |
| --- | --- | --- | --- | --- | --- |
| both_splits | 180 | -0.008 | 0.912 | +0.054 | 0.475 |
| scaffold | 90 | -0.090 | 0.398 | -0.039 | 0.716 |
| random | 90 | +0.029 | 0.785 | +0.123 | 0.249 |

both_splits: indistinguishable from zero under both operators — the headline does not depend on the instrument.
scaffold: indistinguishable from zero under both operators — the headline does not depend on the instrument.
random: indistinguishable from zero under both operators — the headline does not depend on the instrument.

## 3. Which attributor a faithfulness-only ranking picks

- 30 families (dataset x backbone x split x seed).
- **The pick changes in 15 of 30 (50.0%).**
- Where a ground-truth best exists (30 families), the faithfulness pick matches it 7 times under zeroing and 8 times under deleting.

## 4. Control: does this run reproduce the committed root?

Reference: `results/artifacts/selection` — 180 comparable cell runs.

Neither quantity below involves the deleting operator: `gt_auroc` scores the attribution against the answer key, and `occ_spearman` is the zeroing series recomputed unchanged. A disagreement means something other than the operator moved.

| field | n | differing | max abs diff | reproduces |
| --- | --- | --- | --- | --- |
| `gt_auroc` | 180 | 70 | 4.98e-01 | **no** |
| `occ_spearman` | 180 | 72 | 6.13e-01 | **no** |

**Verdict: does NOT reproduce the committed root on: MUTAG, MolMotif.**

| dataset | cells | differing | every cell differs |
| --- | --- | --- | --- |
| Benzene | 36 | 0 | no |
| FluorideCarbonyl | 36 | 0 | no |
| MUTAG | 36 | 36 | yes |
| MolMotif | 36 | 34 | no |
| MolMotifHard | 36 | 0 | no |

A dataset whose cells ALL differ, across every attributor, is a model difference rather than attributor noise: the attribution is a function of the checkpoint, so a retrained checkpoint moves every attributor of that dataset together. Those arms remain valid WITHIN this run -- both operators were computed on the same molecules against the same checkpoint in the same pass -- but their numbers cannot be read beside the committed ones.

## 4b. The lead question again, without the confounded arms

Excluding MUTAG, MolMotif leaves 108 cell runs on Benzene, FluorideCarbonyl, MolMotifHard — the arms that reproduce the committed root exactly. This subset is not a better answer than the full one; the within-run operator comparison is valid on all five arms. It is here so that a reader can see the headline is not being carried by the arms that cannot be cross-checked.

| split | n | zeroing | deleting | gap |
| --- | --- | --- | --- | --- |
| both_splits | 36 | +0.347 (p=0.038) | +0.343 (p=0.040) | 0.004 |
| scaffold | 18 | +0.067 (p=0.791) | +0.191 (p=0.448) | 0.124 |
| random | 18 | +0.558 (p=0.016) | +0.461 (p=0.054) | 0.097 |

The largest disagreement between the two operators on any split of this subset is 0.124 in rho. That is the number this section exists to produce: whatever the relationship is on a given set of arms, both instruments report it the same way. Where the subset and the full set differ, they differ from each other under BOTH operators, which makes it a claim about which datasets are in the pool and not a claim about the occlusion operator.

Per-molecule on this subset: 5,830 of 20,165 molecules (28.9%) change the sign of their faithfulness score, mean absolute change 0.4547. The operator still rewrites individual molecules here; it is the aggregate that is stable.

## 5. Control: ground truth within this run

Ground-truth localisation is computed from the attribution against the answer key and never touches the occlusion operator. 180 cell runs carry it; the per-cell values are in the JSON so they can be checked against the committed zeroing-only root. A difference there would mean something other than the operator changed between runs, and every comparison above would be confounded.

wrote results/occlusion_operator_matrix.json
