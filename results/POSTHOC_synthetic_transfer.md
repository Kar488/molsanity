# Post-hoc examination of the pre-registered synthetic transfer test

> **Everything in this file is post hoc and was not pre-registered.** It does not change the registered outcome, which stands as `scripts/preregistered_test.py` reported it: **confirmed**, rho = +0.286, one-tailed p = 0.0008, n = 120. A confirmed result is examined as hard as a null one, and for the same reason.

## 1. Was the target measurable?

Ground-truth AUROC over all 240 arm-halves (120 arms x 2 splits):

| quantity | value |
|---|---|
| minimum | 0.464 |
| median | 0.705 |
| maximum | 0.873 |
| arms above 0.60 on either split | **93 of 120** |
| arms above chance on both splits | 116 of 120 |
| median absolute drop under shift | 0.0180 |
| largest absolute drop under shift | 0.1179 |

This is the question that voided the CrippenLogP test, where the same table read 0 of 25 above 0.60 and a maximum of 0.562. Here the median arm-half reaches 0.705 and 93 of 120 arms clear 0.60 on at least one split, so the registered target -- the *change* in this quantity -- is a change in something that was being recovered. That is the difference between a result and a dead test.

Note the two counts differ by definition and both are reported: the registered test's measurability condition reads the *control* split alone, so that the shift half cannot help decide which arms test it, while the row above counts an arm measurable on *either* split. The control-only count is the one that gates the test.

## 2. The association, two-tailed

Two-tailed Spearman: rho = +0.286, p = 0.00154, n = 120. Not the registered test. The registered test is one-tailed in the positive direction and its p is reported by preregistered_test.py.

The registered direction was positive and the observed coefficient is positive, so the one-tailed test is the one that applies and the two-tailed p is reported here only to size the association without the directional prior. The effect is small: rho = +0.286 is 8.2% of rank variance, which is a weak indicator and not a decision rule. It is also close to the effect the original 13-signal search reported (rho = +0.247) -- the quantity this test existed to check, on data the search never saw.

## 3. Is it a backbone effect?

| backbone | n | mean gt drop | mean faith drop | within-backbone rho |
|---|---|---|---|---|
| AttentiveFP | 24 | -0.0028 | -0.0042 | +0.439 |
| GAT | 24 | +0.0136 | +0.0123 | +0.237 |
| GCN | 24 | +0.0152 | -0.0008 | -0.098 |
| GINE | 24 | +0.0147 | +0.0385 | +0.219 |
| MPNN | 24 | +0.0177 | +0.0433 | +0.652 |

Six attributors share each backbone, so an arm-level coefficient counts each backbone's behaviour six times and the effective sample is smaller than 120. Centring both quantities within each backbone and recomputing: rho = +0.267, p = 0.00322, n = 120. The association survives centring with the same sign, so it is not an artefact of backbones differing from each other; 4 of 5 backbones carry it in the registered direction internally.

## What this licenses

The registered outcome, and nothing beyond it. The signal predicted lost ground-truth localisation on data it was not selected from, in a test powered to detect the predicted effect, on a target demonstrably recoverable. What it does **not** license: this is planted synthetic structure, not chemistry; the effect is weak; and the transport result elsewhere in this repository shows that a signal's behaviour does not carry across attributor families. A matched test on real molecules with derived atom rationales is the next requirement, not an optional extension.

