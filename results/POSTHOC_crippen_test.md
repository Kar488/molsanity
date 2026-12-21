# Post-hoc examination of the pre-registered CrippenLogP test

> **Everything in this file is post hoc and was not pre-registered.** It does not change the registered outcome, which stands as `scripts/preregistered_test.py` reported it: **not_confirmed**, rho = -0.749, one-tailed p = 1.0000, n = 25. A test is not void because its coefficient is unwelcome.

## 1. The target never rose above chance

Ground-truth AUROC, over all 50 arm-halves (25 arms x 2 splits):

| quantity | value |
|---|---|
| minimum | 0.357 |
| median | 0.438 |
| maximum | 0.562 |
| arms above 0.60 on either split | **0 of 25** |
| arms above chance on both splits | 2 of 25 |
| median absolute drop under shift | 0.0221 |
| largest absolute drop under shift | 0.0963 |

No attributor on any backbone localises Crippen atom contributions better than chance. The pre-registered target is the *change* in this quantity under scaffold shift, so the test correlated its signal against a +/-0.022 wobble in a quantity that sits at chance throughout. That is a defect of the test set for this purpose, and the pre-registration did not gate for it: it asserted that CrippenLogP 'carries exact per-atom ground truth' and never asked whether anything could recover it. The second pre-registration (`PREREGISTRATION_synthetic_transfer.md`) does carry such a gate, written before this was known.

## 2. The observed association is strongly negative

Two-tailed Spearman: rho = -0.749, p = 1.64e-05, n = 25. Not the registered test. The registered test is one-tailed in the positive direction and its p is reported by preregistered_test.py.

The registered direction was positive, so the one-tailed p is 1.0 and the registered outcome is not-confirmed. But the association is not absent: it is large and runs the other way. Two readings are available and this data cannot separate them. Either the signal genuinely anticipates *better* ground-truth localisation under shift, which contradicts the mechanism proposed for it; or, given section 1, both quantities are being driven by the same arithmetic on the same chance-level attribution rankings and the coefficient measures that coupling rather than anything about reliability.

## 3. Most of it is a backbone effect, but not all

| backbone | n | mean gt drop | mean faith drop | within-backbone rho |
|---|---|---|---|---|
| AttentiveFP | 5 | +0.0082 | -0.0069 | -1.000 |
| GAT | 5 | +0.0454 | -0.0588 | -1.000 |
| GCN | 5 | -0.0379 | +0.0597 | -0.300 |
| GINE | 5 | -0.0078 | -0.0202 | -0.200 |
| MPNN | 5 | +0.0073 | +0.0008 | -0.600 |

The backbone means move in opposite directions: backbones whose ground-truth localisation falls under shift are the ones whose fidelity signal rises. Five attributors share each backbone, so an arm-level coefficient counts each backbone's behaviour five times, and with five backbones the effective sample is far smaller than 25.

Centring both quantities within each backbone and recomputing: rho = -0.545, p = 0.00482, n = 25. The association survives, so it is not purely a backbone artefact -- but section 1 still applies to the residual, and a within-backbone coefficient over five attributors is not independent evidence of anything.

## What this licenses

Nothing more than the registered outcome already said: no label-free detector is validated. It adds one thing the registered test could not say, which is that **this test set cannot settle the question in either direction**, because the quantity it was meant to predict is not measurable on it. The appropriate response is a test set where ground-truth localisation is demonstrably recoverable, which is what the second pre-registration's validity gate is for -- not a re-analysis of these arms.

