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
| OpenADMET-KSOL | GINE | GNNExplainer | random | 0 | 200 | 0.617 | 0.436 | 0.460 | 0.903 | 0.243 | 0.855 | -0.031 | 1.672 | 0.784 | — | — | — |
| OpenADMET-KSOL | GINE | GNNExplainer | random | 1 | 200 | 0.612 | 0.455 | 0.475 | 0.898 | 0.182 | 0.900 | 0.522 | 3.825 | 0.785 | — | — | — |
| OpenADMET-KSOL | GINE | GNNExplainer | random | 2 | 200 | 0.581 | 0.410 | 0.517 | 0.901 | 0.091 | 0.740 | 0.370 | 3.592 | 0.783 | — | — | — |
| OpenADMET-KSOL | GINE | GNNExplainer | scaffold | 0 | 200 | 0.646 | 0.448 | 0.425 | 0.942 | 0.070 | 0.240 | -0.359 | -0.623 | 0.784 | — | — | — |
| OpenADMET-KSOL | GINE | GNNExplainer | scaffold | 1 | 200 | 0.646 | 0.462 | 0.425 | 0.938 | -0.046 | 0.160 | -0.299 | -0.237 | 0.784 | — | — | — |
| OpenADMET-KSOL | GINE | GNNExplainer | scaffold | 2 | 200 | 0.630 | 0.458 | 0.453 | 0.944 | -0.166 | 0.060 | -0.737 | -0.044 | 0.784 | — | — | — |
| OpenADMET-KSOL | GINE | GuidedBackprop | random | 0 | 200 | 0.617 | 0.436 | 0.460 | 0.769 | 0.715 | 0.865 | 1.053 | 1.163 | 0.788 | — | — | — |
| OpenADMET-KSOL | GINE | GuidedBackprop | random | 1 | 200 | 0.612 | 0.455 | 0.475 | 0.804 | 0.529 | 0.885 | 1.728 | 3.044 | 0.781 | — | — | — |
| OpenADMET-KSOL | GINE | GuidedBackprop | random | 2 | 200 | 0.581 | 0.410 | 0.517 | 0.760 | 0.536 | 0.705 | 1.919 | 1.778 | 0.792 | — | — | — |
| OpenADMET-KSOL | GINE | GuidedBackprop | scaffold | 0 | 200 | 0.646 | 0.448 | 0.425 | 0.940 | 0.009 | 0.235 | -0.162 | -0.631 | 0.783 | — | — | — |
| OpenADMET-KSOL | GINE | GuidedBackprop | scaffold | 1 | 200 | 0.646 | 0.462 | 0.425 | 0.845 | 0.066 | 0.120 | 0.018 | -0.222 | 0.796 | — | — | — |
| OpenADMET-KSOL | GINE | GuidedBackprop | scaffold | 2 | 200 | 0.630 | 0.458 | 0.453 | 0.932 | 0.343 | 0.070 | 0.407 | 0.031 | 0.776 | — | — | — |
| OpenADMET-KSOL | GINE | InputXGradient | random | 0 | 200 | 0.617 | 0.436 | 0.460 | 0.863 | 0.506 | 0.840 | 0.802 | 1.376 | 0.778 | — | — | — |
| OpenADMET-KSOL | GINE | InputXGradient | random | 1 | 200 | 0.612 | 0.455 | 0.475 | 0.845 | 0.469 | 0.890 | 1.686 | 3.241 | 0.779 | — | — | — |
| OpenADMET-KSOL | GINE | InputXGradient | random | 2 | 200 | 0.581 | 0.410 | 0.517 | 0.828 | 0.513 | 0.785 | 2.114 | 1.555 | 0.776 | — | — | — |
| OpenADMET-KSOL | GINE | InputXGradient | scaffold | 0 | 200 | 0.646 | 0.448 | 0.425 | 0.939 | 0.145 | 0.240 | -0.569 | -0.650 | 0.782 | — | — | — |
| OpenADMET-KSOL | GINE | InputXGradient | scaffold | 1 | 200 | 0.646 | 0.462 | 0.425 | 0.943 | 0.219 | 0.160 | 0.055 | -0.235 | 0.777 | — | — | — |
| OpenADMET-KSOL | GINE | InputXGradient | scaffold | 2 | 200 | 0.630 | 0.458 | 0.453 | 0.937 | 0.116 | 0.060 | 0.420 | 0.008 | 0.779 | — | — | — |
| OpenADMET-KSOL | GINE | IntegratedGradients | random | 0 | 200 | 0.617 | 0.436 | 0.460 | 0.895 | 0.365 | 0.855 | 0.242 | 1.802 | 0.782 | — | — | — |
| OpenADMET-KSOL | GINE | IntegratedGradients | random | 1 | 200 | 0.612 | 0.455 | 0.475 | 0.866 | 0.228 | 0.900 | 1.173 | 3.241 | 0.780 | — | — | — |
| OpenADMET-KSOL | GINE | IntegratedGradients | random | 2 | 200 | 0.581 | 0.410 | 0.517 | 0.803 | 0.679 | 0.910 | 2.420 | 0.794 | 0.776 | — | — | — |
| OpenADMET-KSOL | GINE | IntegratedGradients | scaffold | 0 | 200 | 0.646 | 0.448 | 0.425 | 0.938 | 0.047 | 0.240 | -0.464 | -0.460 | 0.779 | — | — | — |
| OpenADMET-KSOL | GINE | IntegratedGradients | scaffold | 1 | 200 | 0.646 | 0.462 | 0.425 | 0.945 | 0.191 | 0.160 | 0.083 | -0.245 | 0.776 | — | — | — |
| OpenADMET-KSOL | GINE | IntegratedGradients | scaffold | 2 | 200 | 0.630 | 0.458 | 0.453 | 0.946 | 0.111 | 0.060 | -0.283 | 0.153 | 0.781 | — | — | — |
| OpenADMET-KSOL | GINE | Saliency | random | 0 | 200 | 0.617 | 0.436 | 0.460 | 0.867 | 0.504 | 0.845 | 0.774 | 1.458 | 0.778 | — | — | — |
| OpenADMET-KSOL | GINE | Saliency | random | 1 | 200 | 0.612 | 0.455 | 0.475 | 0.834 | 0.537 | 0.885 | 1.758 | 3.149 | 0.779 | — | — | — |
| OpenADMET-KSOL | GINE | Saliency | random | 2 | 200 | 0.581 | 0.410 | 0.517 | 0.843 | 0.436 | 0.755 | 1.899 | 1.844 | 0.778 | — | — | — |
| OpenADMET-KSOL | GINE | Saliency | scaffold | 0 | 200 | 0.646 | 0.448 | 0.425 | 0.937 | 0.131 | 0.240 | -0.557 | -0.610 | 0.782 | — | — | — |
| OpenADMET-KSOL | GINE | Saliency | scaffold | 1 | 200 | 0.646 | 0.462 | 0.425 | 0.943 | 0.126 | 0.160 | 0.012 | -0.237 | 0.780 | — | — | — |
| OpenADMET-KSOL | GINE | Saliency | scaffold | 2 | 200 | 0.630 | 0.458 | 0.453 | 0.941 | 0.030 | 0.060 | 0.046 | 0.051 | 0.780 | — | — | — |
| OpenADMET-LogD | GINE | GNNExplainer | random | 0 | 200 | 0.574 | 0.444 | 0.762 | 0.925 | 0.262 | 0.990 | -1.142 | -5.010 | 0.784 | — | — | — |
| OpenADMET-LogD | GINE | GNNExplainer | random | 1 | 200 | 0.554 | 0.434 | 0.772 | 0.928 | 0.195 | 0.995 | -1.170 | -7.224 | 0.784 | — | — | — |
| OpenADMET-LogD | GINE | GNNExplainer | random | 2 | 200 | 0.577 | 0.438 | 0.762 | 0.930 | 0.305 | 1.000 | -1.623 | -11.006 | 0.783 | — | — | — |
| OpenADMET-LogD | GINE | GNNExplainer | scaffold | 0 | 200 | 0.666 | 0.516 | 0.741 | 0.949 | 0.299 | 1.000 | -1.019 | -5.607 | 0.784 | — | — | — |
| OpenADMET-LogD | GINE | GNNExplainer | scaffold | 1 | 200 | 0.643 | 0.497 | 0.759 | 0.949 | 0.489 | 1.000 | -2.599 | -22.343 | 0.784 | — | — | — |
| OpenADMET-LogD | GINE | GNNExplainer | scaffold | 2 | 200 | 0.664 | 0.515 | 0.743 | 0.952 | 0.380 | 1.000 | -1.943 | -4.450 | 0.784 | — | — | — |
| OpenADMET-LogD | GINE | GuidedBackprop | random | 0 | 200 | 0.574 | 0.444 | 0.762 | 0.722 | 0.780 | 0.785 | -2.024 | -4.424 | 0.821 | — | — | — |
| OpenADMET-LogD | GINE | GuidedBackprop | random | 1 | 200 | 0.554 | 0.434 | 0.772 | 0.756 | 0.280 | 0.835 | -2.006 | -6.787 | 0.811 | — | — | — |
| OpenADMET-LogD | GINE | GuidedBackprop | random | 2 | 200 | 0.577 | 0.438 | 0.762 | 0.664 | 0.619 | 0.725 | -3.022 | -9.847 | 0.836 | — | — | — |
| OpenADMET-LogD | GINE | GuidedBackprop | scaffold | 0 | 200 | 0.666 | 0.516 | 0.741 | 0.713 | 0.194 | 0.725 | -0.994 | -5.587 | 0.838 | — | — | — |
| OpenADMET-LogD | GINE | GuidedBackprop | scaffold | 1 | 200 | 0.643 | 0.497 | 0.759 | 0.726 | 0.617 | 0.750 | -4.826 | -21.056 | 0.832 | — | — | — |
| OpenADMET-LogD | GINE | GuidedBackprop | scaffold | 2 | 200 | 0.664 | 0.515 | 0.743 | 0.725 | 0.342 | 0.750 | -1.361 | -4.384 | 0.832 | — | — | — |
| OpenADMET-LogD | GINE | InputXGradient | random | 0 | 200 | 0.574 | 0.444 | 0.762 | 0.841 | 0.775 | 0.885 | -2.837 | -4.280 | 0.779 | — | — | — |
| OpenADMET-LogD | GINE | InputXGradient | random | 1 | 200 | 0.554 | 0.434 | 0.772 | 0.904 | 0.390 | 0.980 | -2.263 | -6.772 | 0.779 | — | — | — |
| OpenADMET-LogD | GINE | InputXGradient | random | 2 | 200 | 0.577 | 0.438 | 0.762 | 0.886 | 0.569 | 0.990 | -3.575 | -9.547 | 0.775 | — | — | — |
| OpenADMET-LogD | GINE | InputXGradient | scaffold | 0 | 200 | 0.666 | 0.516 | 0.741 | 0.942 | 0.319 | 0.995 | -1.476 | -5.480 | 0.777 | — | — | — |
| OpenADMET-LogD | GINE | InputXGradient | scaffold | 1 | 200 | 0.643 | 0.497 | 0.759 | 0.946 | 0.452 | 1.000 | -4.450 | -21.142 | 0.777 | — | — | — |
| OpenADMET-LogD | GINE | InputXGradient | scaffold | 2 | 200 | 0.664 | 0.515 | 0.743 | 0.971 | 0.203 | 0.995 | -1.606 | -4.485 | 0.777 | — | — | — |
| OpenADMET-LogD | GINE | IntegratedGradients | random | 0 | 200 | 0.574 | 0.444 | 0.762 | 0.862 | 0.902 | 0.980 | -2.992 | -4.347 | 0.781 | — | — | — |
| OpenADMET-LogD | GINE | IntegratedGradients | random | 1 | 200 | 0.554 | 0.434 | 0.772 | 0.899 | 0.868 | 0.990 | -3.346 | -6.747 | 0.783 | — | — | — |
| OpenADMET-LogD | GINE | IntegratedGradients | random | 2 | 200 | 0.577 | 0.438 | 0.762 | 0.897 | 0.909 | 0.980 | -5.280 | -7.650 | 0.774 | — | — | — |
| OpenADMET-LogD | GINE | IntegratedGradients | scaffold | 0 | 200 | 0.666 | 0.516 | 0.741 | 0.939 | 0.829 | 0.995 | -2.803 | -4.980 | 0.778 | — | — | — |
| OpenADMET-LogD | GINE | IntegratedGradients | scaffold | 1 | 200 | 0.643 | 0.497 | 0.759 | 0.941 | 0.871 | 1.000 | -6.898 | -20.058 | 0.777 | — | — | — |
| OpenADMET-LogD | GINE | IntegratedGradients | scaffold | 2 | 200 | 0.664 | 0.515 | 0.743 | 0.942 | 0.873 | 0.995 | -2.602 | -3.914 | 0.778 | — | — | — |
| OpenADMET-LogD | GINE | Saliency | random | 0 | 200 | 0.574 | 0.444 | 0.762 | 0.852 | 0.782 | 0.890 | -2.848 | -4.161 | 0.781 | — | — | — |
| OpenADMET-LogD | GINE | Saliency | random | 1 | 200 | 0.554 | 0.434 | 0.772 | 0.900 | 0.456 | 0.980 | -3.057 | -6.243 | 0.782 | — | — | — |
| OpenADMET-LogD | GINE | Saliency | random | 2 | 200 | 0.577 | 0.438 | 0.762 | 0.894 | 0.605 | 0.995 | -4.282 | -9.090 | 0.777 | — | — | — |
| OpenADMET-LogD | GINE | Saliency | scaffold | 0 | 200 | 0.666 | 0.516 | 0.741 | 0.942 | 0.335 | 1.000 | -1.807 | -5.214 | 0.778 | — | — | — |
| OpenADMET-LogD | GINE | Saliency | scaffold | 1 | 200 | 0.643 | 0.497 | 0.759 | 0.944 | 0.484 | 1.000 | -5.057 | -20.427 | 0.777 | — | — | — |
| OpenADMET-LogD | GINE | Saliency | scaffold | 2 | 200 | 0.664 | 0.515 | 0.743 | 0.972 | 0.210 | 0.995 | -1.759 | -4.496 | 0.778 | — | — | — |
| OpenADMET-MLM | GINE | GNNExplainer | random | 0 | 200 | 0.545 | 0.413 | 0.457 | 0.891 | 0.273 | 1.000 | -0.063 | -3.209 | 0.784 | — | — | — |
| OpenADMET-MLM | GINE | GNNExplainer | random | 1 | 200 | 0.532 | 0.412 | 0.489 | 0.890 | 0.241 | 0.300 | -0.159 | 0.076 | 0.783 | — | — | — |
| OpenADMET-MLM | GINE | GNNExplainer | random | 2 | 200 | 0.528 | 0.413 | 0.456 | 0.893 | 0.771 | 1.000 | -1.092 | -5.035 | 0.783 | — | — | — |
| OpenADMET-MLM | GINE | GNNExplainer | scaffold | 0 | 200 | 0.594 | 0.467 | 0.428 | 0.940 | 0.202 | 0.520 | -0.023 | 0.178 | 0.784 | — | — | — |
| OpenADMET-MLM | GINE | GNNExplainer | scaffold | 1 | 200 | 0.600 | 0.473 | 0.416 | 0.946 | 0.043 | 0.135 | 0.135 | 0.106 | 0.784 | — | — | — |
| OpenADMET-MLM | GINE | GNNExplainer | scaffold | 2 | 200 | 0.598 | 0.470 | 0.421 | 0.943 | 0.461 | 0.995 | -0.304 | -1.203 | 0.784 | — | — | — |
| OpenADMET-MLM | GINE | GuidedBackprop | random | 0 | 200 | 0.545 | 0.413 | 0.457 | 0.862 | 0.723 | 0.985 | -1.348 | -2.307 | 0.782 | — | — | — |
| OpenADMET-MLM | GINE | GuidedBackprop | random | 1 | 200 | 0.532 | 0.412 | 0.489 | 0.888 | 0.024 | 0.290 | -0.194 | -0.027 | 0.781 | — | — | — |
| OpenADMET-MLM | GINE | GuidedBackprop | random | 2 | 200 | 0.528 | 0.413 | 0.456 | 0.856 | 0.685 | 0.990 | -1.248 | -4.948 | 0.780 | — | — | — |
| OpenADMET-MLM | GINE | GuidedBackprop | scaffold | 0 | 200 | 0.594 | 0.467 | 0.428 | 0.915 | 0.129 | 0.515 | -0.007 | 0.174 | 0.780 | — | — | — |
| OpenADMET-MLM | GINE | GuidedBackprop | scaffold | 1 | 200 | 0.600 | 0.473 | 0.416 | 0.942 | -0.183 | 0.125 | 0.124 | 0.085 | 0.785 | — | — | — |
| OpenADMET-MLM | GINE | GuidedBackprop | scaffold | 2 | 200 | 0.598 | 0.470 | 0.421 | 0.878 | 0.709 | 0.900 | -0.496 | -1.117 | 0.791 | — | — | — |
| OpenADMET-MLM | GINE | InputXGradient | random | 0 | 200 | 0.545 | 0.413 | 0.457 | 0.906 | 0.460 | 1.000 | -0.668 | -2.694 | 0.780 | — | — | — |
| OpenADMET-MLM | GINE | InputXGradient | random | 1 | 200 | 0.532 | 0.412 | 0.489 | 0.914 | 0.182 | 0.300 | -0.178 | -0.022 | 0.781 | — | — | — |
| OpenADMET-MLM | GINE | InputXGradient | random | 2 | 200 | 0.528 | 0.413 | 0.456 | 0.945 | 0.675 | 1.000 | -1.278 | -4.932 | 0.780 | — | — | — |
| OpenADMET-MLM | GINE | InputXGradient | scaffold | 0 | 200 | 0.594 | 0.467 | 0.428 | 0.927 | 0.094 | 0.515 | 0.025 | 0.167 | 0.779 | — | — | — |
| OpenADMET-MLM | GINE | InputXGradient | scaffold | 1 | 200 | 0.600 | 0.473 | 0.416 | 0.964 | 0.056 | 0.135 | 0.134 | 0.100 | 0.781 | — | — | — |
| OpenADMET-MLM | GINE | InputXGradient | scaffold | 2 | 200 | 0.598 | 0.470 | 0.421 | 0.946 | 0.461 | 0.995 | -0.376 | -1.138 | 0.782 | — | — | — |
| OpenADMET-MLM | GINE | IntegratedGradients | random | 0 | 200 | 0.545 | 0.413 | 0.457 | 0.887 | 0.395 | 1.000 | -0.637 | -2.809 | 0.776 | — | — | — |
| OpenADMET-MLM | GINE | IntegratedGradients | random | 1 | 200 | 0.532 | 0.412 | 0.489 | 0.905 | 0.196 | 0.300 | -0.215 | -0.006 | 0.778 | — | — | — |
| OpenADMET-MLM | GINE | IntegratedGradients | random | 2 | 200 | 0.528 | 0.413 | 0.456 | 0.888 | 0.823 | 1.000 | -1.308 | -4.945 | 0.778 | — | — | — |
| OpenADMET-MLM | GINE | IntegratedGradients | scaffold | 0 | 200 | 0.594 | 0.467 | 0.428 | 0.935 | 0.255 | 0.520 | 0.046 | 0.169 | 0.777 | — | — | — |
| OpenADMET-MLM | GINE | IntegratedGradients | scaffold | 1 | 200 | 0.600 | 0.473 | 0.416 | 0.982 | 0.098 | 0.135 | 0.139 | 0.103 | 0.779 | — | — | — |
| OpenADMET-MLM | GINE | IntegratedGradients | scaffold | 2 | 200 | 0.598 | 0.470 | 0.421 | 0.936 | 0.715 | 0.995 | -0.500 | -1.127 | 0.779 | — | — | — |
| OpenADMET-MLM | GINE | Saliency | random | 0 | 200 | 0.545 | 0.413 | 0.457 | 0.884 | 0.478 | 1.000 | -0.845 | -2.484 | 0.782 | — | — | — |
| OpenADMET-MLM | GINE | Saliency | random | 1 | 200 | 0.532 | 0.412 | 0.489 | 0.908 | 0.224 | 0.300 | -0.191 | -0.031 | 0.780 | — | — | — |
| OpenADMET-MLM | GINE | Saliency | random | 2 | 200 | 0.528 | 0.413 | 0.456 | 0.931 | 0.680 | 1.000 | -1.319 | -4.888 | 0.781 | — | — | — |
| OpenADMET-MLM | GINE | Saliency | scaffold | 0 | 200 | 0.594 | 0.467 | 0.428 | 0.927 | 0.098 | 0.505 | 0.024 | 0.168 | 0.779 | — | — | — |
| OpenADMET-MLM | GINE | Saliency | scaffold | 1 | 200 | 0.600 | 0.473 | 0.416 | 0.951 | 0.019 | 0.135 | 0.133 | 0.094 | 0.781 | — | — | — |
| OpenADMET-MLM | GINE | Saliency | scaffold | 2 | 200 | 0.598 | 0.470 | 0.421 | 0.943 | 0.456 | 0.995 | -0.397 | -1.128 | 0.782 | — | — | — |

