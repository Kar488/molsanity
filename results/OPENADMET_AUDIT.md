# Real ADMET endpoints, audited without an answer key

Root: `results/artifacts/openadmet` — 90 cell runs on OpenADMET-KSOL, OpenADMET-LogD, OpenADMET-MLM, 5 attributors.

OpenADMET publishes real, multi-centre, measured ADMET data and no per-atom rationales. There is no answer key for these endpoints, and manufacturing one would be the precise failure this paper is about. The arm therefore runs with the ground-truth axis switched off, and what follows is what the remaining axes can establish on their own.

## 1. The answer-key axis is dark, and that is checked, not assumed

- 90 cells; ground-truth fields checked: `gt_auroc`, `gt_auprc`, `gt_auroc_signed`, `gt_topk`.
- **no cell carries a ground-truth score, as required.**

What is left to audit with:

| axis | cells carrying a value |
| --- | --- |
| `occ_spearman` | 90 / 90 |
| `occ_top1_agreement` | 90 / 90 |
| `fidelity_plus` | 90 / 90 |
| `fidelity_minus` | 90 / 90 |
| `atom_gini` | 90 / 90 |
| `top20_mass` | 90 / 90 |
| `salient_cc_frac` | 90 / 90 |
| `motif_top1_share` | 90 / 90 |
| `sparsity` | 90 / 90 |
| `stability` | 90 / 90 |

## 2. Under scaffold shift, does faithfulness fall further than accuracy?

Both columns are losses, so a larger number is a bigger loss in both. Accuracy is the model's (held-out r2); faithfulness is the attribution's (top-1 occlusion agreement). A model that still predicts well but can no longer be explained faithfully is exactly the case a practitioner cannot catch, because the thing they would check still looks healthy.

| endpoint | r2 random → scaffold | accuracy loss | top-1 agreement random → scaffold | faithfulness loss | ratio |
| --- | --- | --- | --- | --- | --- |
| OpenADMET-KSOL | 0.484 → 0.434 | +10.3% | 0.841 → 0.151 | +82.0% | 8.0x |
| OpenADMET-LogD | 0.765 → 0.748 | +2.3% | 0.933 → 0.947 | -1.4% | -0.6x |
| OpenADMET-MLM | 0.467 → 0.422 | +9.8% | 0.764 → 0.541 | +29.2% | 3.0x |

Faithfulness falls further than accuracy on 2 of 3 endpoints: OpenADMET-KSOL, OpenADMET-MLM. No answer key was needed to show it.

## 3. Does the benchmark's choice of attributor transport to real data?

Benchmark: `results/artifacts/selection`, ranked by ground-truth AUROC — the ranking the synthetic benchmarks are used to justify. Real endpoints are ranked by occlusion faithfulness, which is all that is available to them.

| endpoint | split | rho | best on real | best on benchmark | agree |
| --- | --- | --- | --- | --- | --- |
| OpenADMET-KSOL | random | +0.000 | GuidedBackprop | IntegratedGradients | **no** |
| OpenADMET-KSOL | scaffold | +0.200 | InputXGradient | IntegratedGradients | **no** |
| OpenADMET-LogD | random | +1.000 | IntegratedGradients | IntegratedGradients | yes |
| OpenADMET-LogD | scaffold | +0.100 | IntegratedGradients | IntegratedGradients | yes |
| OpenADMET-MLM | random | +0.400 | GuidedBackprop | IntegratedGradients | **no** |
| OpenADMET-MLM | scaffold | +0.000 | IntegratedGradients | IntegratedGradients | yes |

The benchmark's top attributor is also the top attributor on real data in **3 of 6** comparisons; mean rank correlation +0.283.

## 4. The occlusion operator, replicated on real molecules

- 90 cells carry both operators; mean absolute change in faithfulness 0.1949, 5 cells change sign.
- The attributor a faithfulness-only ranking picks changes in **1 of 6** endpoint-split families.

| endpoint | split | rho (zeroing vs deleting) | best (zeroing) | best (deleting) |
| --- | --- | --- | --- | --- |
| OpenADMET-KSOL | random | +1.000 | GuidedBackprop | GuidedBackprop |
| OpenADMET-KSOL | scaffold | +0.400 | InputXGradient | InputXGradient |
| OpenADMET-LogD | random | +1.000 | IntegratedGradients | IntegratedGradients |
| OpenADMET-LogD | scaffold | +1.000 | IntegratedGradients | IntegratedGradients |
| OpenADMET-MLM | random | +1.000 | GuidedBackprop | GuidedBackprop |
| OpenADMET-MLM | scaffold | +0.100 | IntegratedGradients | GuidedBackprop |

