# RESULTS.md — validated numbers only

> Every number here is computed by code in this run and traceable to a
> logged artifact under `artifacts/`. No placeholders. See `LIMITATIONS.md`
> for caveats (notably: MUTAG ground truth is a chemically motivated
> nitro-motif *proxy*, not annotator labels).

## Classification audit matrix (dataset × backbone × attributor)

| dataset | backbone | attributor | split | seed | n_mol | acc | auc | gt_auroc | gt_auroc_signed | gt_topk | gt_auprc | motif_top1 | occ_spearman | occ_top1 | fid+ | fid- | sparsity | ece |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MUTAG | GINE | GNNExplainer | scaffold | 0 | 40 | 0.875 | 0.943 | 0.518 | — | 0.200 | 0.330 | 0.985 | 0.542 | 0.800 | 0.118 | 0.266 | 0.777 | 0.041 |
| MUTAG | GINE | GNNExplainer | scaffold | 1 | 40 | 0.775 | 0.929 | 0.582 | — | 0.300 | 0.398 | 0.985 | 0.067 | 0.150 | 0.201 | 0.231 | 0.777 | 0.120 |
| MUTAG | GINE | GNNExplainer | scaffold | 2 | 40 | 0.900 | 0.947 | 0.849 | — | 0.637 | 0.747 | 0.979 | 0.767 | 0.900 | 0.048 | 0.555 | 0.777 | 0.186 |
| MUTAG | GINE | GNNExplainer | scaffold | 3 | 40 | 0.850 | 0.941 | 0.510 | — | 0.217 | 0.315 | 0.985 | 0.117 | 0.325 | 0.038 | 0.145 | 0.777 | 0.053 |
| MUTAG | GINE | GraphMask | scaffold | 0 | 40 | 0.875 | 0.943 | 0.214 | — | 0.062 | 0.209 | 0.989 | 0.670 | 0.800 | 0.190 | 0.232 | 0.753 | 0.041 |
| MUTAG | GINE | GraphMask | scaffold | 1 | 40 | 0.775 | 0.929 | 0.268 | — | 0.175 | 0.294 | 0.989 | 0.127 | 0.150 | 0.279 | 0.262 | 0.747 | 0.120 |
| MUTAG | GINE | GraphMask | scaffold | 2 | 40 | 0.900 | 0.947 | 0.257 | — | 0.150 | 0.278 | 0.988 | 0.868 | 0.900 | 0.181 | 0.456 | 0.742 | 0.186 |
| MUTAG | GINE | GraphMask | scaffold | 3 | 40 | 0.850 | 0.941 | 0.254 | — | 0.125 | 0.256 | 0.988 | 0.363 | 0.325 | 0.138 | 0.068 | 0.747 | 0.053 |
| MUTAG | GINE | GuidedBackprop | scaffold | 0 | 40 | 0.875 | 0.943 | 0.300 | 0.414 | 0.125 | 0.257 | 0.977 | 0.742 | 0.800 | 0.227 | 0.215 | 0.775 | 0.041 |
| MUTAG | GINE | GuidedBackprop | scaffold | 1 | 40 | 0.775 | 0.929 | 0.064 | 0.053 | 0.000 | 0.128 | 0.992 | 0.287 | 0.150 | 0.302 | 0.239 | 0.775 | 0.120 |
| MUTAG | GINE | GuidedBackprop | scaffold | 2 | 40 | 0.900 | 0.947 | 0.068 | 0.243 | 0.025 | 0.143 | 0.998 | 0.835 | 0.900 | 0.201 | 0.443 | 0.773 | 0.186 |
| MUTAG | GINE | GuidedBackprop | scaffold | 3 | 40 | 0.850 | 0.941 | 0.066 | 0.879 | 0.004 | 0.129 | 0.991 | 0.427 | 0.325 | 0.149 | 0.062 | 0.776 | 0.053 |
| MUTAG | GINE | InputXGradient | scaffold | 0 | 40 | 0.875 | 0.943 | 0.518 | 0.486 | 0.129 | 0.287 | 0.978 | 0.725 | 0.800 | 0.216 | 0.231 | 0.775 | 0.041 |
| MUTAG | GINE | InputXGradient | scaffold | 1 | 40 | 0.775 | 0.929 | 0.046 | 0.334 | 0.000 | 0.127 | 0.992 | 0.185 | 0.150 | 0.290 | 0.238 | 0.775 | 0.120 |
| MUTAG | GINE | InputXGradient | scaffold | 2 | 40 | 0.900 | 0.947 | 0.008 | 0.103 | 0.000 | 0.123 | 0.999 | 0.835 | 0.900 | 0.210 | 0.440 | 0.775 | 0.186 |
| MUTAG | GINE | InputXGradient | scaffold | 3 | 40 | 0.850 | 0.941 | 0.207 | 0.652 | 0.042 | 0.163 | 0.983 | 0.261 | 0.325 | 0.079 | 0.111 | 0.776 | 0.053 |
| MUTAG | GINE | IntegratedGradients | scaffold | 0 | 40 | 0.875 | 0.943 | 0.873 | 0.701 | 0.642 | 0.704 | 0.971 | 0.686 | 0.800 | 0.148 | 0.263 | 0.775 | 0.041 |
| MUTAG | GINE | IntegratedGradients | scaffold | 1 | 40 | 0.775 | 0.929 | 0.390 | 0.235 | 0.058 | 0.222 | 0.983 | 0.208 | 0.125 | 0.295 | 0.239 | 0.776 | 0.120 |
| MUTAG | GINE | IntegratedGradients | scaffold | 2 | 40 | 0.900 | 0.947 | 0.278 | 0.238 | 0.042 | 0.190 | 0.987 | 0.880 | 0.900 | 0.208 | 0.449 | 0.776 | 0.186 |
| MUTAG | GINE | IntegratedGradients | scaffold | 3 | 40 | 0.850 | 0.941 | 0.508 | 0.670 | 0.217 | 0.348 | 0.974 | 0.235 | 0.325 | 0.070 | 0.109 | 0.775 | 0.053 |
| MUTAG | GINE | Saliency | scaffold | 0 | 40 | 0.875 | 0.943 | 0.181 | — | 0.017 | 0.155 | 0.985 | 0.761 | 0.800 | 0.225 | 0.215 | 0.777 | 0.041 |
| MUTAG | GINE | Saliency | scaffold | 1 | 40 | 0.775 | 0.929 | 0.034 | — | 0.000 | 0.125 | 0.991 | 0.185 | 0.150 | 0.293 | 0.238 | 0.776 | 0.120 |
| MUTAG | GINE | Saliency | scaffold | 2 | 40 | 0.900 | 0.947 | 0.020 | — | 0.000 | 0.124 | 0.997 | 0.795 | 0.900 | 0.173 | 0.442 | 0.772 | 0.186 |
| MUTAG | GINE | Saliency | scaffold | 3 | 40 | 0.850 | 0.941 | 0.054 | — | 0.000 | 0.126 | 0.992 | 0.406 | 0.325 | 0.134 | 0.071 | 0.777 | 0.053 |
| MUTAG | GPS | GNNExplainer | scaffold | 0 | 40 | 0.850 | 0.939 | 0.445 | — | 0.179 | 0.274 | 0.986 | 0.528 | 0.100 | 0.050 | 0.078 | 0.777 | 0.192 |
| MUTAG | GPS | GNNExplainer | scaffold | 1 | 40 | 0.850 | 0.947 | 0.020 | — | 0.000 | 0.122 | 0.992 | 0.837 | 1.000 | 0.084 | 0.272 | 0.777 | 0.275 |
| MUTAG | GPS | GNNExplainer | scaffold | 2 | 40 | 0.925 | 0.937 | 0.509 | — | 0.208 | 0.323 | 0.985 | 0.703 | 0.925 | 0.039 | 0.085 | 0.777 | 0.280 |
| MUTAG | GPS | GNNExplainer | scaffold | 3 | 40 | 0.850 | 0.949 | 0.288 | — | 0.050 | 0.189 | 0.986 | 0.860 | 1.000 | 0.038 | 0.141 | 0.777 | 0.192 |
| MUTAG | GPS | GraphMask | scaffold | 0 | 40 | 0.850 | 0.939 | 0.140 | — | 0.029 | 0.174 | 0.990 | 0.619 | 0.100 | 0.065 | 0.075 | 0.742 | 0.192 |
| MUTAG | GPS | GraphMask | scaffold | 1 | 40 | 0.850 | 0.947 | 0.062 | — | 0.004 | 0.146 | 0.992 | 0.756 | 1.000 | 0.095 | 0.257 | 0.745 | 0.275 |
| MUTAG | GPS | GraphMask | scaffold | 2 | 40 | 0.925 | 0.937 | 0.195 | — | 0.021 | 0.174 | 0.989 | 0.767 | 0.925 | 0.051 | 0.077 | 0.750 | 0.280 |
| MUTAG | GPS | GraphMask | scaffold | 3 | 40 | 0.850 | 0.949 | 0.172 | — | 0.004 | 0.162 | 0.989 | 0.952 | 1.000 | 0.045 | 0.131 | 0.755 | 0.192 |
| MUTAG | GPS | GuidedBackprop | scaffold | 0 | 40 | 0.850 | 0.939 | 0.106 | 0.271 | 0.075 | 0.170 | 0.990 | 0.656 | 0.100 | 0.063 | 0.077 | 0.774 | 0.192 |
| MUTAG | GPS | GuidedBackprop | scaffold | 1 | 40 | 0.850 | 0.947 | 0.183 | 0.020 | 0.067 | 0.196 | 0.986 | 0.703 | 1.000 | 0.078 | 0.281 | 0.775 | 0.275 |
| MUTAG | GPS | GuidedBackprop | scaffold | 2 | 40 | 0.925 | 0.937 | 0.100 | 0.071 | 0.050 | 0.169 | 0.990 | 0.732 | 0.925 | 0.050 | 0.079 | 0.770 | 0.280 |
| MUTAG | GPS | GuidedBackprop | scaffold | 3 | 40 | 0.850 | 0.949 | 0.152 | 0.847 | 0.050 | 0.192 | 0.986 | 0.873 | 1.000 | 0.036 | 0.149 | 0.777 | 0.192 |
| MUTAG | GPS | InputXGradient | scaffold | 0 | 40 | 0.850 | 0.939 | 0.062 | 0.034 | 0.033 | 0.139 | 0.997 | 0.624 | 0.100 | 0.064 | 0.077 | 0.773 | 0.192 |
| MUTAG | GPS | InputXGradient | scaffold | 1 | 40 | 0.850 | 0.947 | 0.051 | 0.075 | 0.000 | 0.131 | 0.996 | 0.710 | 1.000 | 0.088 | 0.270 | 0.770 | 0.275 |
| MUTAG | GPS | InputXGradient | scaffold | 2 | 40 | 0.925 | 0.937 | 0.088 | 0.107 | 0.037 | 0.161 | 0.991 | 0.710 | 0.925 | 0.047 | 0.081 | 0.774 | 0.280 |
| MUTAG | GPS | InputXGradient | scaffold | 3 | 40 | 0.850 | 0.949 | 0.036 | 0.040 | 0.000 | 0.128 | 0.994 | 0.890 | 1.000 | 0.042 | 0.137 | 0.776 | 0.192 |
| MUTAG | GPS | IntegratedGradients | scaffold | 0 | 40 | 0.850 | 0.939 | 0.053 | 0.009 | 0.017 | 0.142 | 0.989 | 0.664 | 0.100 | 0.064 | 0.076 | 0.775 | 0.192 |
| MUTAG | GPS | IntegratedGradients | scaffold | 1 | 40 | 0.850 | 0.947 | 0.038 | 0.038 | 0.000 | 0.127 | 0.992 | 0.762 | 1.000 | 0.086 | 0.271 | 0.774 | 0.275 |
| MUTAG | GPS | IntegratedGradients | scaffold | 2 | 40 | 0.925 | 0.937 | 0.040 | 0.082 | 0.000 | 0.127 | 0.991 | 0.757 | 0.925 | 0.049 | 0.079 | 0.770 | 0.280 |
| MUTAG | GPS | IntegratedGradients | scaffold | 3 | 40 | 0.850 | 0.949 | 0.025 | 0.025 | 0.000 | 0.125 | 0.993 | 0.918 | 1.000 | 0.042 | 0.136 | 0.773 | 0.192 |
| MUTAG | GPS | Saliency | scaffold | 0 | 40 | 0.850 | 0.939 | 0.155 | — | 0.100 | 0.209 | 0.987 | 0.643 | 0.100 | 0.063 | 0.078 | 0.771 | 0.192 |
| MUTAG | GPS | Saliency | scaffold | 1 | 40 | 0.850 | 0.947 | 0.192 | — | 0.067 | 0.181 | 0.986 | 0.717 | 1.000 | 0.079 | 0.279 | 0.775 | 0.275 |
| MUTAG | GPS | Saliency | scaffold | 2 | 40 | 0.925 | 0.937 | 0.118 | — | 0.042 | 0.169 | 0.988 | 0.686 | 0.925 | 0.046 | 0.082 | 0.772 | 0.280 |
| MUTAG | GPS | Saliency | scaffold | 3 | 40 | 0.850 | 0.949 | 0.120 | — | 0.050 | 0.153 | 0.987 | 0.876 | 1.000 | 0.035 | 0.149 | 0.777 | 0.192 |

