# RESULTS.md — validated numbers only

> Every number here is computed by code in this run and traceable to a
> logged artifact under `artifacts/`. No placeholders. See `LIMITATIONS.md`
> for caveats (notably: MUTAG ground truth is a chemically motivated
> nitro-motif *proxy*, not annotator labels).

## Classification audit matrix (dataset × backbone × attributor)

| dataset | backbone | attributor | split | seed | n_mol | acc | auc | gt_auroc | gt_auroc_signed | gt_topk | gt_auprc | motif_top1 | occ_spearman | occ_top1 | fid+ | fid- | sparsity | ece |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Benzene | AttentiveFP | Attention | random | 0 | 200 | 0.940 | 0.973 | 0.450 | — | 0.308 | 0.394 | 0.759 | 0.149 | 0.410 | 0.045 | 0.481 | 0.781 | 0.025 |
| Benzene | AttentiveFP | Attention | random | 1 | 200 | 0.890 | 0.980 | 0.524 | — | 0.360 | 0.469 | 0.771 | 0.376 | 0.510 | 0.095 | 0.468 | 0.780 | 0.034 |
| Benzene | AttentiveFP | Attention | random | 2 | 200 | 0.905 | 0.976 | 0.436 | — | 0.264 | 0.375 | 0.774 | 0.267 | 0.470 | 0.129 | 0.484 | 0.779 | 0.035 |
| Benzene | AttentiveFP | Attention | scaffold | 0 | 200 | 0.840 | 0.979 | 0.469 | — | 0.297 | 0.396 | 0.810 | 0.308 | 0.475 | 0.188 | 0.364 | 0.782 | 0.039 |
| Benzene | AttentiveFP | Attention | scaffold | 1 | 200 | 0.845 | 0.963 | 0.458 | — | 0.299 | 0.380 | 0.812 | 0.262 | 0.430 | 0.144 | 0.487 | 0.783 | 0.041 |
| Benzene | AttentiveFP | Attention | scaffold | 2 | 200 | 0.870 | 0.971 | 0.409 | — | 0.213 | 0.350 | 0.810 | 0.239 | 0.465 | 0.129 | 0.482 | 0.782 | 0.046 |
| Benzene | GAT | Attention | random | 0 | 200 | 0.975 | 0.995 | 0.563 | — | 0.410 | 0.491 | 0.772 | 0.460 | 0.530 | 0.129 | 0.487 | 0.780 | 0.018 |
| Benzene | GAT | Attention | random | 1 | 200 | 0.965 | 0.992 | 0.584 | — | 0.415 | 0.566 | 0.782 | 0.218 | 0.370 | 0.259 | 0.487 | 0.781 | 0.037 |
| Benzene | GAT | Attention | random | 2 | 200 | 0.735 | 0.983 | 0.544 | — | 0.372 | 0.515 | 0.784 | 0.386 | 0.495 | 0.142 | 0.146 | 0.779 | 0.128 |
| Benzene | GAT | Attention | scaffold | 0 | 200 | 0.970 | 1.000 | 0.603 | — | 0.405 | 0.569 | 0.825 | 0.532 | 0.540 | 0.169 | 0.363 | 0.783 | 0.019 |
| Benzene | GAT | Attention | scaffold | 1 | 200 | 0.965 | 0.998 | 0.558 | — | 0.384 | 0.542 | 0.824 | -0.031 | 0.435 | 0.270 | 0.372 | 0.783 | 0.017 |
| Benzene | GAT | Attention | scaffold | 2 | 200 | 0.950 | 0.999 | 0.553 | — | 0.383 | 0.530 | 0.822 | 0.044 | 0.360 | 0.217 | 0.309 | 0.783 | 0.042 |
| FluorideCarbonyl | AttentiveFP | Attention | random | 0 | 200 | 0.655 | 0.739 | 0.500 | — | 0.319 | 0.429 | 0.719 | 0.111 | 0.305 | 0.061 | 0.171 | 0.783 | 0.052 |
| FluorideCarbonyl | AttentiveFP | Attention | random | 1 | 200 | 0.660 | 0.729 | 0.520 | — | 0.312 | 0.432 | 0.705 | 0.028 | 0.255 | 0.093 | 0.173 | 0.782 | 0.069 |
| FluorideCarbonyl | AttentiveFP | Attention | random | 2 | 200 | 0.615 | 0.698 | 0.448 | — | 0.291 | 0.336 | 0.722 | 0.030 | 0.305 | 0.072 | 0.184 | 0.782 | 0.033 |
| FluorideCarbonyl | AttentiveFP | Attention | scaffold | 0 | 200 | 0.650 | 0.738 | 0.549 | — | 0.312 | 0.412 | 0.788 | 0.064 | 0.375 | 0.042 | 0.155 | 0.783 | 0.038 |
| FluorideCarbonyl | AttentiveFP | Attention | scaffold | 1 | 200 | 0.620 | 0.742 | 0.523 | — | 0.294 | 0.416 | 0.787 | 0.053 | 0.355 | 0.076 | 0.195 | 0.785 | 0.038 |
| FluorideCarbonyl | AttentiveFP | Attention | scaffold | 2 | 200 | 0.645 | 0.737 | 0.500 | — | 0.288 | 0.384 | 0.791 | 0.102 | 0.385 | 0.062 | 0.182 | 0.784 | 0.060 |
| FluorideCarbonyl | GAT | Attention | random | 0 | 200 | 0.705 | 0.812 | 0.548 | — | 0.292 | 0.461 | 0.727 | -0.049 | 0.430 | 0.316 | 0.373 | 0.784 | 0.069 |
| FluorideCarbonyl | GAT | Attention | random | 1 | 200 | 0.720 | 0.779 | 0.558 | — | 0.294 | 0.441 | 0.709 | -0.060 | 0.395 | 0.213 | 0.470 | 0.784 | 0.049 |
| FluorideCarbonyl | GAT | Attention | random | 2 | 200 | 0.755 | 0.854 | 0.498 | — | 0.275 | 0.406 | 0.723 | 0.211 | 0.565 | 0.373 | 0.481 | 0.783 | 0.030 |
| FluorideCarbonyl | GAT | Attention | scaffold | 0 | 200 | 0.785 | 0.890 | 0.547 | — | 0.270 | 0.459 | 0.797 | 0.108 | 0.315 | 0.254 | 0.322 | 0.785 | 0.084 |
| FluorideCarbonyl | GAT | Attention | scaffold | 1 | 200 | 0.695 | 0.846 | 0.546 | — | 0.275 | 0.457 | 0.798 | 0.045 | 0.540 | 0.303 | 0.451 | 0.785 | 0.070 |
| FluorideCarbonyl | GAT | Attention | scaffold | 2 | 200 | 0.825 | 0.888 | 0.505 | — | 0.261 | 0.425 | 0.798 | -0.141 | 0.365 | 0.083 | 0.242 | 0.784 | 0.106 |
| MUTAG | AttentiveFP | Attention | random | 0 | 58 | 0.741 | 0.929 | 0.352 | — | 0.333 | 0.472 | 0.936 | 0.823 | 0.897 | 0.017 | 0.091 | 0.768 | 0.207 |
| MUTAG | AttentiveFP | Attention | random | 1 | 58 | 0.810 | 0.874 | 0.344 | — | 0.333 | 0.491 | 0.938 | 0.318 | 0.621 | 0.109 | 0.453 | 0.768 | 0.061 |
| MUTAG | AttentiveFP | Attention | random | 2 | 58 | 0.828 | 0.901 | 0.341 | — | 0.333 | 0.465 | 0.931 | 0.424 | 0.793 | 0.187 | 0.554 | 0.769 | 0.111 |
| MUTAG | AttentiveFP | Attention | scaffold | 0 | 53 | 0.774 | 0.886 | 0.342 | — | 0.333 | 0.442 | 0.983 | 0.930 | 1.000 | 0.011 | 0.041 | 0.770 | 0.145 |
| MUTAG | AttentiveFP | Attention | scaffold | 1 | 53 | 0.774 | 0.890 | 0.333 | — | 0.333 | 0.458 | 0.984 | 0.322 | 0.113 | 0.027 | 0.153 | 0.764 | 0.069 |
| MUTAG | AttentiveFP | Attention | scaffold | 2 | 53 | 0.774 | 0.888 | 0.342 | — | 0.333 | 0.442 | 0.984 | 0.698 | 0.113 | -0.002 | 0.016 | 0.766 | 0.143 |
| MUTAG | GAT | Attention | random | 0 | 58 | 0.724 | 0.749 | 0.338 | — | 0.333 | 0.468 | 0.939 | 0.717 | 0.983 | 0.085 | 0.279 | 0.768 | 0.080 |
| MUTAG | GAT | Attention | random | 1 | 58 | 0.690 | 0.739 | 0.342 | — | 0.333 | 0.457 | 0.943 | -0.137 | 0.500 | 0.003 | 0.007 | 0.769 | 0.181 |
| MUTAG | GAT | Attention | random | 2 | 58 | 0.759 | 0.752 | 0.481 | — | 0.333 | 0.483 | 0.934 | 0.511 | 0.810 | 0.083 | 0.545 | 0.768 | 0.094 |
| MUTAG | GAT | Attention | scaffold | 0 | 53 | 0.774 | 0.915 | 0.342 | — | 0.333 | 0.439 | 0.984 | 0.882 | 1.000 | 0.022 | 0.083 | 0.771 | 0.238 |
| MUTAG | GAT | Attention | scaffold | 1 | 53 | 0.792 | 0.937 | 0.337 | — | 0.333 | 0.430 | 0.985 | 0.733 | 0.981 | 0.042 | 0.172 | 0.769 | 0.207 |
| MUTAG | GAT | Attention | scaffold | 2 | 53 | 0.830 | 0.947 | 0.331 | — | 0.333 | 0.418 | 0.985 | 0.543 | 0.906 | 0.052 | 0.385 | 0.768 | 0.133 |
| MolMotif | AttentiveFP | Attention | random | 0 | 200 | 0.980 | 1.000 | 0.451 | — | 0.295 | 0.338 | 0.802 | 0.589 | 0.555 | 0.026 | 0.527 | 0.773 | 0.009 |
| MolMotif | AttentiveFP | Attention | random | 1 | 200 | 0.985 | 0.991 | 0.443 | — | 0.291 | 0.340 | 0.803 | 0.384 | 0.380 | 0.079 | 0.434 | 0.775 | 0.013 |
| MolMotif | AttentiveFP | Attention | random | 2 | 200 | 0.965 | 0.998 | 0.496 | — | 0.289 | 0.411 | 0.823 | 0.340 | 0.395 | 0.090 | 0.529 | 0.775 | 0.015 |
| MolMotif | AttentiveFP | Attention | scaffold | 0 | 200 | 0.990 | 1.000 | 0.447 | — | 0.275 | 0.302 | 0.843 | 0.686 | 0.585 | 0.030 | 0.443 | 0.778 | 0.007 |
| MolMotif | AttentiveFP | Attention | scaffold | 1 | 200 | 0.990 | 1.000 | 0.410 | — | 0.268 | 0.310 | 0.833 | 0.736 | 0.605 | 0.214 | 0.448 | 0.777 | 0.009 |
| MolMotif | AttentiveFP | Attention | scaffold | 2 | 200 | 0.985 | 0.998 | 0.522 | — | 0.292 | 0.417 | 0.835 | 0.727 | 0.625 | 0.038 | 0.458 | 0.778 | 0.011 |
| MolMotif | GAT | Attention | random | 0 | 200 | 1.000 | 1.000 | 0.771 | — | 0.415 | 0.600 | 0.827 | 0.146 | 0.495 | 0.382 | 0.402 | 0.772 | 0.005 |
| MolMotif | GAT | Attention | random | 1 | 200 | 0.990 | 1.000 | 0.756 | — | 0.393 | 0.587 | 0.817 | 0.614 | 0.565 | 0.103 | 0.502 | 0.774 | 0.009 |
| MolMotif | GAT | Attention | random | 2 | 200 | 0.995 | 1.000 | 0.756 | — | 0.369 | 0.567 | 0.840 | 0.148 | 0.450 | 0.457 | 0.452 | 0.772 | 0.013 |
| MolMotif | GAT | Attention | scaffold | 0 | 200 | 0.950 | 0.999 | 0.796 | — | 0.429 | 0.605 | 0.858 | 0.148 | 0.495 | 0.453 | 0.453 | 0.775 | 0.025 |
| MolMotif | GAT | Attention | scaffold | 1 | 200 | 1.000 | 1.000 | 0.715 | — | 0.342 | 0.535 | 0.845 | 0.434 | 0.565 | 0.096 | 0.521 | 0.779 | 0.006 |
| MolMotif | GAT | Attention | scaffold | 2 | 200 | 1.000 | 1.000 | 0.749 | — | 0.368 | 0.569 | 0.857 | 0.212 | 0.545 | 0.529 | 0.530 | 0.777 | 0.003 |
| MolMotifHard | AttentiveFP | Attention | random | 0 | 200 | 0.935 | 0.991 | 0.465 | — | 0.400 | 0.477 | 0.764 | 0.193 | 0.415 | 0.085 | 0.401 | 0.759 | 0.051 |
| MolMotifHard | AttentiveFP | Attention | random | 1 | 200 | 0.990 | 0.991 | 0.456 | — | 0.390 | 0.473 | 0.745 | 0.401 | 0.490 | 0.260 | 0.410 | 0.765 | 0.016 |
| MolMotifHard | AttentiveFP | Attention | random | 2 | 200 | 0.970 | 0.981 | 0.473 | — | 0.380 | 0.474 | 0.734 | 0.126 | 0.450 | 0.129 | 0.312 | 0.765 | 0.011 |
| MolMotifHard | AttentiveFP | Attention | scaffold | 0 | 200 | 0.955 | 0.995 | 0.486 | — | 0.355 | 0.445 | 0.800 | 0.300 | 0.520 | 0.111 | 0.405 | 0.762 | 0.033 |
| MolMotifHard | AttentiveFP | Attention | scaffold | 1 | 200 | 0.980 | 0.995 | 0.432 | — | 0.337 | 0.418 | 0.801 | 0.432 | 0.585 | 0.115 | 0.338 | 0.766 | 0.014 |
| MolMotifHard | AttentiveFP | Attention | scaffold | 2 | 200 | 0.970 | 0.985 | 0.455 | — | 0.341 | 0.416 | 0.801 | 0.305 | 0.530 | 0.135 | 0.305 | 0.761 | 0.014 |
| MolMotifHard | GAT | Attention | random | 0 | 200 | 0.880 | 1.000 | 0.509 | — | 0.407 | 0.491 | 0.763 | -0.295 | 0.370 | 0.246 | 0.246 | 0.759 | 0.054 |
| MolMotifHard | GAT | Attention | random | 1 | 200 | 0.960 | 0.991 | 0.495 | — | 0.393 | 0.447 | 0.750 | -0.132 | 0.465 | 0.412 | 0.412 | 0.764 | 0.020 |
| MolMotifHard | GAT | Attention | random | 2 | 200 | 0.980 | 1.000 | 0.572 | — | 0.423 | 0.535 | 0.733 | -0.124 | 0.400 | 0.462 | 0.462 | 0.767 | 0.016 |
| MolMotifHard | GAT | Attention | scaffold | 0 | 200 | 0.995 | 1.000 | 0.564 | — | 0.400 | 0.500 | 0.805 | -0.206 | 0.320 | 0.249 | 0.439 | 0.763 | 0.008 |
| MolMotifHard | GAT | Attention | scaffold | 1 | 200 | 0.985 | 0.998 | 0.536 | — | 0.380 | 0.469 | 0.803 | -0.096 | 0.565 | 0.413 | 0.413 | 0.768 | 0.015 |
| MolMotifHard | GAT | Attention | scaffold | 2 | 200 | 0.905 | 1.000 | 0.494 | — | 0.347 | 0.408 | 0.809 | -0.267 | 0.465 | 0.292 | 0.292 | 0.764 | 0.047 |

