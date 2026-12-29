# ABSTENTION.md — when not to trust an attribution

The audit cannot tell a practitioner which attributor to pick without ground truth. What follows is an attempt to find a signal that would indicate when to decline to trust one, evaluated only where reference labels exist; the attempt to carry it over to real molecules was not successful, so this is a candidate signal and not a usable decision rule. Molecules with the worst values of a signal are abstained on, and the table reports the ground-truth localisation of what remains. Signals marked (needs labels) need the reference labels and are therefore NOT available at inference time: they are listed as diagnostics, and cannot be part of a deployable rule.

`lift` is the gain in mean GT AUROC between keeping everything and keeping the best half. **A signal with lift <= 0 is useless for abstention on this data**, which is itself worth knowing: it means the corresponding intuition is unsupported.

| signal | n | GT AUROC @100% | @50% | lift | below chance @100% | @50% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| occ_spearman | 15201 | 0.748 | 0.804 | +0.056 | 0.216 | 0.151 |
| confidence | 15609 | 0.749 | 0.793 | +0.044 | 0.214 | 0.168 |
| rationale_reliance (needs labels) | 15609 | 0.749 | 0.782 | +0.032 | 0.214 | 0.184 |
| stability | 14316 | 0.764 | 0.784 | +0.021 | 0.191 | 0.166 |
| motif_top1_share | 15609 | 0.749 | 0.667 | -0.082 | 0.214 | 0.323 |

## Candidate rule (exploratory)

This is a candidate, not a validated recommendation. The curve below is fitted on the same data it is evaluated on, and it is computed only where ground truth exists; transfer to real molecular benchmarks is not confirmed, so the rule should not be deployed on that basis.

Rank molecules by **occ_spearman** and abstain on the tail.
No coverage level gets the below-chance share under 10%. The best achievable is **14.5%** at 37% coverage. Abstention narrows the problem here but does not solve it, and that is the honest reading.
Mean GT AUROC already exceeds 0.70 at full coverage (0.748), so a rule stated against the mean would be vacuous. The pooled mean hides the tail; the below-chance share does not.

---

**The transfer assumption.** These curves are computed where ground truth exists. Applying the rule to a real molecular dataset assumes the signal-reliability relationship carries over to cells where correctness cannot be measured. That transfer was tested and not confirmed: the measured association is weak and the dataset-level test does not reach significance, which is not the same as showing that transfer fails. The rule is therefore not validated for deployment, and the assumption is stated here rather than relied on silently.

