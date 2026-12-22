# Pre-registered test 3: the matched-pair key under scaffold shift

Executes `results/PREREGISTRATION_mmp_shift.md`. Signal `fidelity_ratio`, candidate `faith_drop_only`, target the absolute drop in pair-level key AUROC, one-tailed Spearman in the positive direction, p < 0.05.

## Outcome

**VOID.** The validity gate failed on LogD. The pre-registration fixes that a failed gate makes the run void rather than null: the target was not measurable on the control split, so the coefficient computed on it (rho = +0.389, one-tailed p = 0.006578, n = 40) is uninformative in both directions and is reported only so that it is not computed again later and reported as new.

## Validity gate

| endpoint | arms | target-measurable (>= 0.6, control split) | median control lift | both splits | passes |
| --- | --- | --- | --- | --- | --- |
| KSOL | 20 | 20 / 12 required | +0.297 | 20/20 | yes |
| LogD | 20 | 10 / 12 required | +0.096 | 20/20 | **no** |

## Arms

| endpoint | backbone | attributor | AUROC control | AUROC shift | target drop | faith drop | measurable |
| --- | --- | --- | --- | --- | --- | --- | --- |
| KSOL | AttentiveFP | GuidedBackprop | 0.815 | 0.833 | -0.019 | -0.0506 | yes |
| KSOL | AttentiveFP | InputXGradient | 0.694 | 0.764 | -0.070 | -0.1042 | yes |
| KSOL | AttentiveFP | IntegratedGradients | 0.962 | 0.945 | +0.017 | +0.0265 | yes |
| KSOL | AttentiveFP | Saliency | 0.815 | 0.833 | -0.019 | -0.0506 | yes |
| KSOL | GAT | GuidedBackprop | 0.884 | 0.898 | -0.014 | +0.0162 | yes |
| KSOL | GAT | InputXGradient | 0.849 | 0.879 | -0.030 | +0.0274 | yes |
| KSOL | GAT | IntegratedGradients | 0.827 | 0.756 | +0.071 | -0.0185 | yes |
| KSOL | GAT | Saliency | 0.869 | 0.859 | +0.010 | +0.0330 | yes |
| KSOL | GCN | GuidedBackprop | 0.782 | 0.841 | -0.059 | -0.0743 | yes |
| KSOL | GCN | InputXGradient | 0.734 | 0.779 | -0.045 | -0.0720 | yes |
| KSOL | GCN | IntegratedGradients | 0.687 | 0.718 | -0.031 | -0.1473 | yes |
| KSOL | GCN | Saliency | 0.780 | 0.822 | -0.042 | -0.0935 | yes |
| KSOL | GINE | GuidedBackprop | 0.969 | 0.840 | +0.128 | -0.0301 | yes |
| KSOL | GINE | InputXGradient | 0.812 | 0.567 | +0.245 | -0.0826 | yes |
| KSOL | GINE | IntegratedGradients | 0.739 | 0.632 | +0.107 | -0.0845 | yes |
| KSOL | GINE | Saliency | 0.808 | 0.577 | +0.230 | -0.0847 | yes |
| KSOL | MPNN | GuidedBackprop | 0.799 | 0.678 | +0.120 | +0.1290 | yes |
| KSOL | MPNN | InputXGradient | 0.792 | 0.616 | +0.176 | +0.1178 | yes |
| KSOL | MPNN | IntegratedGradients | 0.781 | 0.654 | +0.126 | -0.0712 | yes |
| KSOL | MPNN | Saliency | 0.763 | 0.573 | +0.190 | +0.1072 | yes |
| LogD | AttentiveFP | GuidedBackprop | 0.638 | 0.652 | -0.014 | -0.0443 | yes |
| LogD | AttentiveFP | InputXGradient | 0.607 | 0.612 | -0.005 | -0.0301 | yes |
| LogD | AttentiveFP | IntegratedGradients | 0.606 | 0.645 | -0.038 | -0.0751 | yes |
| LogD | AttentiveFP | Saliency | 0.638 | 0.652 | -0.014 | -0.0443 | yes |
| LogD | GAT | GuidedBackprop | 0.563 | 0.525 | +0.038 | +0.0191 | no |
| LogD | GAT | InputXGradient | 0.595 | 0.505 | +0.089 | +0.0178 | no |
| LogD | GAT | IntegratedGradients | 0.564 | 0.568 | -0.003 | +0.0450 | no |
| LogD | GAT | Saliency | 0.622 | 0.542 | +0.080 | +0.0184 | yes |
| LogD | GCN | GuidedBackprop | 0.594 | 0.488 | +0.107 | -0.0635 | no |
| LogD | GCN | InputXGradient | 0.460 | 0.436 | +0.024 | -0.0154 | no |
| LogD | GCN | IntegratedGradients | 0.704 | 0.563 | +0.142 | +0.0338 | yes |
| LogD | GCN | Saliency | 0.538 | 0.474 | +0.064 | -0.0617 | no |
| LogD | GINE | GuidedBackprop | 0.576 | 0.479 | +0.098 | +0.0617 | no |
| LogD | GINE | InputXGradient | 0.604 | 0.487 | +0.116 | +0.0974 | yes |
| LogD | GINE | IntegratedGradients | 0.709 | 0.670 | +0.039 | +0.0417 | yes |
| LogD | GINE | Saliency | 0.625 | 0.502 | +0.124 | +0.1125 | yes |
| LogD | MPNN | GuidedBackprop | 0.482 | 0.530 | -0.048 | -0.0272 | no |
| LogD | MPNN | InputXGradient | 0.528 | 0.534 | -0.006 | +0.0110 | no |
| LogD | MPNN | IntegratedGradients | 0.678 | 0.667 | +0.011 | -0.0426 | yes |
| LogD | MPNN | Saliency | 0.557 | 0.569 | -0.012 | +0.0049 | no |

## What this is not

The key labels the atoms that *caused one measured difference*, not the atoms that matter to the property in general: a matched pair's unchanged core may be essential and merely constant.
MLM CLint is absent because `results/MMP_RECOVERABILITY.md` measured its median control lift at -0.050 and the pre-registration excluded it in advance; it is a measured exclusion, not a silent drop.
GNNExplainer is absent because its node mask is identically zero on these regression checkpoints, so it ranks nothing.