### Metric legend
- **acc/auc**: classification test accuracy / ROC-AUC (AUC is the honest signal on imbalanced sets, where accuracy tracks the majority class). **gt_auroc_signed**: localisation ranked by the signed attribution rather than its magnitude. Not direction accuracy: the mask marks where a motif is, not whether it raises or lowers the prediction, so this can read 1.0 with every attribution negative. Blank where the method reports no direction.

**gt_auroc/gt_auprc**: attribution vs ground-truth motif mask (Tier-1 only; chance AUROC = 0.5; below 0.5 = *anti-aligned* with the motif).
- **rmse/mae/r2**: regression test-set error metrics (original units).
- **dir_agree/dir_chance**: weighted sign agreement between attribution and the signed per-atom target, and that cell's own chance baseline — the score earned by giving every atom the molecule's majority sign. Read the *difference*; `dir_agree` alone is not interpretable, and `dir_agree < dir_chance` means the attribution did worse than guessing the majority direction. **dir_rho**: Spearman correlation between the signed attribution and the signed target. Blank on every arm whose labels mark only where a rationale is, which is all of them bar one.
- **motif_top1**: fraction of attribution mass in the single top RDKit motif. **occ_spearman/occ_top1**: occlusion-vs-attribution faithfulness.
- **fid+/fid-**: Fidelity+ (predicted prob/value drop removing salient atoms; higher is better) / Fidelity- (removing non-salient; lower is better). **ece**: test-set expected calibration error (temperature-scaled).
