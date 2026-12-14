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
| CrippenLogP | GPS | Deconvolution | random | 0 | 20 | 1.324 | 0.805 | 0.681 | 0.640 | 0.665 | 0.850 | -3.061 | -7.879 | 0.780 | 0.293 | 0.681 | -0.079 |
| CrippenLogP | GPS | Deconvolution | random | 1 | 20 | 0.955 | 0.668 | 0.820 | 0.741 | -0.099 | 0.050 | -0.808 | -0.877 | 0.772 | 0.264 | 0.717 | -0.218 |
| CrippenLogP | GPS | Deconvolution | scaffold | 0 | 20 | 1.729 | 1.143 | 0.499 | 0.782 | 0.765 | 0.850 | -2.538 | -8.348 | 0.779 | 0.391 | 0.702 | 0.043 |
| CrippenLogP | GPS | Deconvolution | scaffold | 1 | 20 | 1.563 | 1.050 | 0.590 | 0.795 | 0.258 | 0.650 | -0.218 | -0.752 | 0.773 | 0.492 | 0.702 | 0.174 |
| CrippenLogP | GPS | GNNExplainer | random | 0 | 20 | 1.324 | 0.805 | 0.681 | 0.722 | 0.724 | 0.900 | -2.862 | -8.786 | 0.782 | — | — | — |
| CrippenLogP | GPS | GNNExplainer | random | 1 | 20 | 0.955 | 0.668 | 0.820 | 0.789 | -0.146 | 0.050 | -0.606 | -1.118 | 0.776 | — | — | — |
| CrippenLogP | GPS | GNNExplainer | scaffold | 0 | 20 | 1.729 | 1.143 | 0.499 | 0.804 | 0.858 | 0.900 | -2.551 | -8.685 | 0.781 | — | — | — |
| CrippenLogP | GPS | GNNExplainer | scaffold | 1 | 20 | 1.563 | 1.050 | 0.590 | 0.798 | 0.381 | 0.650 | -0.103 | -1.333 | 0.781 | — | — | — |
| CrippenLogP | GPS | GuidedBackprop | random | 0 | 20 | 1.324 | 0.805 | 0.681 | 0.643 | 0.689 | 0.850 | -3.045 | -7.724 | 0.782 | 0.243 | 0.681 | -0.169 |
| CrippenLogP | GPS | GuidedBackprop | random | 1 | 20 | 0.955 | 0.668 | 0.820 | 0.745 | -0.094 | 0.050 | -0.677 | -0.982 | 0.772 | 0.319 | 0.717 | -0.220 |
| CrippenLogP | GPS | GuidedBackprop | scaffold | 0 | 20 | 1.729 | 1.143 | 0.499 | 0.638 | 0.830 | 0.750 | -2.132 | -8.911 | 0.811 | 0.357 | 0.702 | 0.003 |
| CrippenLogP | GPS | GuidedBackprop | scaffold | 1 | 20 | 1.563 | 1.050 | 0.590 | 0.646 | 0.258 | 0.550 | -0.223 | -1.631 | 0.803 | 0.476 | 0.702 | 0.311 |
| CrippenLogP | GPS | InputXGradient | random | 0 | 20 | 1.324 | 0.805 | 0.681 | 0.653 | 0.567 | 0.800 | -2.914 | -8.397 | 0.776 | 0.250 | 0.681 | -0.254 |
| CrippenLogP | GPS | InputXGradient | random | 1 | 20 | 0.955 | 0.668 | 0.820 | 0.749 | -0.102 | 0.050 | -0.615 | -1.100 | 0.771 | 0.215 | 0.717 | -0.192 |
| CrippenLogP | GPS | InputXGradient | scaffold | 0 | 20 | 1.729 | 1.143 | 0.499 | 0.811 | 0.788 | 0.850 | -2.474 | -8.701 | 0.764 | 0.250 | 0.702 | -0.359 |
| CrippenLogP | GPS | InputXGradient | scaffold | 1 | 20 | 1.563 | 1.050 | 0.590 | 0.811 | 0.288 | 0.650 | 0.094 | -1.470 | 0.771 | 0.325 | 0.702 | -0.233 |
| CrippenLogP | GPS | IntegratedGradients | random | 0 | 20 | 1.324 | 0.805 | 0.681 | 0.656 | 0.814 | 0.900 | -3.732 | -6.278 | 0.778 | 0.335 | 0.681 | 0.138 |
| CrippenLogP | GPS | IntegratedGradients | random | 1 | 20 | 0.955 | 0.668 | 0.820 | 0.767 | -0.115 | 0.050 | -0.702 | -1.081 | 0.772 | 0.486 | 0.717 | 0.071 |
| CrippenLogP | GPS | IntegratedGradients | scaffold | 0 | 20 | 1.729 | 1.143 | 0.499 | 0.788 | 0.782 | 0.900 | -2.629 | -8.288 | 0.764 | 0.387 | 0.702 | -0.034 |
| CrippenLogP | GPS | IntegratedGradients | scaffold | 1 | 20 | 1.563 | 1.050 | 0.590 | 0.744 | 0.333 | 0.650 | -0.714 | 0.209 | 0.766 | 0.666 | 0.702 | 0.096 |

### Metric legend
- **acc/auc**: classification test accuracy / ROC-AUC (AUC is the honest signal on imbalanced sets, where accuracy tracks the majority class). **gt_auroc_signed**: localisation ranked by the signed attribution rather than its magnitude. Not direction accuracy: the mask marks where a motif is, not whether it raises or lowers the prediction, so this can read 1.0 with every attribution negative. Blank where the method reports no direction.

**gt_auroc/gt_auprc**: attribution vs ground-truth motif mask (Tier-1 only; chance AUROC = 0.5; below 0.5 = *anti-aligned* with the motif).
- **rmse/mae/r2**: regression test-set error metrics (original units).
- **dir_agree/dir_chance**: weighted sign agreement between attribution and the signed per-atom target, and that cell's own chance baseline — the score earned by giving every atom the molecule's majority sign. Read the *difference*; `dir_agree` alone is not interpretable, and `dir_agree < dir_chance` means the attribution did worse than guessing the majority direction. **dir_rho**: Spearman correlation between the signed attribution and the signed target. Blank on every arm whose labels mark only where a rationale is, which is all of them bar one.
- **motif_top1**: fraction of attribution mass in the single top RDKit motif. **occ_spearman/occ_top1**: occlusion-vs-attribution faithfulness.
- **fid+/fid-**: Fidelity+ (predicted prob/value drop removing salient atoms; higher is better) / Fidelity- (removing non-salient; lower is better). **ece**: test-set expected calibration error (temperature-scaled).
