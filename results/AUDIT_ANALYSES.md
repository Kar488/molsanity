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

1 arm(s): MUTAG. Each varies attributor and backbone together on one dataset, one split, the same molecules and the same seeds -- the smallest design that can tell an attributor effect from a backbone effect.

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

## Direction, not just location

No signed-ground-truth artifacts present.
