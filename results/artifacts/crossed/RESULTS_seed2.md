# RESULTS.md — validated numbers only

> Every number here is computed by code in this run and traceable to a
> logged artifact under `artifacts/`. No placeholders. See `LIMITATIONS.md`
> for caveats (notably: MUTAG ground truth is a chemically motivated
> nitro-motif *proxy*, not annotator labels).

## Classification audit matrix (dataset × backbone × attributor)

| dataset | backbone | attributor | split | seed | n_mol | acc | auc | gt_auroc | gt_auroc_signed | gt_topk | gt_auprc | motif_top1 | occ_spearman | occ_top1 | fid+ | fid- | sparsity | ece |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MUTAG | GINE | GNNExplainer | scaffold | 2 | 40 | 0.900 | 0.947 | 0.849 | — | 0.637 | 0.747 | 0.979 | 0.767 | 0.900 | 0.048 | 0.555 | 0.777 | 0.186 |
| MUTAG | GINE | GraphMask | scaffold | 2 | 40 | 0.900 | 0.947 | 0.257 | — | 0.150 | 0.278 | 0.988 | 0.868 | 0.900 | 0.181 | 0.456 | 0.742 | 0.186 |
| MUTAG | GINE | GuidedBackprop | scaffold | 2 | 40 | 0.900 | 0.947 | 0.068 | 0.243 | 0.025 | 0.143 | 0.998 | 0.835 | 0.900 | 0.201 | 0.443 | 0.773 | 0.186 |
| MUTAG | GINE | InputXGradient | scaffold | 2 | 40 | 0.900 | 0.947 | 0.008 | 0.103 | 0.000 | 0.123 | 0.999 | 0.835 | 0.900 | 0.210 | 0.440 | 0.775 | 0.186 |
| MUTAG | GINE | IntegratedGradients | scaffold | 2 | 40 | 0.900 | 0.947 | 0.278 | 0.238 | 0.042 | 0.190 | 0.987 | 0.880 | 0.900 | 0.208 | 0.449 | 0.776 | 0.186 |
| MUTAG | GINE | Saliency | scaffold | 2 | 40 | 0.900 | 0.947 | 0.020 | — | 0.000 | 0.124 | 0.997 | 0.795 | 0.900 | 0.173 | 0.442 | 0.772 | 0.186 |
| MUTAG | GPS | GNNExplainer | scaffold | 2 | 40 | 0.925 | 0.937 | 0.509 | — | 0.208 | 0.323 | 0.985 | 0.703 | 0.925 | 0.039 | 0.085 | 0.777 | 0.280 |
| MUTAG | GPS | GraphMask | scaffold | 2 | 40 | 0.925 | 0.937 | 0.195 | — | 0.021 | 0.174 | 0.989 | 0.767 | 0.925 | 0.051 | 0.077 | 0.750 | 0.280 |
| MUTAG | GPS | GuidedBackprop | scaffold | 2 | 40 | 0.925 | 0.937 | 0.100 | 0.071 | 0.050 | 0.169 | 0.990 | 0.732 | 0.925 | 0.050 | 0.079 | 0.770 | 0.280 |
| MUTAG | GPS | InputXGradient | scaffold | 2 | 40 | 0.925 | 0.937 | 0.088 | 0.107 | 0.037 | 0.161 | 0.991 | 0.710 | 0.925 | 0.047 | 0.081 | 0.774 | 0.280 |
| MUTAG | GPS | IntegratedGradients | scaffold | 2 | 40 | 0.925 | 0.937 | 0.040 | 0.082 | 0.000 | 0.127 | 0.991 | 0.757 | 0.925 | 0.049 | 0.079 | 0.770 | 0.280 |
| MUTAG | GPS | Saliency | scaffold | 2 | 40 | 0.925 | 0.937 | 0.118 | — | 0.042 | 0.169 | 0.988 | 0.686 | 0.925 | 0.046 | 0.082 | 0.772 | 0.280 |

### Metric legend
- **acc/auc**: classification test accuracy / ROC-AUC (AUC is the honest signal on imbalanced sets, where accuracy tracks the majority class). **gt_auroc_signed**: localisation ranked by the signed attribution rather than its magnitude. Not direction accuracy: the mask marks where a motif is, not whether it raises or lowers the prediction, so this can read 1.0 with every attribution negative. Blank where the method reports no direction.

**gt_auroc/gt_auprc**: attribution vs ground-truth motif mask (Tier-1 only; chance AUROC = 0.5; below 0.5 = *anti-aligned* with the motif).
- **rmse/mae/r2**: regression test-set error metrics (original units).
- **dir_agree/dir_chance**: weighted sign agreement between attribution and the signed per-atom target, and that cell's own chance baseline — the score earned by giving every atom the molecule's majority sign. Read the *difference*; `dir_agree` alone is not interpretable, and `dir_agree < dir_chance` means the attribution did worse than guessing the majority direction. **dir_rho**: Spearman correlation between the signed attribution and the signed target. Blank on every arm whose labels mark only where a rationale is, which is all of them bar one.
- **motif_top1**: fraction of attribution mass in the single top RDKit motif. **occ_spearman/occ_top1**: occlusion-vs-attribution faithfulness.
- **fid+/fid-**: Fidelity+ (predicted prob/value drop removing salient atoms; higher is better) / Fidelity- (removing non-salient; lower is better). **ece**: test-set expected calibration error (temperature-scaled).