### Metric legend
- **acc/auc**: classification test accuracy / ROC-AUC (AUC is the honest signal on imbalanced sets, where accuracy tracks the majority class). **gt_auroc_signed**: localisation ranked by the signed attribution rather than its magnitude. Not direction accuracy: the mask marks where a motif is, not whether it raises or lowers the prediction, so this can read 1.0 with every attribution negative. Blank where the method reports no direction.

**gt_auroc/gt_auprc**: attribution vs ground-truth motif mask (Tier-1 only; chance AUROC = 0.5; below 0.5 = *anti-aligned* with the motif).
- **rmse/mae/r2**: regression test-set error metrics (original units).
- **dir_agree/dir_chance**: weighted sign agreement between attribution and the signed per-atom target, and that cell's own chance baseline — the score earned by giving every atom the molecule's majority sign. Read the *difference*; `dir_agree` alone is not interpretable, and `dir_agree < dir_chance` means the attribution did worse than guessing the majority direction. **dir_rho**: Spearman correlation between the signed attribution and the signed target. Blank on every arm whose labels mark only where a rationale is, which is all of them bar one.
- **motif_top1**: fraction of attribution mass in the single top RDKit motif. **occ_spearman/occ_top1**: occlusion-vs-attribution faithfulness.
- **fid+/fid-**: Fidelity+ (predicted prob/value drop removing salient atoms; higher is better) / Fidelity- (removing non-salient; lower is better). **ece**: test-set expected calibration error (temperature-scaled).
