# Does the attributor ranking transport across backbones?

Attributors compared on every backbone: GNNExplainer, GuidedBackprop, InputXGradient, IntegratedGradients, PGExplainer, Saliency (6).
Excluded from the crossed comparison: SubgraphX (ran on GINE only).
Backbones: AttentiveFP, GAT, GCN, GINE, MPNN.
Cell-runs read: 930.

## gt_auroc

| attributor | AttentiveFP | GAT | GCN | GINE | MPNN |
|---|---|---|---|---|---|
| GNNExplainer | 0.604 | 0.490 | 0.501 | 0.577 | 0.563 |
| GuidedBackprop | 0.653 | 0.751 | 0.737 | 0.758 | 0.746 |
| InputXGradient | 0.642 | 0.683 | 0.715 | 0.773 | 0.748 |
| IntegratedGradients | 0.720 | 0.717 | 0.658 | 0.853 | 0.755 |
| PGExplainer | 0.798 | 0.441 | 0.521 | 0.409 | 0.435 |
| Saliency | 0.653 | 0.749 | 0.756 | 0.776 | 0.751 |

Leader per backbone:
  - AttentiveFP: PGExplainer (0.798, margin 0.078)
  - GAT: GuidedBackprop (0.751, margin 0.002)
  - GCN: Saliency (0.756, margin 0.018)
  - GINE: IntegratedGradients (0.853, margin 0.077)
  - MPNN: IntegratedGradients (0.755, margin 0.004)
Distinct leaders across 5 backbones: 4.

Ranking transport vs GINE: 120 comparisons (0 excluded as flat).
  mean rho 0.480, median 0.638, 99 positive / 21 negative
  same best attributor as GINE: 22 of 120 (18.3%)
  uniform chance over 6 attributors is 16.7%; exact binomial p = 0.624 (NOT distinguishable from chance)
  - AttentiveFP: mean rho 0.227, top-1 agrees 3/30
  - GAT: mean rho 0.407, top-1 agrees 5/30
  - GCN: mean rho 0.702, top-1 agrees 10/30
  - MPNN: mean rho 0.585, top-1 agrees 4/30

CONTROL -- same backbone, different seed: 150 pairs, mean rho 0.753, top-1 agrees 88/150 (58.7%)

Leave-one-attributor-out (cross vs control, top-1 %):
  - without GNNExplainer: cross 18.3 vs control 65.3
  - without GuidedBackprop: cross 26.7 vs control 66.0
  - without InputXGradient: cross 26.7 vs control 62.7
  - without IntegratedGradients: cross 26.7 vs control 54.0
  - without PGExplainer: cross 25.0 vs control 60.0
  - without Saliency: cross 20.8 vs control 68.0
  control exceeds cross in every subset: True
  cross stays at chance in every subset: True

## occ_spearman

| attributor | AttentiveFP | GAT | GCN | GINE | MPNN |
|---|---|---|---|---|---|
| GNNExplainer | 0.399 | 0.191 | 0.083 | 0.055 | 0.133 |
| GuidedBackprop | 0.475 | 0.263 | 0.178 | 0.160 | 0.225 |
| InputXGradient | 0.500 | 0.261 | 0.171 | 0.086 | 0.224 |
| IntegratedGradients | 0.505 | 0.305 | 0.147 | 0.115 | 0.233 |
| PGExplainer | 0.347 | 0.153 | 0.062 | -0.082 | 0.006 |
| Saliency | 0.475 | 0.270 | 0.173 | 0.090 | 0.223 |

Leader per backbone:
  - AttentiveFP: IntegratedGradients (0.505, margin 0.004)
  - GAT: IntegratedGradients (0.305, margin 0.036)
  - GCN: GuidedBackprop (0.178, margin 0.005)
  - GINE: GuidedBackprop (0.160, margin 0.045)
  - MPNN: IntegratedGradients (0.233, margin 0.008)
Distinct leaders across 5 backbones: 2.

Ranking transport vs GINE: 120 comparisons (0 excluded as flat).
  mean rho 0.200, median 0.302, 82 positive / 38 negative
  same best attributor as GINE: 19 of 120 (15.8%)
  uniform chance over 6 attributors is 16.7%; exact binomial p = 0.903 (NOT distinguishable from chance)
  - AttentiveFP: mean rho 0.146, top-1 agrees 5/30
  - GAT: mean rho 0.236, top-1 agrees 5/30
  - GCN: mean rho 0.229, top-1 agrees 7/30
  - MPNN: mean rho 0.190, top-1 agrees 2/30

CONTROL -- same backbone, different seed: 150 pairs, mean rho 0.447, top-1 agrees 50/150 (33.3%)

Leave-one-attributor-out (cross vs control, top-1 %):
  - without GNNExplainer: cross 20.0 vs control 36.7
  - without GuidedBackprop: cross 21.7 vs control 26.7
  - without InputXGradient: cross 21.7 vs control 40.0
  - without IntegratedGradients: cross 18.3 vs control 39.3
  - without PGExplainer: cross 17.5 vs control 40.0
  - without Saliency: cross 16.7 vs control 34.0
  control exceeds cross in every subset: True
  cross stays at chance in every subset: True

