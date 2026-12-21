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
| CrippenLogP | AttentiveFP | GNNExplainer | random | 0 | 180 | 1.495 | 0.805 | 0.593 | 0.783 | 0.518 | 0.539 | 0.278 | 0.122 | 0.779 | — | — | — |
| CrippenLogP | AttentiveFP | GNNExplainer | random | 1 | 180 | 0.906 | 0.587 | 0.838 | 0.803 | 0.521 | 0.506 | 0.267 | -0.071 | 0.779 | — | — | — |
| CrippenLogP | AttentiveFP | GNNExplainer | random | 2 | 180 | 1.117 | 0.700 | 0.757 | 0.811 | 0.553 | 0.528 | 0.297 | 0.197 | 0.781 | — | — | — |
| CrippenLogP | AttentiveFP | GNNExplainer | scaffold | 0 | 180 | 1.423 | 0.890 | 0.661 | 0.839 | 0.566 | 0.511 | 0.389 | -0.115 | 0.778 | — | — | — |
| CrippenLogP | AttentiveFP | GNNExplainer | scaffold | 1 | 180 | 1.728 | 1.183 | 0.500 | 0.838 | 0.477 | 0.583 | 0.213 | -0.223 | 0.778 | — | — | — |
| CrippenLogP | AttentiveFP | GNNExplainer | scaffold | 2 | 180 | 1.340 | 0.903 | 0.699 | 0.837 | 0.425 | 0.494 | 0.312 | -0.224 | 0.778 | — | — | — |
| CrippenLogP | AttentiveFP | GuidedBackprop | random | 0 | 180 | 1.495 | 0.805 | 0.593 | 0.772 | 0.435 | 0.522 | -0.167 | 0.443 | 0.775 | 0.716 | 0.710 | 0.123 |
| CrippenLogP | AttentiveFP | GuidedBackprop | random | 1 | 180 | 0.906 | 0.587 | 0.838 | 0.756 | 0.259 | 0.456 | -0.004 | 0.281 | 0.777 | 0.485 | 0.707 | -0.013 |
| CrippenLogP | AttentiveFP | GuidedBackprop | random | 2 | 180 | 1.117 | 0.700 | 0.757 | 0.773 | 0.295 | 0.494 | -0.193 | 0.721 | 0.780 | 0.656 | 0.719 | -0.102 |
| CrippenLogP | AttentiveFP | GuidedBackprop | scaffold | 0 | 180 | 1.423 | 0.890 | 0.661 | 0.846 | 0.423 | 0.500 | -0.158 | 0.351 | 0.766 | 0.684 | 0.717 | 0.062 |
| CrippenLogP | AttentiveFP | GuidedBackprop | scaffold | 1 | 180 | 1.728 | 1.183 | 0.500 | 0.812 | 0.257 | 0.589 | -0.138 | 0.021 | 0.774 | 0.520 | 0.717 | -0.344 |
| CrippenLogP | AttentiveFP | GuidedBackprop | scaffold | 2 | 180 | 1.340 | 0.903 | 0.699 | 0.829 | 0.275 | 0.494 | -0.244 | 0.307 | 0.770 | 0.645 | 0.717 | 0.104 |
| CrippenLogP | AttentiveFP | InputXGradient | random | 0 | 180 | 1.495 | 0.805 | 0.593 | 0.786 | 0.483 | 0.528 | 0.003 | 0.300 | 0.774 | 0.869 | 0.710 | 0.671 |
| CrippenLogP | AttentiveFP | InputXGradient | random | 1 | 180 | 0.906 | 0.587 | 0.838 | 0.764 | 0.268 | 0.467 | 0.024 | 0.218 | 0.774 | 0.888 | 0.707 | 0.630 |
| CrippenLogP | AttentiveFP | InputXGradient | random | 2 | 180 | 1.117 | 0.700 | 0.757 | 0.778 | 0.299 | 0.506 | -0.164 | 0.695 | 0.781 | 0.900 | 0.719 | 0.697 |
| CrippenLogP | AttentiveFP | InputXGradient | scaffold | 0 | 180 | 1.423 | 0.890 | 0.661 | 0.846 | 0.473 | 0.511 | -0.114 | 0.338 | 0.763 | 0.818 | 0.717 | 0.618 |
| CrippenLogP | AttentiveFP | InputXGradient | scaffold | 1 | 180 | 1.728 | 1.183 | 0.500 | 0.809 | 0.238 | 0.589 | -0.011 | -0.058 | 0.770 | 0.759 | 0.717 | 0.627 |
| CrippenLogP | AttentiveFP | InputXGradient | scaffold | 2 | 180 | 1.340 | 0.903 | 0.699 | 0.839 | 0.311 | 0.494 | -0.137 | 0.158 | 0.769 | 0.786 | 0.717 | 0.552 |
| CrippenLogP | AttentiveFP | IntegratedGradients | random | 0 | 180 | 1.495 | 0.805 | 0.593 | 0.789 | 0.445 | 0.528 | -0.062 | 0.337 | 0.774 | 0.863 | 0.710 | 0.698 |
| CrippenLogP | AttentiveFP | IntegratedGradients | random | 1 | 180 | 0.906 | 0.587 | 0.838 | 0.779 | 0.352 | 0.494 | -0.012 | 0.237 | 0.777 | 0.901 | 0.707 | 0.677 |
| CrippenLogP | AttentiveFP | IntegratedGradients | random | 2 | 180 | 1.117 | 0.700 | 0.757 | 0.781 | 0.374 | 0.533 | -0.031 | 0.481 | 0.778 | 0.911 | 0.719 | 0.676 |
| CrippenLogP | AttentiveFP | IntegratedGradients | scaffold | 0 | 180 | 1.423 | 0.890 | 0.661 | 0.835 | 0.429 | 0.511 | -0.261 | 0.457 | 0.765 | 0.833 | 0.717 | 0.571 |
| CrippenLogP | AttentiveFP | IntegratedGradients | scaffold | 1 | 180 | 1.728 | 1.183 | 0.500 | 0.833 | 0.470 | 0.600 | 0.186 | -0.202 | 0.770 | 0.806 | 0.717 | 0.567 |
| CrippenLogP | AttentiveFP | IntegratedGradients | scaffold | 2 | 180 | 1.340 | 0.903 | 0.699 | 0.827 | 0.296 | 0.500 | -0.123 | 0.077 | 0.768 | 0.822 | 0.717 | 0.555 |
| CrippenLogP | AttentiveFP | Saliency | random | 0 | 180 | 1.495 | 0.805 | 0.593 | 0.772 | 0.435 | 0.522 | -0.167 | 0.443 | 0.775 | — | — | — |
| CrippenLogP | AttentiveFP | Saliency | random | 1 | 180 | 0.906 | 0.587 | 0.838 | 0.756 | 0.259 | 0.456 | -0.004 | 0.281 | 0.777 | — | — | — |
| CrippenLogP | AttentiveFP | Saliency | random | 2 | 180 | 1.117 | 0.700 | 0.757 | 0.773 | 0.295 | 0.494 | -0.193 | 0.721 | 0.780 | — | — | — |
| CrippenLogP | AttentiveFP | Saliency | scaffold | 0 | 180 | 1.423 | 0.890 | 0.661 | 0.846 | 0.423 | 0.500 | -0.158 | 0.351 | 0.766 | — | — | — |
| CrippenLogP | AttentiveFP | Saliency | scaffold | 1 | 180 | 1.728 | 1.183 | 0.500 | 0.812 | 0.257 | 0.589 | -0.138 | 0.021 | 0.774 | — | — | — |
| CrippenLogP | AttentiveFP | Saliency | scaffold | 2 | 180 | 1.340 | 0.903 | 0.699 | 0.829 | 0.275 | 0.494 | -0.244 | 0.307 | 0.770 | — | — | — |
| CrippenLogP | GAT | GNNExplainer | random | 0 | 180 | 1.076 | 0.762 | 0.789 | 0.770 | 0.794 | 0.939 | -0.160 | -4.196 | 0.779 | — | — | — |
| CrippenLogP | GAT | GNNExplainer | random | 1 | 180 | 1.107 | 0.729 | 0.758 | 0.787 | 0.816 | 0.961 | -1.549 | -4.547 | 0.779 | — | — | — |
| CrippenLogP | GAT | GNNExplainer | random | 2 | 180 | 1.140 | 0.785 | 0.747 | 0.811 | 0.811 | 0.956 | -1.042 | -6.703 | 0.781 | — | — | — |
| CrippenLogP | GAT | GNNExplainer | scaffold | 0 | 180 | 1.505 | 1.079 | 0.620 | 0.837 | 0.797 | 0.844 | 2.978 | 6.786 | 0.778 | — | — | — |
| CrippenLogP | GAT | GNNExplainer | scaffold | 1 | 180 | 1.388 | 0.981 | 0.677 | 0.830 | 0.683 | 0.983 | -0.990 | -3.266 | 0.778 | — | — | — |
| CrippenLogP | GAT | GNNExplainer | scaffold | 2 | 180 | 1.370 | 0.933 | 0.685 | 0.836 | 0.642 | 0.906 | 0.721 | -2.858 | 0.778 | — | — | — |
| CrippenLogP | GAT | GuidedBackprop | random | 0 | 180 | 1.076 | 0.762 | 0.789 | 0.630 | 0.741 | 0.800 | -0.927 | -4.326 | 0.798 | 0.218 | 0.710 | -0.222 |
| CrippenLogP | GAT | GuidedBackprop | random | 1 | 180 | 1.107 | 0.729 | 0.758 | 0.618 | 0.782 | 0.778 | -1.079 | -4.908 | 0.826 | 0.260 | 0.707 | 0.070 |
| CrippenLogP | GAT | GuidedBackprop | random | 2 | 180 | 1.140 | 0.785 | 0.747 | 0.703 | 0.740 | 0.867 | -1.444 | -6.654 | 0.798 | 0.274 | 0.719 | -0.243 |
| CrippenLogP | GAT | GuidedBackprop | scaffold | 0 | 180 | 1.505 | 1.079 | 0.620 | 0.614 | 0.674 | 0.744 | 1.579 | 7.683 | 0.826 | 0.401 | 0.717 | -0.209 |
| CrippenLogP | GAT | GuidedBackprop | scaffold | 1 | 180 | 1.388 | 0.981 | 0.677 | 0.573 | 0.722 | 0.728 | -0.620 | -3.308 | 0.839 | 0.480 | 0.717 | 0.206 |
| CrippenLogP | GAT | GuidedBackprop | scaffold | 2 | 180 | 1.370 | 0.933 | 0.685 | 0.690 | 0.588 | 0.783 | 0.724 | -2.846 | 0.808 | 0.342 | 0.717 | -0.373 |
| CrippenLogP | GAT | InputXGradient | random | 0 | 180 | 1.076 | 0.762 | 0.789 | 0.719 | 0.733 | 0.900 | -0.913 | -3.987 | 0.776 | 0.274 | 0.710 | -0.240 |
| CrippenLogP | GAT | InputXGradient | random | 1 | 180 | 1.107 | 0.729 | 0.758 | 0.783 | 0.766 | 0.950 | -1.570 | -4.660 | 0.775 | 0.301 | 0.707 | -0.206 |
| CrippenLogP | GAT | InputXGradient | random | 2 | 180 | 1.140 | 0.785 | 0.747 | 0.782 | 0.736 | 0.933 | -1.488 | -6.414 | 0.777 | 0.301 | 0.719 | -0.319 |
| CrippenLogP | GAT | InputXGradient | scaffold | 0 | 180 | 1.505 | 1.079 | 0.620 | 0.817 | 0.645 | 0.817 | 2.979 | 6.661 | 0.769 | 0.506 | 0.717 | -0.328 |
| CrippenLogP | GAT | InputXGradient | scaffold | 1 | 180 | 1.388 | 0.981 | 0.677 | 0.826 | 0.699 | 0.944 | -1.081 | -3.143 | 0.768 | 0.406 | 0.717 | -0.183 |
| CrippenLogP | GAT | InputXGradient | scaffold | 2 | 180 | 1.370 | 0.933 | 0.685 | 0.813 | 0.629 | 0.894 | 1.056 | -2.536 | 0.771 | 0.229 | 0.717 | -0.398 |
| CrippenLogP | GAT | IntegratedGradients | random | 0 | 180 | 1.076 | 0.762 | 0.789 | 0.708 | 0.804 | 0.956 | -1.269 | -3.686 | 0.773 | 0.381 | 0.710 | 0.119 |
| CrippenLogP | GAT | IntegratedGradients | random | 1 | 180 | 1.107 | 0.729 | 0.758 | 0.765 | 0.886 | 0.967 | -1.708 | -4.527 | 0.777 | 0.380 | 0.707 | 0.398 |
| CrippenLogP | GAT | IntegratedGradients | random | 2 | 180 | 1.140 | 0.785 | 0.747 | 0.767 | 0.894 | 0.967 | -1.867 | -5.850 | 0.779 | 0.338 | 0.719 | 0.458 |
| CrippenLogP | GAT | IntegratedGradients | scaffold | 0 | 180 | 1.505 | 1.079 | 0.620 | 0.822 | 0.780 | 0.844 | 3.714 | 7.088 | 0.772 | 0.779 | 0.717 | 0.191 |
| CrippenLogP | GAT | IntegratedGradients | scaffold | 1 | 180 | 1.388 | 0.981 | 0.677 | 0.825 | 0.767 | 0.983 | -1.487 | -3.030 | 0.770 | 0.405 | 0.717 | 0.464 |
| CrippenLogP | GAT | IntegratedGradients | scaffold | 2 | 180 | 1.370 | 0.933 | 0.685 | 0.817 | 0.654 | 0.900 | 1.764 | -1.667 | 0.770 | 0.529 | 0.717 | 0.396 |
| CrippenLogP | GAT | Saliency | random | 0 | 180 | 1.076 | 0.762 | 0.789 | 0.717 | 0.756 | 0.917 | -1.123 | -3.922 | 0.773 | — | — | — |
| CrippenLogP | GAT | Saliency | random | 1 | 180 | 1.107 | 0.729 | 0.758 | 0.771 | 0.789 | 0.944 | -1.556 | -4.644 | 0.775 | — | — | — |
| CrippenLogP | GAT | Saliency | random | 2 | 180 | 1.140 | 0.785 | 0.747 | 0.777 | 0.748 | 0.944 | -1.655 | -6.272 | 0.778 | — | — | — |
| CrippenLogP | GAT | Saliency | scaffold | 0 | 180 | 1.505 | 1.079 | 0.620 | 0.805 | 0.629 | 0.817 | 2.052 | 7.651 | 0.767 | — | — | — |
| CrippenLogP | GAT | Saliency | scaffold | 1 | 180 | 1.388 | 0.981 | 0.677 | 0.817 | 0.717 | 0.950 | -1.100 | -3.053 | 0.768 | — | — | — |
| CrippenLogP | GAT | Saliency | scaffold | 2 | 180 | 1.370 | 0.933 | 0.685 | 0.817 | 0.622 | 0.900 | 0.873 | -2.350 | 0.771 | — | — | — |
| CrippenLogP | GCN | GNNExplainer | random | 0 | 180 | 1.273 | 0.913 | 0.705 | 0.774 | 0.632 | 0.617 | 0.813 | 1.348 | 0.779 | — | — | — |
| CrippenLogP | GCN | GNNExplainer | random | 1 | 180 | 1.240 | 0.879 | 0.696 | 0.799 | 0.690 | 0.700 | 0.761 | 1.574 | 0.779 | — | — | — |
| CrippenLogP | GCN | GNNExplainer | random | 2 | 180 | 1.376 | 1.017 | 0.632 | 0.808 | 0.417 | 0.511 | 0.491 | 0.362 | 0.781 | — | — | — |
| CrippenLogP | GCN | GNNExplainer | scaffold | 0 | 180 | 1.606 | 1.101 | 0.568 | 0.837 | 0.674 | 0.789 | 1.215 | 2.154 | 0.778 | — | — | — |
| CrippenLogP | GCN | GNNExplainer | scaffold | 1 | 180 | 1.652 | 1.145 | 0.543 | 0.837 | 0.775 | 0.850 | 1.904 | 4.988 | 0.778 | — | — | — |
| CrippenLogP | GCN | GNNExplainer | scaffold | 2 | 180 | 1.648 | 1.209 | 0.545 | 0.837 | 0.721 | 0.789 | 1.665 | 3.387 | 0.778 | — | — | — |
| CrippenLogP | GCN | GuidedBackprop | random | 0 | 180 | 1.273 | 0.913 | 0.705 | 0.798 | 0.619 | 0.617 | 0.898 | 1.311 | 0.773 | 0.344 | 0.710 | -0.209 |
| CrippenLogP | GCN | GuidedBackprop | random | 1 | 180 | 1.240 | 0.879 | 0.696 | 0.759 | 0.715 | 0.700 | 0.821 | 1.569 | 0.795 | 0.384 | 0.707 | -0.030 |
| CrippenLogP | GCN | GuidedBackprop | random | 2 | 180 | 1.376 | 1.017 | 0.632 | 0.827 | 0.357 | 0.506 | 0.715 | 0.243 | 0.780 | 0.348 | 0.719 | -0.039 |
| CrippenLogP | GCN | GuidedBackprop | scaffold | 0 | 180 | 1.606 | 1.101 | 0.568 | 0.689 | 0.678 | 0.783 | 1.246 | 2.170 | 0.818 | 0.335 | 0.717 | 0.013 |
| CrippenLogP | GCN | GuidedBackprop | scaffold | 1 | 180 | 1.652 | 1.145 | 0.543 | 0.738 | 0.711 | 0.772 | 2.107 | 4.793 | 0.790 | 0.362 | 0.717 | -0.060 |
| CrippenLogP | GCN | GuidedBackprop | scaffold | 2 | 180 | 1.648 | 1.209 | 0.545 | 0.788 | 0.673 | 0.728 | 1.793 | 3.122 | 0.784 | 0.425 | 0.717 | -0.052 |
| CrippenLogP | GCN | InputXGradient | random | 0 | 180 | 1.273 | 0.913 | 0.705 | 0.793 | 0.612 | 0.617 | 0.830 | 1.208 | 0.773 | 0.381 | 0.710 | -0.061 |
| CrippenLogP | GCN | InputXGradient | random | 1 | 180 | 1.240 | 0.879 | 0.696 | 0.816 | 0.648 | 0.706 | 0.639 | 1.474 | 0.773 | 0.335 | 0.707 | -0.134 |
| CrippenLogP | GCN | InputXGradient | random | 2 | 180 | 1.376 | 1.017 | 0.632 | 0.808 | 0.314 | 0.511 | 0.650 | 0.198 | 0.776 | 0.392 | 0.719 | 0.056 |
| CrippenLogP | GCN | InputXGradient | scaffold | 0 | 180 | 1.606 | 1.101 | 0.568 | 0.850 | 0.633 | 0.794 | 1.371 | 1.834 | 0.765 | 0.503 | 0.717 | -0.160 |
| CrippenLogP | GCN | InputXGradient | scaffold | 1 | 180 | 1.652 | 1.145 | 0.543 | 0.842 | 0.712 | 0.844 | 2.268 | 4.599 | 0.764 | 0.544 | 0.717 | -0.097 |
| CrippenLogP | GCN | InputXGradient | scaffold | 2 | 180 | 1.648 | 1.209 | 0.545 | 0.849 | 0.659 | 0.794 | 1.790 | 3.014 | 0.765 | 0.488 | 0.717 | -0.025 |
| CrippenLogP | GCN | IntegratedGradients | random | 0 | 180 | 1.273 | 0.913 | 0.705 | 0.751 | 0.581 | 0.617 | 0.777 | 1.243 | 0.773 | 0.815 | 0.710 | 0.167 |
| CrippenLogP | GCN | IntegratedGradients | random | 1 | 180 | 1.240 | 0.879 | 0.696 | 0.783 | 0.674 | 0.706 | 0.662 | 1.647 | 0.771 | 0.781 | 0.707 | 0.160 |
| CrippenLogP | GCN | IntegratedGradients | random | 2 | 180 | 1.376 | 1.017 | 0.632 | 0.783 | 0.364 | 0.511 | 0.432 | 0.329 | 0.777 | 0.700 | 0.719 | 0.086 |
| CrippenLogP | GCN | IntegratedGradients | scaffold | 0 | 180 | 1.606 | 1.101 | 0.568 | 0.817 | 0.626 | 0.800 | 1.037 | 2.050 | 0.760 | 0.750 | 0.717 | 0.111 |
| CrippenLogP | GCN | IntegratedGradients | scaffold | 1 | 180 | 1.652 | 1.145 | 0.543 | 0.819 | 0.766 | 0.861 | 1.974 | 4.756 | 0.761 | 0.738 | 0.717 | 0.105 |
| CrippenLogP | GCN | IntegratedGradients | scaffold | 2 | 180 | 1.648 | 1.209 | 0.545 | 0.823 | 0.674 | 0.800 | 1.508 | 3.283 | 0.764 | 0.752 | 0.717 | 0.113 |
| CrippenLogP | GCN | Saliency | random | 0 | 180 | 1.273 | 0.913 | 0.705 | 0.791 | 0.616 | 0.617 | 0.968 | 1.236 | 0.774 | — | — | — |
| CrippenLogP | GCN | Saliency | random | 1 | 180 | 1.240 | 0.879 | 0.696 | 0.822 | 0.709 | 0.706 | 0.892 | 1.555 | 0.773 | — | — | — |
| CrippenLogP | GCN | Saliency | random | 2 | 180 | 1.376 | 1.017 | 0.632 | 0.822 | 0.343 | 0.511 | 0.748 | 0.202 | 0.776 | — | — | — |
| CrippenLogP | GCN | Saliency | scaffold | 0 | 180 | 1.606 | 1.101 | 0.568 | 0.846 | 0.676 | 0.800 | 1.545 | 1.832 | 0.769 | — | — | — |
| CrippenLogP | GCN | Saliency | scaffold | 1 | 180 | 1.652 | 1.145 | 0.543 | 0.836 | 0.710 | 0.833 | 2.432 | 4.570 | 0.763 | — | — | — |
| CrippenLogP | GCN | Saliency | scaffold | 2 | 180 | 1.648 | 1.209 | 0.545 | 0.843 | 0.669 | 0.783 | 1.842 | 3.038 | 0.763 | — | — | — |
| CrippenLogP | GINE | GNNExplainer | random | 0 | 180 | 1.202 | 0.842 | 0.737 | 0.776 | 0.702 | 0.922 | -1.107 | -5.061 | 0.779 | — | — | — |
| CrippenLogP | GINE | GNNExplainer | random | 1 | 180 | 1.168 | 0.768 | 0.731 | 0.805 | 0.748 | 0.889 | -0.961 | -2.972 | 0.779 | — | — | — |
| CrippenLogP | GINE | GNNExplainer | random | 2 | 180 | 1.157 | 0.827 | 0.740 | 0.803 | 0.361 | 0.633 | -0.123 | -1.013 | 0.781 | — | — | — |
| CrippenLogP | GINE | GNNExplainer | scaffold | 0 | 180 | 1.599 | 1.115 | 0.572 | 0.835 | 0.677 | 0.922 | 1.167 | 3.586 | 0.778 | — | — | — |
| CrippenLogP | GINE | GNNExplainer | scaffold | 1 | 180 | 1.412 | 0.995 | 0.666 | 0.835 | 0.461 | 0.839 | 1.757 | 33.466 | 0.778 | — | — | — |
| CrippenLogP | GINE | GNNExplainer | scaffold | 2 | 180 | 1.518 | 1.042 | 0.614 | 0.838 | 0.381 | 0.606 | -0.139 | -1.173 | 0.778 | — | — | — |
| CrippenLogP | GINE | GuidedBackprop | random | 0 | 180 | 1.202 | 0.842 | 0.737 | 0.636 | 0.678 | 0.722 | -1.197 | -4.993 | 0.811 | 0.514 | 0.710 | 0.162 |
| CrippenLogP | GINE | GuidedBackprop | random | 1 | 180 | 1.168 | 0.768 | 0.731 | 0.605 | 0.668 | 0.706 | -0.743 | -3.182 | 0.830 | 0.543 | 0.707 | -0.007 |
| CrippenLogP | GINE | GuidedBackprop | random | 2 | 180 | 1.157 | 0.827 | 0.740 | 0.724 | 0.388 | 0.589 | -0.255 | -0.992 | 0.789 | 0.494 | 0.719 | -0.089 |
| CrippenLogP | GINE | GuidedBackprop | scaffold | 0 | 180 | 1.599 | 1.115 | 0.572 | 0.691 | 0.811 | 0.794 | 1.388 | 3.166 | 0.807 | 0.548 | 0.717 | 0.228 |
| CrippenLogP | GINE | GuidedBackprop | scaffold | 1 | 180 | 1.412 | 0.995 | 0.666 | 0.614 | 0.660 | 0.683 | 5.791 | 25.808 | 0.830 | 0.500 | 0.717 | 0.281 |
| CrippenLogP | GINE | GuidedBackprop | scaffold | 2 | 180 | 1.518 | 1.042 | 0.614 | 0.610 | 0.300 | 0.450 | -0.003 | -1.152 | 0.831 | 0.497 | 0.717 | 0.261 |
| CrippenLogP | GINE | InputXGradient | random | 0 | 180 | 1.202 | 0.842 | 0.737 | 0.740 | 0.629 | 0.822 | -1.349 | -4.932 | 0.773 | 0.262 | 0.710 | -0.039 |
| CrippenLogP | GINE | InputXGradient | random | 1 | 180 | 1.168 | 0.768 | 0.731 | 0.791 | 0.643 | 0.833 | -1.029 | -3.176 | 0.776 | 0.369 | 0.707 | -0.041 |
| CrippenLogP | GINE | InputXGradient | random | 2 | 180 | 1.157 | 0.827 | 0.740 | 0.758 | 0.413 | 0.639 | -0.341 | -1.007 | 0.775 | 0.292 | 0.719 | -0.294 |
| CrippenLogP | GINE | InputXGradient | scaffold | 0 | 180 | 1.599 | 1.115 | 0.572 | 0.837 | 0.684 | 0.939 | 1.418 | 3.031 | 0.769 | 0.460 | 0.717 | -0.129 |
| CrippenLogP | GINE | InputXGradient | scaffold | 1 | 180 | 1.412 | 0.995 | 0.666 | 0.838 | 0.526 | 0.806 | 6.547 | 23.386 | 0.767 | 0.498 | 0.717 | -0.050 |
| CrippenLogP | GINE | InputXGradient | scaffold | 2 | 180 | 1.518 | 1.042 | 0.614 | 0.827 | 0.424 | 0.600 | -0.292 | -1.074 | 0.761 | 0.354 | 0.717 | -0.147 |
| CrippenLogP | GINE | IntegratedGradients | random | 0 | 180 | 1.202 | 0.842 | 0.737 | 0.735 | 0.758 | 0.939 | -1.547 | -4.726 | 0.776 | 0.327 | 0.710 | 0.527 |
| CrippenLogP | GINE | IntegratedGradients | random | 1 | 180 | 1.168 | 0.768 | 0.731 | 0.779 | 0.775 | 0.883 | -1.342 | -2.950 | 0.776 | 0.326 | 0.707 | 0.597 |
| CrippenLogP | GINE | IntegratedGradients | random | 2 | 180 | 1.157 | 0.827 | 0.740 | 0.736 | 0.593 | 0.700 | -0.452 | -0.979 | 0.778 | 0.315 | 0.719 | 0.445 |
| CrippenLogP | GINE | IntegratedGradients | scaffold | 0 | 180 | 1.599 | 1.115 | 0.572 | 0.839 | 0.839 | 0.933 | 1.661 | 2.723 | 0.771 | 0.766 | 0.717 | 0.246 |
| CrippenLogP | GINE | IntegratedGradients | scaffold | 1 | 180 | 1.412 | 0.995 | 0.666 | 0.818 | 0.826 | 0.867 | 9.180 | 16.766 | 0.771 | 0.664 | 0.717 | -0.194 |
| CrippenLogP | GINE | IntegratedGradients | scaffold | 2 | 180 | 1.518 | 1.042 | 0.614 | 0.841 | 0.387 | 0.611 | -0.154 | -1.231 | 0.768 | 0.345 | 0.717 | 0.191 |
| CrippenLogP | GINE | Saliency | random | 0 | 180 | 1.202 | 0.842 | 0.737 | 0.737 | 0.694 | 0.861 | -1.512 | -4.719 | 0.770 | — | — | — |
| CrippenLogP | GINE | Saliency | random | 1 | 180 | 1.168 | 0.768 | 0.731 | 0.781 | 0.680 | 0.828 | -1.146 | -3.060 | 0.777 | — | — | — |
| CrippenLogP | GINE | Saliency | random | 2 | 180 | 1.157 | 0.827 | 0.740 | 0.753 | 0.451 | 0.650 | -0.377 | -0.979 | 0.777 | — | — | — |
| CrippenLogP | GINE | Saliency | scaffold | 0 | 180 | 1.599 | 1.115 | 0.572 | 0.831 | 0.685 | 0.939 | 1.422 | 3.026 | 0.769 | — | — | — |
| CrippenLogP | GINE | Saliency | scaffold | 1 | 180 | 1.412 | 0.995 | 0.666 | 0.824 | 0.567 | 0.811 | 7.193 | 22.851 | 0.762 | — | — | — |
| CrippenLogP | GINE | Saliency | scaffold | 2 | 180 | 1.518 | 1.042 | 0.614 | 0.823 | 0.435 | 0.606 | -0.372 | -1.009 | 0.764 | — | — | — |
| CrippenLogP | MPNN | GNNExplainer | random | 0 | 180 | 1.174 | 0.819 | 0.749 | 0.782 | 0.893 | 0.989 | -1.271 | -3.204 | 0.779 | — | — | — |
| CrippenLogP | MPNN | GNNExplainer | random | 1 | 180 | 1.141 | 0.788 | 0.743 | 0.808 | 0.178 | 0.639 | -0.364 | -2.395 | 0.779 | — | — | — |
| CrippenLogP | MPNN | GNNExplainer | random | 2 | 180 | 1.235 | 0.871 | 0.703 | 0.807 | 0.646 | 0.933 | -1.149 | -5.407 | 0.781 | — | — | — |
| CrippenLogP | MPNN | GNNExplainer | scaffold | 0 | 180 | 1.508 | 1.074 | 0.619 | 0.840 | 0.411 | 0.606 | -0.209 | -1.234 | 0.778 | — | — | — |
| CrippenLogP | MPNN | GNNExplainer | scaffold | 1 | 180 | 1.626 | 1.170 | 0.557 | 0.834 | 0.365 | 0.572 | -0.019 | -0.853 | 0.778 | — | — | — |
| CrippenLogP | MPNN | GNNExplainer | scaffold | 2 | 180 | 1.442 | 1.034 | 0.651 | 0.839 | 0.451 | 0.878 | -0.164 | -2.660 | 0.778 | — | — | — |
| CrippenLogP | MPNN | GuidedBackprop | random | 0 | 180 | 1.174 | 0.819 | 0.749 | 0.737 | 0.790 | 0.861 | -1.304 | -3.319 | 0.795 | 0.286 | 0.710 | 0.073 |
| CrippenLogP | MPNN | GuidedBackprop | random | 1 | 180 | 1.141 | 0.788 | 0.743 | 0.663 | 0.151 | 0.467 | -0.445 | -2.242 | 0.826 | 0.569 | 0.707 | 0.212 |
| CrippenLogP | MPNN | GuidedBackprop | random | 2 | 180 | 1.235 | 0.871 | 0.703 | 0.749 | 0.643 | 0.839 | -1.541 | -5.102 | 0.800 | 0.321 | 0.719 | 0.007 |
| CrippenLogP | MPNN | GuidedBackprop | scaffold | 0 | 180 | 1.508 | 1.074 | 0.619 | 0.612 | 0.297 | 0.400 | -0.008 | -1.279 | 0.841 | 0.371 | 0.717 | 0.048 |
| CrippenLogP | MPNN | GuidedBackprop | scaffold | 1 | 180 | 1.626 | 1.170 | 0.557 | 0.667 | 0.244 | 0.394 | -0.012 | -0.946 | 0.825 | 0.391 | 0.717 | -0.067 |
| CrippenLogP | MPNN | GuidedBackprop | scaffold | 2 | 180 | 1.442 | 1.034 | 0.651 | 0.641 | 0.260 | 0.639 | 0.106 | -2.721 | 0.837 | 0.373 | 0.717 | 0.065 |
| CrippenLogP | MPNN | InputXGradient | random | 0 | 180 | 1.174 | 0.819 | 0.749 | 0.807 | 0.766 | 0.939 | -1.452 | -3.292 | 0.772 | 0.351 | 0.710 | 0.052 |
| CrippenLogP | MPNN | InputXGradient | random | 1 | 180 | 1.141 | 0.788 | 0.743 | 0.834 | 0.327 | 0.628 | -1.042 | -1.920 | 0.772 | 0.445 | 0.707 | 0.208 |
| CrippenLogP | MPNN | InputXGradient | random | 2 | 180 | 1.235 | 0.871 | 0.703 | 0.826 | 0.738 | 0.906 | -1.860 | -4.903 | 0.777 | 0.363 | 0.719 | 0.086 |
| CrippenLogP | MPNN | InputXGradient | scaffold | 0 | 180 | 1.508 | 1.074 | 0.619 | 0.866 | 0.390 | 0.583 | -0.303 | -1.188 | 0.764 | 0.541 | 0.717 | 0.237 |
| CrippenLogP | MPNN | InputXGradient | scaffold | 1 | 180 | 1.626 | 1.170 | 0.557 | 0.878 | 0.299 | 0.550 | -0.104 | -0.840 | 0.770 | 0.568 | 0.717 | 0.129 |
| CrippenLogP | MPNN | InputXGradient | scaffold | 2 | 180 | 1.442 | 1.034 | 0.651 | 0.885 | 0.369 | 0.839 | -0.163 | -2.451 | 0.767 | 0.457 | 0.717 | 0.091 |
| CrippenLogP | MPNN | IntegratedGradients | random | 0 | 180 | 1.174 | 0.819 | 0.749 | 0.799 | 0.889 | 0.983 | -1.439 | -3.110 | 0.776 | 0.322 | 0.710 | 0.205 |
| CrippenLogP | MPNN | IntegratedGradients | random | 1 | 180 | 1.141 | 0.788 | 0.743 | 0.800 | 0.185 | 0.633 | -0.643 | -1.985 | 0.778 | 0.468 | 0.707 | 0.403 |
| CrippenLogP | MPNN | IntegratedGradients | random | 2 | 180 | 1.235 | 0.871 | 0.703 | 0.780 | 0.888 | 0.956 | -2.175 | -4.555 | 0.780 | 0.315 | 0.719 | 0.403 |
| CrippenLogP | MPNN | IntegratedGradients | scaffold | 0 | 180 | 1.508 | 1.074 | 0.619 | 0.839 | 0.545 | 0.611 | -0.318 | -1.130 | 0.773 | 0.480 | 0.717 | 0.246 |
| CrippenLogP | MPNN | IntegratedGradients | scaffold | 1 | 180 | 1.626 | 1.170 | 0.557 | 0.854 | 0.474 | 0.561 | -0.225 | -0.747 | 0.767 | 0.723 | 0.717 | 0.289 |
| CrippenLogP | MPNN | IntegratedGradients | scaffold | 2 | 180 | 1.442 | 1.034 | 0.651 | 0.853 | 0.471 | 0.872 | -0.068 | -2.245 | 0.769 | 0.398 | 0.717 | 0.292 |
| CrippenLogP | MPNN | Saliency | random | 0 | 180 | 1.174 | 0.819 | 0.749 | 0.808 | 0.797 | 0.956 | -1.465 | -3.261 | 0.772 | — | — | — |
| CrippenLogP | MPNN | Saliency | random | 1 | 180 | 1.141 | 0.788 | 0.743 | 0.833 | 0.296 | 0.622 | -0.916 | -1.991 | 0.776 | — | — | — |
| CrippenLogP | MPNN | Saliency | random | 2 | 180 | 1.235 | 0.871 | 0.703 | 0.830 | 0.683 | 0.922 | -1.833 | -4.903 | 0.778 | — | — | — |
| CrippenLogP | MPNN | Saliency | scaffold | 0 | 180 | 1.508 | 1.074 | 0.619 | 0.865 | 0.369 | 0.583 | -0.276 | -1.195 | 0.765 | — | — | — |
| CrippenLogP | MPNN | Saliency | scaffold | 1 | 180 | 1.626 | 1.170 | 0.557 | 0.878 | 0.316 | 0.556 | -0.051 | -0.863 | 0.772 | — | — | — |
| CrippenLogP | MPNN | Saliency | scaffold | 2 | 180 | 1.442 | 1.034 | 0.651 | 0.880 | 0.372 | 0.850 | -0.054 | -2.458 | 0.771 | — | — | — |

