# RESULTS.md — validated numbers only

> Every number here is computed by code in this run and traceable to a
> logged artifact under `artifacts/`. No placeholders. See `LIMITATIONS.md`
> for caveats (notably: MUTAG ground truth is a chemically motivated
> nitro-motif *proxy*, not annotator labels).

## Classification audit matrix (dataset × backbone × attributor)

| dataset | backbone | attributor | split | seed | n_mol | acc | auc | gt_auroc | gt_auroc_signed | gt_topk | gt_auprc | motif_top1 | occ_spearman | occ_top1 | fid+ | fid- | sparsity | ece |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

## Regression audit matrix

| dataset | backbone | attributor | split | seed | n_mol | rmse | mae | r2 | motif_top1 | occ_spearman | occ_top1 | fid+ | fid- | sparsity | dir_agree | dir_chance | dir_rho |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CrippenLogP | GINE | Deconvolution | random | 0 | 20 | 1.065 | 0.724 | 0.794 | 0.626 | 0.439 | 0.700 | -1.557 | -4.707 | 0.782 | 0.657 | 0.681 | -0.480 |
| CrippenLogP | GINE | Deconvolution | random | 1 | 20 | 0.968 | 0.667 | 0.815 | 0.716 | 0.232 | 0.650 | -0.420 | -0.533 | 0.774 | 0.731 | 0.717 | -0.169 |
| CrippenLogP | GINE | Deconvolution | scaffold | 0 | 20 | 1.406 | 1.019 | 0.669 | 0.798 | 0.664 | 0.950 | 0.944 | 3.202 | 0.771 | 0.614 | 0.702 | -0.055 |
| CrippenLogP | GINE | Deconvolution | scaffold | 1 | 20 | 1.504 | 1.047 | 0.621 | 0.778 | 0.500 | 0.750 | 5.165 | 15.975 | 0.776 | 0.613 | 0.702 | 0.183 |
| CrippenLogP | GINE | GNNExplainer | random | 0 | 20 | 1.065 | 0.724 | 0.794 | 0.713 | 0.850 | 1.000 | -1.822 | -4.265 | 0.782 | — | — | — |
| CrippenLogP | GINE | GNNExplainer | random | 1 | 20 | 0.968 | 0.667 | 0.815 | 0.787 | 0.141 | 0.500 | 0.018 | -0.348 | 0.776 | — | — | — |
| CrippenLogP | GINE | GNNExplainer | scaffold | 0 | 20 | 1.406 | 1.019 | 0.669 | 0.798 | 0.635 | 0.950 | 0.691 | 3.612 | 0.781 | — | — | — |
| CrippenLogP | GINE | GNNExplainer | scaffold | 1 | 20 | 1.504 | 1.047 | 0.621 | 0.799 | 0.350 | 0.750 | 1.157 | 23.413 | 0.781 | — | — | — |
| CrippenLogP | GINE | GuidedBackprop | random | 0 | 20 | 1.065 | 0.724 | 0.794 | 0.645 | 0.319 | 0.600 | -1.186 | -5.000 | 0.782 | 0.626 | 0.681 | -0.252 |
| CrippenLogP | GINE | GuidedBackprop | random | 1 | 20 | 0.968 | 0.667 | 0.815 | 0.735 | 0.144 | 0.450 | -0.206 | -0.712 | 0.769 | 0.712 | 0.717 | 0.137 |
| CrippenLogP | GINE | GuidedBackprop | scaffold | 0 | 20 | 1.406 | 1.019 | 0.669 | 0.760 | 0.766 | 0.900 | 1.058 | 3.245 | 0.800 | 0.574 | 0.702 | 0.180 |
| CrippenLogP | GINE | GuidedBackprop | scaffold | 1 | 20 | 1.504 | 1.047 | 0.621 | 0.802 | 0.329 | 0.650 | 3.857 | 18.506 | 0.788 | 0.608 | 0.702 | 0.382 |
| CrippenLogP | GINE | InputXGradient | random | 0 | 20 | 1.065 | 0.724 | 0.794 | 0.656 | 0.373 | 0.750 | -1.185 | -5.045 | 0.774 | 0.249 | 0.681 | -0.166 |
| CrippenLogP | GINE | InputXGradient | random | 1 | 20 | 0.968 | 0.667 | 0.815 | 0.740 | 0.172 | 0.550 | -0.324 | -0.535 | 0.771 | 0.298 | 0.717 | -0.038 |
| CrippenLogP | GINE | InputXGradient | scaffold | 0 | 20 | 1.406 | 1.019 | 0.669 | 0.839 | 0.833 | 1.000 | 1.006 | 3.188 | 0.777 | 0.526 | 0.702 | -0.032 |
| CrippenLogP | GINE | InputXGradient | scaffold | 1 | 20 | 1.504 | 1.047 | 0.621 | 0.830 | 0.406 | 0.700 | 5.389 | 16.719 | 0.768 | 0.471 | 0.702 | -0.194 |
| CrippenLogP | GINE | IntegratedGradients | random | 0 | 20 | 1.065 | 0.724 | 0.794 | 0.678 | 0.730 | 0.900 | -1.679 | -4.932 | 0.780 | 0.335 | 0.681 | 0.476 |
| CrippenLogP | GINE | IntegratedGradients | random | 1 | 20 | 0.968 | 0.667 | 0.815 | 0.702 | 0.235 | 0.600 | -0.651 | -0.415 | 0.767 | 0.366 | 0.717 | 0.516 |
| CrippenLogP | GINE | IntegratedGradients | scaffold | 0 | 20 | 1.406 | 1.019 | 0.669 | 0.773 | 0.884 | 0.900 | 1.292 | 2.862 | 0.778 | 0.529 | 0.702 | 0.212 |
| CrippenLogP | GINE | IntegratedGradients | scaffold | 1 | 20 | 1.504 | 1.047 | 0.621 | 0.811 | 0.577 | 0.750 | 6.313 | 11.917 | 0.776 | 0.615 | 0.702 | -0.135 |

### Metric legend
- **acc/auc**: classification test accuracy / ROC-AUC (AUC is the honest signal on imbalanced sets, where accuracy tracks the majority class). **gt_auroc_signed**: localisation ranked by the signed attribution rather than its magnitude. Not direction accuracy: the mask marks where a motif is, not whether it raises or lowers the prediction, so this can read 1.0 with every attribution negative. Blank where the method reports no direction.

**gt_auroc/gt_auprc**: attribution vs ground-truth motif mask (Tier-1 only; chance AUROC = 0.5; below 0.5 = *anti-aligned* with the motif).
- **rmse/mae/r2**: regression test-set error metrics (original units).
- **dir_agree/dir_chance**: weighted sign agreement between attribution and the signed per-atom target, and that cell's own chance baseline — the score earned by giving every atom the molecule's majority sign. Read the *difference*; `dir_agree` alone is not interpretable, and `dir_agree < dir_chance` means the attribution did worse than guessing the majority direction. **dir_rho**: Spearman correlation between the signed attribution and the signed target. Blank on every arm whose labels mark only where a rationale is, which is all of them bar one.
- **motif_top1**: fraction of attribution mass in the single top RDKit motif. **occ_spearman/occ_top1**: occlusion-vs-attribution faithfulness.
- **fid+/fid-**: Fidelity+ (predicted prob/value drop removing salient atoms; higher is better) / Fidelity- (removing non-salient; lower is better). **ece**: test-set expected calibration error (temperature-scaled).
