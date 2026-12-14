# Audit analyses — computed, not carried forward

> Regenerate with `python -m molsanity.benchmark.audit_report`.
> Every figure here is recomputed from `results/RESULTS.md` and the
> per-molecule records under `results/artifacts/`. Nothing is copied
> from a previous run or from the manuscript.

## Coverage against the full factorial

- Audited **186 of 1260** cells of the full 18 x 5 x 7 x 2 product (1074 missing).
- On the 5 ground-truth arms: **94 of 350**.
- Backbones audited with every attributor: **GINE**.
- Attributors audited on every backbone: **IntegratedGradients**.
- Datasets carrying a single backbone: **10 of 18** (BA-2Motifs, Benzene, ClinTox, DILI, FluorideCarbonyl, FreeSolv, Lipophilicity, ShapeGGen, Tox21, hERG).
- Attributor and backbone never varied together: **yes**.

A clean run ledger means every *planned* cell completed. It says nothing about which cells were planned, and no decomposition of reliability over attributor and backbone is identifiable from a design shaped like this one, at any cell count.

| backbone | GNNExplainer | GuidedBackprop | InputXGradient | IntegratedGradients | PGExplainer | Saliency | SubgraphX |
| --- | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| AttentiveFP |  |  |  | x |  |  |  |
| GAT |  |  |  | x |  |  |  |
| GCN |  |  |  | x |  |  |  |
| GINE | x | x | x | x | x | x | x |
| MPNN |  |  |  | x |  |  |  |

## Faithfulness metric sensitivity

The same pooled statistic, recomputed under every faithfulness metric the audit records, on the same cells and arms. **LOO** counts leave-one-arm-out refits that stay significant.

| metric | split | rho | p | n | LOO survive | seeds |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| characterization | random | -0.138 | 0.3565 | 47 | 0/5 | single seed |
| characterization | scaffold | +0.375 ** | 0.0095 | 47 | 5/5 | single seed |
| fidelity_plus | random | +0.135 | 0.3658 | 47 | 1/5 | across-seed mean |
| fidelity_plus | scaffold | +0.450 ** | 0.0015 | 47 | 5/5 | across-seed mean |
| occ_spearman | random | +0.222 | 0.1336 | 47 | 1/5 | across-seed mean |
| occ_spearman | scaffold | -0.124 | 0.4047 | 47 | 0/5 | across-seed mean |
| occ_spearman_imputed | random | -0.287 | 0.0508 | 47 | 3/5 | single seed |
| occ_spearman_imputed | scaffold | +0.140 | 0.3470 | 47 | 1/5 | single seed |

**2 of 8** metric-split combinations are significant *and* survive every leave-one-arm-out refit:

- `fidelity_plus` / scaffold: rho = +0.450 (p = 0.0015, n = 47, LOO 5/5)
- `characterization` / scaffold: rho = +0.375 (p = 0.0095, n = 47, LOO 5/5)

A claim that *no* faithfulness metric tracks correctness is therefore not supported; the verdict depends on which metric is asked.

## Crossed attributor x backbone design

2 arm(s): MUTAG, MolMotifHard. Each varies attributor and backbone together on one dataset, one split, the same molecules and the same seeds -- the smallest design that can tell an attributor effect from a backbone effect.

### MUTAG

24 cells: 6 attributors x 2 backbones x 2 seeds.

| metric | seed | rho | p | n | best on A | best on B | same |
| --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| gt_auroc | 0 | -0.429 | 0.3965 | 6 | IntegratedGradients | GNNExplainer | no |
| gt_auroc | 1 | -0.829 | 0.0416 | 6 | GNNExplainer | Saliency | no |

Predictive quality, so a non-transporting ranking cannot be put down to one backbone fitting worse:

- GINE, seed 0: test AUC 0.943
- GINE, seed 1: test AUC 0.929
- GPS, seed 0: test AUC 0.939
- GPS, seed 1: test AUC 0.947

Faithfulness vs correctness, within each backbone (a coefficient pooled over a crossed design mixes the two factors back together):

- GINE: rho = +0.084 (p = 0.7954, n = 12)
- GPS: rho = -0.531 (p = 0.0754, n = 12)

### MolMotifHard

24 cells: 6 attributors x 2 backbones x 2 seeds.

| metric | seed | rho | p | n | best on A | best on B | same |
| --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| gt_auroc | 0 | +0.829 | 0.0416 | 6 | IntegratedGradients | IntegratedGradients | yes |
| gt_auroc | 1 | +0.771 | 0.0724 | 6 | Saliency | Saliency | yes |

Predictive quality, so a non-transporting ranking cannot be put down to one backbone fitting worse:

- GINE, seed 0: test AUC 0.997
- GINE, seed 1: test AUC 0.990
- GPS, seed 0: test AUC 0.918
- GPS, seed 1: test AUC 0.953

Faithfulness vs correctness, within each backbone (a coefficient pooled over a crossed design mixes the two factors back together):

- GINE: rho = +0.245 (p = 0.4433, n = 12)
- GPS: rho = +0.252 (p = 0.4299, n = 12)

### Across arms

Over 4 (arm, seed) comparisons: the best-localising attributor is the same on both backbones in 2, and the ranking is negatively correlated in 2. The arms are not pooled -- different molecules and different label semantics -- so this is a count of replications, not an estimate.

