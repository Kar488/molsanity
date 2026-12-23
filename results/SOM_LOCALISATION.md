# Do the clearance models localise the annotated sites at all?

**Post hoc and descriptive.** This is not the pre-registered test of Pre-registration 5, which is reported in `SOM_TEST.md` and returned NOT_CONFIRMED. It was written after seeing that null, to answer whether there was any localisation present to lose.

Chance is 0.5. Ground-truth localisation (`gt_auroc`) over 250 cell-runs:

- mean **0.490**, 95% CI [0.472, 0.508]
- median 0.483, range 0.231 to 0.773
- above chance in 119 of 250 cell-runs (48%)
- the interval **includes** chance

## By split

| split | n | mean | 95% CI | above chance |
| --- | --- | --- | --- | --- |
| random | 125 | 0.491 | [0.466, 0.516] | 58/125 |
| scaffold | 125 | 0.489 | [0.463, 0.515] | 61/125 |

## By attributor

| attributor | n | mean | 95% CI | above chance |
| --- | --- | --- | --- | --- |
| GNNExplainer | 50 | 0.308 | [0.296, 0.320] | 0/50 |
| GuidedBackprop | 50 | 0.526 | [0.496, 0.555] | 29/50 |
| InputXGradient | 50 | 0.532 | [0.497, 0.567] | 28/50 |
| IntegratedGradients | 50 | 0.538 | [0.502, 0.574] | 32/50 |
| Saliency | 50 | 0.545 | [0.510, 0.581] | 30/50 |