### Metric legend
- **acc/auc**: classification test accuracy / ROC-AUC (AUC is the honest signal on imbalanced sets, where accuracy tracks the majority class). **gt_auroc_signed**: localisation ranked by the signed attribution rather than its magnitude. Not direction accuracy: the mask marks where a motif is, not whether it raises or lowers the prediction, so this can read 1.0 with every attribution negative. Blank where the method reports no direction.

**gt_auroc/gt_auprc**: attribution vs ground-truth motif mask (Tier-1 only; chance AUROC = 0.5; below 0.5 = *anti-aligned* with the motif).
- **rmse/mae/r2**: regression test-set error metrics (original units).
- **dir_agree/dir_chance**: weighted sign agreement between attribution and the signed per-atom target, and that cell's own chance baseline — the score earned by giving every atom the molecule's majority sign. Read the *difference*; `dir_agree` alone is not interpretable, and `dir_agree < dir_chance` means the attribution did worse than guessing the majority direction. **dir_rho**: Spearman correlation between the signed attribution and the signed target. Blank on every arm whose labels mark only where a rationale is, which is all of them bar one.
- **motif_top1**: fraction of attribution mass in the single top RDKit motif. **occ_spearman/occ_top1**: occlusion-vs-attribution faithfulness.
- **fid+/fid-**: Fidelity+ (predicted prob/value drop removing salient atoms; higher is better) / Fidelity- (removing non-salient; lower is better). **ece**: test-set expected calibration error (temperature-scaled).
