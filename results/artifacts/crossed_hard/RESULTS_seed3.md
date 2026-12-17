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
| MolMotifHard | GINE | GNNExplainer | scaffold | 2 | 40 | 0.975 | 0.993 | 0.492 | — | 0.315 | 0.390 | 0.821 | 0.041 | 0.450 | 0.344 | 0.431 | 0.773 | 0.023 |
| MolMotifHard | GINE | GNNExplainer | scaffold | 3 | 40 | 0.950 | 0.975 | 0.605 | — | 0.427 | 0.483 | 0.823 | -0.197 | 0.300 | 0.292 | 0.207 | 0.773 | 0.015 |
| MolMotifHard | GINE | GraphMask | scaffold | 0 | 40 | 1.000 | 0.997 | 0.515 | — | 0.394 | 0.434 | 0.855 | -0.327 | 0.425 | 0.401 | 0.469 | 0.763 | 0.016 |
| MolMotifHard | GINE | GraphMask | scaffold | 1 | 40 | 1.000 | 0.990 | 0.529 | — | 0.427 | 0.467 | 0.855 | -0.144 | 0.375 | 0.359 | 0.376 | 0.754 | 0.009 |
| MolMotifHard | GINE | GraphMask | scaffold | 2 | 40 | 0.975 | 0.993 | 0.555 | — | 0.429 | 0.484 | 0.856 | 0.100 | 0.425 | 0.396 | 0.372 | 0.764 | 0.023 |
| MolMotifHard | GINE | GraphMask | scaffold | 3 | 40 | 0.950 | 0.975 | 0.553 | — | 0.425 | 0.466 | 0.856 | -0.205 | 0.300 | 0.076 | 0.476 | 0.766 | 0.015 |
| MolMotifHard | GINE | GuidedBackprop | scaffold | 0 | 40 | 1.000 | 0.997 | 0.999 | 0.748 | 0.975 | 0.992 | 0.831 | -0.128 | 0.400 | 0.471 | 0.226 | 0.767 | 0.016 |
| MolMotifHard | GINE | GuidedBackprop | scaffold | 1 | 40 | 1.000 | 0.990 | 0.973 | 0.671 | 0.925 | 0.950 | 0.811 | 0.075 | 0.500 | 0.462 | 0.170 | 0.766 | 0.009 |
| MolMotifHard | GINE | GuidedBackprop | scaffold | 2 | 40 | 0.975 | 0.993 | 0.989 | 0.751 | 0.931 | 0.950 | 0.835 | 0.315 | 0.600 | 0.412 | 0.374 | 0.769 | 0.023 |
| MolMotifHard | GINE | GuidedBackprop | scaffold | 3 | 40 | 0.950 | 0.975 | 0.959 | 0.969 | 0.875 | 0.894 | 0.798 | -0.015 | 0.500 | 0.326 | 0.068 | 0.771 | 0.015 |
| MolMotifHard | GINE | InputXGradient | scaffold | 0 | 40 | 1.000 | 0.997 | 0.998 | 0.323 | 0.975 | 0.986 | 0.822 | -0.026 | 0.400 | 0.472 | 0.230 | 0.766 | 0.016 |
| MolMotifHard | GINE | InputXGradient | scaffold | 1 | 40 | 1.000 | 0.990 | 0.971 | 0.682 | 0.883 | 0.934 | 0.800 | -0.051 | 0.425 | 0.445 | 0.114 | 0.773 | 0.009 |
| MolMotifHard | GINE | InputXGradient | scaffold | 2 | 40 | 0.975 | 0.993 | 0.984 | 0.681 | 0.912 | 0.937 | 0.813 | 0.338 | 0.550 | 0.388 | 0.342 | 0.768 | 0.023 |
| MolMotifHard | GINE | InputXGradient | scaffold | 3 | 40 | 0.950 | 0.975 | 0.964 | 0.692 | 0.887 | 0.907 | 0.783 | 0.067 | 0.525 | 0.286 | 0.114 | 0.769 | 0.015 |
| MolMotifHard | GINE | IntegratedGradients | scaffold | 0 | 40 | 1.000 | 0.997 | 1.000 | 0.678 | 0.988 | 0.996 | 0.817 | -0.032 | 0.400 | 0.472 | 0.228 | 0.769 | 0.016 |
| MolMotifHard | GINE | IntegratedGradients | scaffold | 1 | 40 | 1.000 | 0.990 | 0.976 | 0.867 | 0.896 | 0.946 | 0.783 | -0.038 | 0.500 | 0.460 | 0.135 | 0.771 | 0.009 |
| MolMotifHard | GINE | IntegratedGradients | scaffold | 2 | 40 | 0.975 | 0.993 | 0.998 | 0.699 | 0.975 | 0.990 | 0.727 | 0.283 | 0.500 | 0.258 | 0.402 | 0.768 | 0.023 |
| MolMotifHard | GINE | IntegratedGradients | scaffold | 3 | 40 | 0.950 | 0.975 | 0.987 | 0.728 | 0.950 | 0.948 | 0.790 | 0.055 | 0.575 | 0.314 | 0.091 | 0.770 | 0.015 |
| MolMotifHard | GINE | Saliency | scaffold | 0 | 40 | 1.000 | 0.997 | 0.996 | — | 0.963 | 0.974 | 0.821 | -0.045 | 0.425 | 0.472 | 0.227 | 0.768 | 0.016 |
| MolMotifHard | GINE | Saliency | scaffold | 1 | 40 | 1.000 | 0.990 | 0.987 | — | 0.944 | 0.952 | 0.808 | -0.057 | 0.425 | 0.393 | 0.189 | 0.772 | 0.009 |
| MolMotifHard | GINE | Saliency | scaffold | 2 | 40 | 0.975 | 0.993 | 0.986 | — | 0.912 | 0.943 | 0.814 | 0.312 | 0.550 | 0.432 | 0.362 | 0.765 | 0.023 |
| MolMotifHard | GINE | Saliency | scaffold | 3 | 40 | 0.950 | 0.975 | 0.961 | — | 0.887 | 0.900 | 0.787 | 0.074 | 0.525 | 0.292 | 0.122 | 0.769 | 0.015 |
| MolMotifHard | GPS | GNNExplainer | scaffold | 0 | 40 | 0.900 | 0.918 | 0.318 | — | 0.221 | 0.323 | 0.833 | 0.099 | 0.650 | 0.432 | 0.478 | 0.773 | 0.016 |
| MolMotifHard | GPS | GNNExplainer | scaffold | 1 | 40 | 0.850 | 0.953 | 0.367 | — | 0.221 | 0.321 | 0.830 | 0.208 | 0.650 | 0.257 | 0.255 | 0.773 | 0.074 |
| MolMotifHard | GPS | GNNExplainer | scaffold | 2 | 40 | 1.000 | 0.985 | 0.320 | — | 0.208 | 0.317 | 0.836 | -0.255 | 0.275 | 0.273 | 0.362 | 0.773 | 0.020 |
| MolMotifHard | GPS | GNNExplainer | scaffold | 3 | 40 | 0.900 | 0.939 | 0.301 | — | 0.208 | 0.319 | 0.837 | -0.024 | 0.600 | 0.379 | 0.380 | 0.773 | 0.050 |
| MolMotifHard | GPS | GraphMask | scaffold | 0 | 40 | 0.900 | 0.918 | 0.472 | — | 0.298 | 0.403 | 0.856 | 0.109 | 0.650 | 0.449 | 0.478 | 0.760 | 0.016 |
| MolMotifHard | GPS | GraphMask | scaffold | 1 | 40 | 0.850 | 0.953 | 0.517 | — | 0.348 | 0.409 | 0.855 | 0.158 | 0.625 | 0.244 | 0.276 | 0.761 | 0.074 |
| MolMotifHard | GPS | GraphMask | scaffold | 2 | 40 | 1.000 | 0.985 | 0.514 | — | 0.381 | 0.438 | 0.855 | -0.252 | 0.275 | 0.104 | 0.404 | 0.767 | 0.020 |
| MolMotifHard | GPS | GraphMask | scaffold | 3 | 40 | 0.900 | 0.939 | 0.435 | — | 0.285 | 0.360 | 0.856 | -0.009 | 0.600 | 0.379 | 0.380 | 0.750 | 0.050 |
| MolMotifHard | GPS | GuidedBackprop | scaffold | 0 | 40 | 0.900 | 0.918 | 0.626 | 0.240 | 0.469 | 0.569 | 0.702 | 0.038 | 0.475 | 0.433 | 0.478 | 0.761 | 0.016 |
| MolMotifHard | GPS | GuidedBackprop | scaffold | 1 | 40 | 0.850 | 0.953 | 0.706 | 0.415 | 0.537 | 0.619 | 0.707 | 0.188 | 0.625 | 0.250 | 0.265 | 0.765 | 0.074 |
| MolMotifHard | GPS | GuidedBackprop | scaffold | 2 | 40 | 1.000 | 0.985 | 0.905 | 0.121 | 0.762 | 0.884 | 0.764 | 0.162 | 0.525 | 0.404 | 0.344 | 0.770 | 0.020 |
| MolMotifHard | GPS | GuidedBackprop | scaffold | 3 | 40 | 0.900 | 0.939 | 0.671 | 0.341 | 0.471 | 0.580 | 0.698 | -0.167 | 0.300 | 0.378 | 0.380 | 0.764 | 0.050 |
| MolMotifHard | GPS | InputXGradient | scaffold | 0 | 40 | 0.900 | 0.918 | 0.468 | 0.472 | 0.385 | 0.457 | 0.700 | 0.006 | 0.450 | 0.436 | 0.478 | 0.758 | 0.016 |
| MolMotifHard | GPS | InputXGradient | scaffold | 1 | 40 | 0.850 | 0.953 | 0.686 | 0.524 | 0.481 | 0.587 | 0.699 | 0.185 | 0.650 | 0.254 | 0.262 | 0.765 | 0.074 |
| MolMotifHard | GPS | InputXGradient | scaffold | 2 | 40 | 1.000 | 0.985 | 0.905 | 0.624 | 0.781 | 0.863 | 0.707 | 0.175 | 0.525 | 0.404 | 0.331 | 0.766 | 0.020 |
| MolMotifHard | GPS | InputXGradient | scaffold | 3 | 40 | 0.900 | 0.939 | 0.666 | 0.416 | 0.419 | 0.540 | 0.685 | -0.146 | 0.375 | 0.378 | 0.380 | 0.757 | 0.050 |
| MolMotifHard | GPS | IntegratedGradients | scaffold | 0 | 40 | 0.900 | 0.918 | 0.634 | 0.355 | 0.467 | 0.555 | 0.709 | 0.051 | 0.525 | 0.428 | 0.478 | 0.768 | 0.016 |
| MolMotifHard | GPS | IntegratedGradients | scaffold | 1 | 40 | 0.850 | 0.953 | 0.616 | 0.435 | 0.425 | 0.532 | 0.718 | 0.231 | 0.650 | 0.246 | 0.272 | 0.760 | 0.074 |
| MolMotifHard | GPS | IntegratedGradients | scaffold | 2 | 40 | 1.000 | 0.985 | 0.883 | 0.449 | 0.769 | 0.858 | 0.727 | 0.077 | 0.575 | 0.404 | 0.314 | 0.765 | 0.020 |
| MolMotifHard | GPS | IntegratedGradients | scaffold | 3 | 40 | 0.900 | 0.939 | 0.642 | 0.338 | 0.425 | 0.546 | 0.712 | -0.067 | 0.525 | 0.378 | 0.380 | 0.766 | 0.050 |
| MolMotifHard | GPS | Saliency | scaffold | 0 | 40 | 0.900 | 0.918 | 0.573 | — | 0.431 | 0.537 | 0.703 | 0.063 | 0.475 | 0.436 | 0.478 | 0.763 | 0.016 |
| MolMotifHard | GPS | Saliency | scaffold | 1 | 40 | 0.850 | 0.953 | 0.714 | — | 0.550 | 0.614 | 0.708 | 0.157 | 0.625 | 0.251 | 0.264 | 0.765 | 0.074 |
| MolMotifHard | GPS | Saliency | scaffold | 2 | 40 | 1.000 | 0.985 | 0.923 | — | 0.775 | 0.891 | 0.748 | 0.166 | 0.525 | 0.404 | 0.344 | 0.771 | 0.020 |
| MolMotifHard | GPS | Saliency | scaffold | 3 | 40 | 0.900 | 0.939 | 0.678 | — | 0.467 | 0.570 | 0.698 | -0.145 | 0.325 | 0.378 | 0.380 | 0.764 | 0.050 |

