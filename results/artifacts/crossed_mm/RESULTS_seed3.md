# RESULTS.md — validated numbers only

> Every number here is computed by code in this run and traceable to a
> logged artifact under `artifacts/`. No placeholders. See `LIMITATIONS.md`
> for caveats (notably: MUTAG ground truth is a chemically motivated
> nitro-motif *proxy*, not annotator labels).

## Classification audit matrix (dataset × backbone × attributor)

| dataset | backbone | attributor | split | seed | n_mol | acc | auc | gt_auroc | gt_auroc_signed | gt_topk | gt_auprc | motif_top1 | occ_spearman | occ_top1 | fid+ | fid- | sparsity | ece |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MolMotif | GINE | GNNExplainer | scaffold | 0 | 40 | 1.000 | 1.000 | 0.691 | — | 0.366 | 0.438 | 0.875 | -0.156 | 0.275 | 0.281 | 0.430 | 0.775 | 0.000 |
| MolMotif | GINE | GNNExplainer | scaffold | 1 | 40 | 1.000 | 1.000 | 0.615 | — | 0.318 | 0.383 | 0.877 | -0.006 | 0.500 | 0.357 | 0.475 | 0.775 | 0.000 |
| MolMotif | GINE | GNNExplainer | scaffold | 2 | 40 | 1.000 | 1.000 | 0.633 | — | 0.306 | 0.390 | 0.879 | 0.004 | 0.500 | 0.436 | 0.463 | 0.775 | 0.003 |
| MolMotif | GINE | GNNExplainer | scaffold | 3 | 40 | 1.000 | 1.000 | 0.616 | — | 0.318 | 0.384 | 0.873 | 0.042 | 0.500 | 0.345 | 0.482 | 0.775 | 0.000 |
| MolMotif | GINE | GraphMask | scaffold | 0 | 40 | 1.000 | 1.000 | 0.507 | — | 0.232 | 0.321 | 0.891 | -0.175 | 0.275 | 0.084 | 0.300 | 0.766 | 0.000 |
| MolMotif | GINE | GraphMask | scaffold | 1 | 40 | 1.000 | 1.000 | 0.496 | — | 0.179 | 0.257 | 0.889 | -0.065 | 0.500 | 0.334 | 0.475 | 0.768 | 0.000 |
| MolMotif | GINE | GraphMask | scaffold | 2 | 40 | 1.000 | 1.000 | 0.498 | — | 0.138 | 0.263 | 0.889 | -0.039 | 0.500 | 0.439 | 0.463 | 0.766 | 0.003 |
| MolMotif | GINE | GraphMask | scaffold | 3 | 40 | 1.000 | 1.000 | 0.495 | — | 0.238 | 0.285 | 0.889 | 0.034 | 0.500 | 0.368 | 0.481 | 0.767 | 0.000 |
| MolMotif | GINE | GuidedBackprop | scaffold | 0 | 40 | 1.000 | 1.000 | 0.989 | 0.420 | 0.880 | 0.961 | 0.874 | -0.202 | 0.275 | 0.104 | 0.288 | 0.770 | 0.000 |
| MolMotif | GINE | GuidedBackprop | scaffold | 1 | 40 | 1.000 | 1.000 | 0.999 | 0.782 | 0.988 | 0.997 | 0.878 | -0.008 | 0.500 | 0.406 | 0.475 | 0.764 | 0.000 |
| MolMotif | GINE | GuidedBackprop | scaffold | 2 | 40 | 1.000 | 1.000 | 0.998 | 0.104 | 0.993 | 0.997 | 0.874 | 0.044 | 0.500 | 0.415 | 0.463 | 0.769 | 0.003 |
| MolMotif | GINE | GuidedBackprop | scaffold | 3 | 40 | 1.000 | 1.000 | 0.999 | 0.088 | 0.988 | 0.993 | 0.850 | -0.043 | 0.425 | 0.379 | 0.481 | 0.763 | 0.000 |
| MolMotif | GINE | InputXGradient | scaffold | 0 | 40 | 1.000 | 1.000 | 0.995 | 0.258 | 0.938 | 0.979 | 0.830 | -0.359 | 0.250 | 0.045 | 0.334 | 0.768 | 0.000 |
| MolMotif | GINE | InputXGradient | scaffold | 1 | 40 | 1.000 | 1.000 | 0.999 | 0.214 | 0.988 | 0.997 | 0.903 | -0.044 | 0.500 | 0.354 | 0.475 | 0.767 | 0.000 |
| MolMotif | GINE | InputXGradient | scaffold | 2 | 40 | 1.000 | 1.000 | 0.997 | 0.245 | 0.980 | 0.993 | 0.850 | -0.019 | 0.500 | 0.437 | 0.463 | 0.763 | 0.003 |
| MolMotif | GINE | InputXGradient | scaffold | 3 | 40 | 1.000 | 1.000 | 0.999 | 0.258 | 0.988 | 0.997 | 0.861 | -0.091 | 0.475 | 0.394 | 0.482 | 0.766 | 0.000 |
| MolMotif | GINE | IntegratedGradients | scaffold | 0 | 40 | 1.000 | 1.000 | 0.982 | 0.277 | 0.843 | 0.942 | 0.870 | -0.175 | 0.275 | 0.286 | 0.218 | 0.765 | 0.000 |
| MolMotif | GINE | IntegratedGradients | scaffold | 1 | 40 | 1.000 | 1.000 | 0.642 | 0.306 | 0.382 | 0.418 | 0.892 | -0.038 | 0.500 | 0.404 | 0.475 | 0.768 | 0.000 |
| MolMotif | GINE | IntegratedGradients | scaffold | 2 | 40 | 1.000 | 1.000 | 0.815 | 0.355 | 0.410 | 0.580 | 0.919 | 0.014 | 0.500 | 0.439 | 0.440 | 0.774 | 0.003 |
| MolMotif | GINE | IntegratedGradients | scaffold | 3 | 40 | 1.000 | 1.000 | 0.767 | 0.520 | 0.405 | 0.531 | 0.906 | 0.026 | 0.500 | 0.409 | 0.482 | 0.767 | 0.000 |
| MolMotif | GINE | Saliency | scaffold | 0 | 40 | 1.000 | 1.000 | 0.996 | — | 0.950 | 0.981 | 0.811 | -0.376 | 0.200 | -0.003 | 0.310 | 0.769 | 0.000 |
| MolMotif | GINE | Saliency | scaffold | 1 | 40 | 1.000 | 1.000 | 1.000 | — | 1.000 | 1.000 | 0.892 | -0.035 | 0.500 | 0.357 | 0.475 | 0.769 | 0.000 |
| MolMotif | GINE | Saliency | scaffold | 2 | 40 | 1.000 | 1.000 | 0.993 | — | 0.943 | 0.979 | 0.849 | -0.004 | 0.500 | 0.434 | 0.463 | 0.763 | 0.003 |
| MolMotif | GINE | Saliency | scaffold | 3 | 40 | 1.000 | 1.000 | 0.998 | — | 0.975 | 0.995 | 0.847 | -0.087 | 0.475 | 0.389 | 0.482 | 0.764 | 0.000 |
| MolMotif | GPS | GNNExplainer | scaffold | 0 | 40 | 0.875 | 0.984 | 0.675 | — | 0.312 | 0.414 | 0.860 | 0.451 | 0.375 | 0.210 | 0.245 | 0.775 | 0.029 |
| MolMotif | GPS | GNNExplainer | scaffold | 1 | 40 | 0.950 | 0.992 | 0.708 | — | 0.343 | 0.439 | 0.867 | 0.292 | 0.475 | 0.128 | 0.296 | 0.775 | 0.026 |
| MolMotif | GPS | GNNExplainer | scaffold | 2 | 40 | 0.975 | 0.983 | 0.644 | — | 0.325 | 0.404 | 0.870 | 0.196 | 0.425 | 0.092 | 0.308 | 0.775 | 0.047 |
| MolMotif | GPS | GNNExplainer | scaffold | 3 | 40 | 0.950 | 0.983 | 0.661 | — | 0.314 | 0.407 | 0.871 | 0.443 | 0.400 | 0.109 | 0.350 | 0.775 | 0.040 |
| MolMotif | GPS | GraphMask | scaffold | 0 | 40 | 0.875 | 0.984 | 0.397 | — | 0.080 | 0.212 | 0.893 | 0.374 | 0.375 | 0.149 | 0.271 | 0.768 | 0.029 |
| MolMotif | GPS | GraphMask | scaffold | 1 | 40 | 0.950 | 0.992 | 0.422 | — | 0.151 | 0.230 | 0.890 | 0.280 | 0.475 | 0.149 | 0.383 | 0.769 | 0.026 |
| MolMotif | GPS | GraphMask | scaffold | 2 | 40 | 0.975 | 0.983 | 0.388 | — | 0.134 | 0.225 | 0.888 | 0.138 | 0.425 | 0.060 | 0.223 | 0.767 | 0.047 |
| MolMotif | GPS | GraphMask | scaffold | 3 | 40 | 0.950 | 0.983 | 0.359 | — | 0.059 | 0.195 | 0.887 | 0.335 | 0.400 | 0.078 | 0.377 | 0.769 | 0.040 |
| MolMotif | GPS | GuidedBackprop | scaffold | 0 | 40 | 0.875 | 0.984 | 0.686 | 0.173 | 0.385 | 0.522 | 0.716 | 0.469 | 0.650 | 0.411 | 0.263 | 0.770 | 0.029 |
| MolMotif | GPS | GuidedBackprop | scaffold | 1 | 40 | 0.950 | 0.992 | 0.621 | 0.262 | 0.407 | 0.493 | 0.698 | 0.321 | 0.675 | 0.433 | 0.282 | 0.770 | 0.026 |
| MolMotif | GPS | GuidedBackprop | scaffold | 2 | 40 | 0.975 | 0.983 | 0.840 | 0.172 | 0.465 | 0.644 | 0.750 | 0.315 | 0.775 | 0.343 | 0.242 | 0.774 | 0.047 |
| MolMotif | GPS | GuidedBackprop | scaffold | 3 | 40 | 0.950 | 0.983 | 0.835 | 0.328 | 0.515 | 0.633 | 0.704 | 0.481 | 0.725 | 0.404 | 0.172 | 0.773 | 0.040 |
| MolMotif | GPS | InputXGradient | scaffold | 0 | 40 | 0.875 | 0.984 | 0.714 | 0.510 | 0.385 | 0.534 | 0.705 | 0.423 | 0.650 | 0.455 | 0.260 | 0.771 | 0.029 |
| MolMotif | GPS | InputXGradient | scaffold | 1 | 40 | 0.950 | 0.992 | 0.620 | 0.658 | 0.348 | 0.483 | 0.707 | 0.270 | 0.550 | 0.433 | 0.274 | 0.772 | 0.026 |
| MolMotif | GPS | InputXGradient | scaffold | 2 | 40 | 0.975 | 0.983 | 0.830 | 0.410 | 0.477 | 0.626 | 0.734 | 0.305 | 0.775 | 0.344 | 0.224 | 0.772 | 0.047 |
| MolMotif | GPS | InputXGradient | scaffold | 3 | 40 | 0.950 | 0.983 | 0.817 | 0.433 | 0.494 | 0.649 | 0.698 | 0.475 | 0.750 | 0.363 | 0.154 | 0.771 | 0.040 |
| MolMotif | GPS | IntegratedGradients | scaffold | 0 | 40 | 0.875 | 0.984 | 0.608 | 0.697 | 0.330 | 0.470 | 0.675 | 0.309 | 0.600 | 0.283 | 0.277 | 0.768 | 0.029 |
| MolMotif | GPS | IntegratedGradients | scaffold | 1 | 40 | 0.950 | 0.992 | 0.624 | 0.700 | 0.330 | 0.471 | 0.714 | 0.255 | 0.575 | 0.431 | 0.277 | 0.770 | 0.026 |
| MolMotif | GPS | IntegratedGradients | scaffold | 2 | 40 | 0.975 | 0.983 | 0.727 | 0.667 | 0.380 | 0.535 | 0.697 | 0.208 | 0.600 | 0.254 | 0.262 | 0.763 | 0.047 |
| MolMotif | GPS | IntegratedGradients | scaffold | 3 | 40 | 0.950 | 0.983 | 0.758 | 0.631 | 0.449 | 0.574 | 0.694 | 0.409 | 0.750 | 0.358 | 0.175 | 0.766 | 0.040 |
| MolMotif | GPS | Saliency | scaffold | 0 | 40 | 0.875 | 0.984 | 0.681 | — | 0.385 | 0.510 | 0.716 | 0.445 | 0.675 | 0.431 | 0.263 | 0.772 | 0.029 |
| MolMotif | GPS | Saliency | scaffold | 1 | 40 | 0.950 | 0.992 | 0.626 | — | 0.407 | 0.495 | 0.698 | 0.295 | 0.675 | 0.448 | 0.298 | 0.775 | 0.026 |
| MolMotif | GPS | Saliency | scaffold | 2 | 40 | 0.975 | 0.983 | 0.820 | — | 0.452 | 0.612 | 0.746 | 0.308 | 0.775 | 0.336 | 0.243 | 0.775 | 0.047 |
| MolMotif | GPS | Saliency | scaffold | 3 | 40 | 0.950 | 0.983 | 0.841 | — | 0.515 | 0.667 | 0.705 | 0.461 | 0.750 | 0.388 | 0.172 | 0.771 | 0.040 |