## Direction, not just location

Crippen logP relabels real molecules with a target that is *exactly* the sum of analytic per-atom contributions, each with a sign. It is the only arm here on which attribution direction is answerable at all; every other ground truth is a 0/1 location mask, which has nothing to say about sign.

Read the edge column, not the raw agreement: sign agreement has no fixed null, so on a molecule whose atoms mostly push one way a constant-sign attribution scores high while recovering nothing.

| split | seed | attributor | weighted sign agr. | chance | edge | GT AUROC | n |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| random | 0 | Deconvolution | 0.657 | 0.681 | -0.024 | 0.543 | 20 |
| random | 1 | Deconvolution | 0.731 | 0.717 | +0.014 | 0.589 | 20 |
| random | 0 | GNNExplainer | — | — | — | 0.383 | 20 |
| random | 1 | GNNExplainer | — | — | — | 0.396 | 20 |
| random | 0 | GuidedBackprop | 0.626 | 0.681 | -0.055 | 0.520 | 20 |
| random | 1 | GuidedBackprop | 0.712 | 0.717 | -0.005 | 0.525 | 20 |
| random | 0 | InputXGradient | 0.249 | 0.681 | -0.433 | 0.561 | 20 |
| random | 1 | InputXGradient | 0.298 | 0.717 | -0.418 | 0.559 | 20 |
| random | 0 | IntegratedGradients | 0.335 | 0.681 | -0.347 | 0.433 | 20 |
| random | 1 | IntegratedGradients | 0.366 | 0.717 | -0.351 | 0.529 | 20 |
| scaffold | 0 | Deconvolution | 0.614 | 0.702 | -0.088 | 0.550 | 20 |
| scaffold | 1 | Deconvolution | 0.613 | 0.702 | -0.089 | 0.577 | 20 |
| scaffold | 0 | GNNExplainer | — | — | — | 0.384 | 20 |
| scaffold | 1 | GNNExplainer | — | — | — | 0.405 | 20 |
| scaffold | 0 | GuidedBackprop | 0.574 | 0.702 | -0.127 | 0.489 | 20 |
| scaffold | 1 | GuidedBackprop | 0.608 | 0.702 | -0.094 | 0.515 | 20 |
| scaffold | 0 | InputXGradient | 0.526 | 0.702 | -0.176 | 0.561 | 20 |
| scaffold | 1 | InputXGradient | 0.471 | 0.702 | -0.231 | 0.537 | 20 |
| scaffold | 0 | IntegratedGradients | 0.529 | 0.702 | -0.173 | 0.506 | 20 |
| scaffold | 1 | IntegratedGradients | 0.615 | 0.702 | -0.087 | 0.468 | 20 |

Reporting no direction at all, so not scored above: `GNNExplainer`.

### Is this just a model that did not fit?

No. The same checkpoints the attributions are computed on:

- test R^2 0.621-0.815, RMSE 0.968-1.504 logP units, over 4 (split, seed) fits
- occlusion-attribution correlation positive in 20/20 cells, +0.141 to +0.884

So on this arm the attributions track the model in *magnitude* while carrying no recoverable information about *sign*. The two come apart; only one of them is what a reader of an attribution map takes themselves to be seeing.

### How often is there any sign structure at all?

An attribution that gives every atom the same sign cannot express a per-atom direction, and scores its own chance baseline by construction. Share of molecules where that is what the attributor returned:

- Deconvolution: 44/80 (55%)
- GuidedBackprop: 45/80 (56%)
- InputXGradient: 4/80 (5%)
- IntegratedGradients: 44/80 (55%)

The cells furthest *below* chance are the ones that do vary the sign and get it wrong, which is a different failure from returning nothing.

### Does location predict direction?

If it does not, no location-only benchmark -- which is every other benchmark in this paper and in the literature -- can be read as evidence about direction.

- GINE, random, seed 0: rho = -0.200 (p = 0.8000, n = 4)
- GINE, random, seed 1: rho = +0.200 (p = 0.8000, n = 4)
- GINE, scaffold, seed 0: rho = -0.400 (p = 0.6000, n = 4)
- GINE, scaffold, seed 1: rho = -0.400 (p = 0.6000, n = 4)

### Under scaffold shift

Each attributor's edge on the scaffold split minus its own edge on the random split, paired within a backbone and a seed.

- GINE, Deconvolution, seed 0: -0.088 (scaffold) vs -0.024 (random), delta -0.064
- GINE, Deconvolution, seed 1: -0.089 (scaffold) vs +0.014 (random), delta -0.103
- GINE, GuidedBackprop, seed 0: -0.127 (scaffold) vs -0.055 (random), delta -0.073
- GINE, GuidedBackprop, seed 1: -0.094 (scaffold) vs -0.005 (random), delta -0.089
- GINE, InputXGradient, seed 0: -0.176 (scaffold) vs -0.433 (random), delta +0.256
- GINE, InputXGradient, seed 1: -0.231 (scaffold) vs -0.418 (random), delta +0.187
- GINE, IntegratedGradients, seed 0: -0.173 (scaffold) vs -0.347 (random), delta +0.173
- GINE, IntegratedGradients, seed 1: -0.087 (scaffold) vs -0.351 (random), delta +0.264