### Metric legend
- **acc/auc**: classification test accuracy / ROC-AUC (AUC is the honest signal on imbalanced sets, where accuracy tracks the majority class). **gt_auroc_signed**: localisation ranked by the signed attribution rather than its magnitude. Not direction accuracy: the mask marks where a motif is, not whether it raises or lowers the prediction, so this can read 1.0 with every attribution negative. Blank where the method reports no direction.

**gt_auroc/gt_auprc**: attribution vs ground-truth motif mask (Tier-1 only; chance AUROC = 0.5; below 0.5 = *anti-aligned* with the motif).
- **rmse/mae/r2**: regression test-set error metrics (original units).
- **dir_agree/dir_chance**: weighted sign agreement between attribution and the signed per-atom target, and that cell's own chance baseline — the score earned by giving every atom the molecule's majority sign. Read the *difference*; `dir_agree` alone is not interpretable, and `dir_agree < dir_chance` means the attribution did worse than guessing the majority direction. **dir_rho**: Spearman correlation between the signed attribution and the signed target. Blank on every arm whose labels mark only where a rationale is, which is all of them bar one.
- **motif_top1**: fraction of attribution mass in the single top RDKit motif. **occ_spearman/occ_top1**: occlusion-vs-attribution faithfulness.
- **fid+/fid-**: Fidelity+ (predicted prob/value drop removing salient atoms; higher is better) / Fidelity- (removing non-salient; lower is better). **ece**: test-set expected calibration error (temperature-scaled).
