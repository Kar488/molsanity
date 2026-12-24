# Pre-registration 6 result: NOT_CONFIRMED

- signal: `fidelity_ratio` (drop, random-trained to scaffold-trained)
- target: `gt_auroc` (drop over the same two models)
- arms: 125
- cell-runs found: 250
- arms missing a split: 0
- arms with an undefined metric: 0
- Spearman rho: 0.0437
- p (one-tailed, positive): 0.314217
- achieved power against rho=0.247: 0.873

## Secondary, pre-declared: the LEVEL of localisation

- mean `gt_auroc` 0.397, 95% CI [0.374, 0.419] over 250 cell-runs
- above chance in 74 of 250
- the interval **excludes** chance

## Ordering accuracy (Amendment 1: a primary diagnostic)

- mean 0.621 over 250 cell-runs, range 0.506 to 0.758
- arms below the declared floor of 0.55: 30 of 125

An arm at chance ordering provides no enrichment, so its localisation figure carries no evidence about attribution faithfulness. Where accuracy is at chance the Pre-registration 5 ambiguity has returned.

## Declared failure mode 1: did conditioning select an easier subset?

- mean of per-cell median gap, all pairs: 1.332
- mean of per-cell median gap, retained pairs: 1.346

`refuted` is not an available outcome; see Amendment 2 of Pre-registration 1.
