# RESULTS.md — validated numbers only

> Every number here is computed by code in this run and traceable to a
> logged artifact under `artifacts/`. No placeholders. See `LIMITATIONS.md`
> for caveats (notably: MUTAG ground truth is a chemically motivated
> nitro-motif *proxy*, not annotator labels).

## Classification audit matrix (dataset × backbone × attributor)

| dataset | backbone | attributor | split | seed | n_mol | acc | auc | gt_auroc | gt_auroc_signed | gt_topk | gt_auprc | motif_top1 | occ_spearman | occ_top1 | fid+ | fid- | sparsity | ece |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MolMotifHard | GINE | GNNExplainer | scaffold | 0 | 40 | 1.000 | 0.997 | 0.386 | — | 0.252 | 0.355 | 0.832 | -0.350 | 0.425 | 0.228 | 0.469 | 0.773 | 0.016 |
| MolMotifHard | GINE | GNNExplainer | scaffold | 1 | 40 | 1.000 | 0.990 | 0.613 | — | 0.340 | 0.443 | 0.825 | -0.112 | 0.375 | 0.391 | 0.462 | 0.773 | 0.009 |
| MolMotifHard | GINE | GraphMask | scaffold | 0 | 40 | 0.525 | 0.997 | 0.512 | — | 0.375 | 0.437 | 0.855 | 0.460 | 0.675 | -0.002 | 0.000 | 0.768 | 0.016 |
| MolMotifHard | GINE | GraphMask | scaffold | 1 | 40 | 0.550 | 0.990 | 0.490 | — | 0.390 | 0.431 | 0.856 | -0.102 | 0.400 | 0.023 | 0.025 | 0.762 | 0.009 |
| MolMotifHard | GINE | GuidedBackprop | scaffold | 0 | 40 | 1.000 | 0.997 | 0.999 | 0.748 | 0.975 | 0.992 | 0.831 | -0.128 | 0.400 | 0.471 | 0.226 | 0.767 | 0.016 |
| MolMotifHard | GINE | GuidedBackprop | scaffold | 1 | 40 | 1.000 | 0.990 | 0.973 | 0.671 | 0.925 | 0.950 | 0.811 | 0.075 | 0.500 | 0.462 | 0.170 | 0.766 | 0.009 |
| MolMotifHard | GINE | InputXGradient | scaffold | 0 | 40 | 1.000 | 0.997 | 0.998 | 0.323 | 0.975 | 0.986 | 0.822 | -0.026 | 0.400 | 0.472 | 0.230 | 0.766 | 0.016 |
| MolMotifHard | GINE | InputXGradient | scaffold | 1 | 40 | 1.000 | 0.990 | 0.971 | 0.682 | 0.883 | 0.934 | 0.800 | -0.051 | 0.425 | 0.445 | 0.114 | 0.773 | 0.009 |
| MolMotifHard | GINE | IntegratedGradients | scaffold | 0 | 40 | 1.000 | 0.997 | 1.000 | 0.678 | 0.988 | 0.996 | 0.817 | -0.032 | 0.400 | 0.472 | 0.228 | 0.769 | 0.016 |
| MolMotifHard | GINE | IntegratedGradients | scaffold | 1 | 40 | 1.000 | 0.990 | 0.976 | 0.867 | 0.896 | 0.946 | 0.783 | -0.038 | 0.500 | 0.460 | 0.135 | 0.771 | 0.009 |
| MolMotifHard | GINE | Saliency | scaffold | 0 | 40 | 1.000 | 0.997 | 0.996 | — | 0.963 | 0.974 | 0.821 | -0.045 | 0.425 | 0.472 | 0.227 | 0.768 | 0.016 |
| MolMotifHard | GINE | Saliency | scaffold | 1 | 40 | 1.000 | 0.990 | 0.987 | — | 0.944 | 0.952 | 0.808 | -0.057 | 0.425 | 0.393 | 0.189 | 0.772 | 0.009 |
| MolMotifHard | GPS | GNNExplainer | scaffold | 0 | 40 | 0.900 | 0.918 | 0.318 | — | 0.221 | 0.323 | 0.833 | 0.099 | 0.650 | 0.432 | 0.478 | 0.773 | 0.016 |
| MolMotifHard | GPS | GNNExplainer | scaffold | 1 | 40 | 0.850 | 0.953 | 0.367 | — | 0.221 | 0.321 | 0.830 | 0.208 | 0.650 | 0.257 | 0.255 | 0.773 | 0.074 |
| MolMotifHard | GPS | GraphMask | scaffold | 0 | 40 | 0.925 | 0.918 | 0.474 | — | 0.298 | 0.404 | 0.855 | -0.145 | 0.550 | 0.367 | 0.374 | 0.760 | 0.016 |
| MolMotifHard | GPS | GraphMask | scaffold | 1 | 40 | 0.850 | 0.953 | 0.495 | — | 0.335 | 0.391 | 0.855 | 0.155 | 0.625 | 0.279 | 0.292 | 0.761 | 0.074 |
| MolMotifHard | GPS | GuidedBackprop | scaffold | 0 | 40 | 0.900 | 0.918 | 0.626 | 0.240 | 0.469 | 0.569 | 0.702 | 0.038 | 0.475 | 0.433 | 0.478 | 0.761 | 0.016 |
| MolMotifHard | GPS | GuidedBackprop | scaffold | 1 | 40 | 0.850 | 0.953 | 0.706 | 0.415 | 0.537 | 0.619 | 0.707 | 0.188 | 0.625 | 0.250 | 0.265 | 0.765 | 0.074 |
| MolMotifHard | GPS | InputXGradient | scaffold | 0 | 40 | 0.900 | 0.918 | 0.468 | 0.472 | 0.385 | 0.457 | 0.700 | 0.006 | 0.450 | 0.436 | 0.478 | 0.758 | 0.016 |
| MolMotifHard | GPS | InputXGradient | scaffold | 1 | 40 | 0.850 | 0.953 | 0.686 | 0.524 | 0.481 | 0.587 | 0.699 | 0.185 | 0.650 | 0.254 | 0.262 | 0.765 | 0.074 |
| MolMotifHard | GPS | IntegratedGradients | scaffold | 0 | 40 | 0.900 | 0.918 | 0.634 | 0.355 | 0.467 | 0.555 | 0.709 | 0.051 | 0.525 | 0.428 | 0.478 | 0.768 | 0.016 |
| MolMotifHard | GPS | IntegratedGradients | scaffold | 1 | 40 | 0.850 | 0.953 | 0.616 | 0.435 | 0.425 | 0.532 | 0.718 | 0.231 | 0.650 | 0.246 | 0.272 | 0.760 | 0.074 |
| MolMotifHard | GPS | Saliency | scaffold | 0 | 40 | 0.900 | 0.918 | 0.573 | — | 0.431 | 0.537 | 0.703 | 0.063 | 0.475 | 0.436 | 0.478 | 0.763 | 0.016 |
| MolMotifHard | GPS | Saliency | scaffold | 1 | 40 | 0.850 | 0.953 | 0.714 | — | 0.550 | 0.614 | 0.708 | 0.157 | 0.625 | 0.251 | 0.264 | 0.765 | 0.074 |

### Metric legend
- **acc/auc**: classification test accuracy / ROC-AUC (AUC is the honest signal on imbalanced sets, where accuracy tracks the majority class). **gt_auroc_signed**: localisation ranked by the signed attribution rather than its magnitude. Not direction accuracy: the mask marks where a motif is, not whether it raises or lowers the prediction, so this can read 1.0 with every attribution negative. Blank where the method reports no direction.

**gt_auroc/gt_auprc**: attribution vs ground-truth motif mask (Tier-1 only; chance AUROC = 0.5; below 0.5 = *anti-aligned* with the motif).
- **rmse/mae/r2**: regression test-set error metrics (original units).
- **motif_top1**: fraction of attribution mass in the single top RDKit motif. **occ_spearman/occ_top1**: occlusion-vs-attribution faithfulness.
- **fid+/fid-**: Fidelity+ (predicted prob/value drop removing salient atoms; higher is better) / Fidelity- (removing non-salient; lower is better). **ece**: test-set expected calibration error (temperature-scaled).