### Metric legend
- **acc/auc**: classification test accuracy / ROC-AUC (AUC is the honest signal on imbalanced sets, where accuracy tracks the majority class). **gt_auroc_signed**: localisation ranked by the signed attribution rather than its magnitude. Not direction accuracy: the mask marks where a motif is, not whether it raises or lowers the prediction, so this can read 1.0 with every attribution negative. Blank where the method reports no direction.

**gt_auroc/gt_auprc**: attribution vs ground-truth motif mask (Tier-1 only; chance AUROC = 0.5; below 0.5 = *anti-aligned* with the motif).
- **rmse/mae/r2**: regression test-set error metrics (original units).
- **dir_agree/dir_chance**: weighted sign agreement between attribution and the signed per-atom target, and that cell's own chance baseline — the score earned by giving every atom the molecule's majority sign. Read the *difference*; `dir_agree` alone is not interpretable, and `dir_agree < dir_chance` means the attribution did worse than guessing the majority direction. **dir_rho**: Spearman correlation between the signed attribution and the signed target. Blank on every arm whose labels mark only where a rationale is, which is all of them bar one.
- **motif_top1**: fraction of attribution mass in the single top RDKit motif. **occ_spearman/occ_top1**: occlusion-vs-attribution faithfulness.
- **fid+/fid-**: Fidelity+ (predicted prob/value drop removing salient atoms; higher is better) / Fidelity- (removing non-salient; lower is better). **ece**: test-set expected calibration error (temperature-scaled).
