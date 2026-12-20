# Can lost explanation quality be detected without an answer key?

Roots: `results/artifacts/selection`, `results/artifacts/selection_backbones` — 930 cell runs, 155 arms carrying all four quantities (of 155).

Each arm is one (dataset, backbone, attributor), seeds pooled, compared between its random split and its scaffold split. The target is the fractional loss in ground-truth localisation, which needs the answer key and is never an input. Every candidate predictor is scored on the same arms.

| candidate | needs | rho vs lost localisation | p | n |
| --- | --- | --- | --- | --- |
| `acc_drop_only` | property labels | +0.080 | 0.3242 | 155 |
| `faith_drop_only` | nothing | -0.006 | 0.9397 | 155 |
| `excess` | property labels | -0.070 | 0.3865 | 155 |

**acc_drop_only is the strongest predictor of lost localisation (rho=+0.080, p=0.3242, n=155).**

The accuracy drop alone predicts lost localisation at least as well as the excess does. On these arms the audit adds nothing over current practice, and that is the finding.

The same question on fractional rather than absolute changes, which is the form the OpenADMET result was first stated in. It is reported but not used for the verdict: ground-truth AUROC reaches 0.0036 on some arms, and dividing by that turns a move from far-below-chance to merely-poor into a 77-fold improvement that dominates any ranking it enters.

| candidate | rho | p | n |
| --- | --- | --- | --- |
| `acc_loss_only` | +0.060 | 0.4566 | 155 |
| `faith_loss_only` | +0.009 | 0.9130 | 155 |
| `excess` | -0.035 | 0.6638 | 155 |

## Every label-free signal, corrected for having tried them all

The table above fixes one faithfulness metric. Trying several and reporting the best uncorrected is a forking path, so every signal in the audit was tried: 13 signals, 26 tests, Bonferroni $\alpha$ = 0.00192.

- Nominally significant at 0.05: **4** of 26.
- **0 of 26 tests survive correction for having tried 13 signals.**

| signal | candidate | rho | p | survives correction |
| --- | --- | --- | --- | --- |
| `fidelity_ratio` | `faith_drop_only` | +0.247 | 0.00196 | no |
| `fidelity_minus` | `excess` | -0.233 | 0.00351 | no |
| `unfaithfulness` | `excess` | -0.247 | 0.00546 | no |
| `fidelity_ratio` | `excess` | +0.190 | 0.01776 | no |
| `fidelity_plus` | `faith_drop_only` | +0.139 | 0.08386 | no |
| `salient_cc_frac` | `excess` | -0.132 | 0.10041 | no |
| `motif_top1_share` | `excess` | -0.129 | 0.10917 | no |
| `occ_spearman` | `faith_drop_only` | +0.126 | 0.11866 | no |

The nearest miss is `fidelity_ratio` / `faith_drop_only`: $\rho$ = +0.247, $p$ = 0.00196 against $\alpha$ = 0.00192. It is reported at that precision rather than rounded in either direction, because it fails a threshold fixed before the sweep by a margin smaller than the threshold itself. Two things should be said against over-reading the correction: the 26 tests are not independent, so Bonferroni is conservative here, and the three fidelity-family signals move together, which is weak structural support rather than one lucky draw. Two things should be said against over-reading the signal: $\rho$ = +0.247 accounts for roughly 6% of rank variance, and it did not clear a bar that was set in advance. The defensible statement is that this is the candidate worth testing on data that has not been looked at, not a detector that works.

## Per dataset

A pooled coefficient can be produced by between-dataset structure rather than by the relationship it appears to describe, so the same question is asked within each dataset.

| dataset | n | rho (excess vs lost localisation) | p | mean excess | mean lost localisation |
| --- | --- | --- | --- | --- | --- |
| Benzene | 31 | -0.048 | 0.7993 | -0.040 | -0.002 |
| FluorideCarbonyl | 31 | +0.008 | 0.9674 | -0.023 | +0.020 |
| MUTAG | 31 | +0.023 | 0.9038 | +0.018 | -0.038 |
| MolMotif | 31 | -0.209 | 0.2584 | -0.014 | +0.007 |
| MolMotifHard | 31 | -0.034 | 0.8556 | -0.008 | -0.023 |