### Metric legend
- **acc/auc**: classification test accuracy / ROC-AUC (AUC is the honest signal on imbalanced sets, where accuracy tracks the majority class). **gt_auroc_signed**: localisation ranked by the signed attribution rather than its magnitude. Not direction accuracy: the mask marks where a motif is, not whether it raises or lowers the prediction, so this can read 1.0 with every attribution negative. Blank where the method reports no direction.

**gt_auroc/gt_auprc**: attribution vs ground-truth motif mask (Tier-1 only; chance AUROC = 0.5; below 0.5 = *anti-aligned* with the motif).
- **rmse/mae/r2**: regression test-set error metrics (original units).
- **dir_agree/dir_chance**: weighted sign agreement between attribution and the signed per-atom target, and that cell's own chance baseline — the score earned by giving every atom the molecule's majority sign. Read the *difference*; `dir_agree` alone is not interpretable, and `dir_agree < dir_chance` means the attribution did worse than guessing the majority direction. **dir_rho**: Spearman correlation between the signed attribution and the signed target. Blank on every arm whose labels mark only where a rationale is, which is all of them bar one.
- **motif_top1**: fraction of attribution mass in the single top RDKit motif. **occ_spearman/occ_top1**: occlusion-vs-attribution faithfulness.
- **fid+/fid-**: Fidelity+ (predicted prob/value drop removing salient atoms; higher is better) / Fidelity- (removing non-salient; lower is better). **ece**: test-set expected calibration error (temperature-scaled).
