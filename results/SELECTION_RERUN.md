# The selection test, asked once per checkpoint

```
selection test, once per checkpoint, over selection/
  30 (dataset, backbone, split, seed) families
  30 tested, 0 excluded by the chance guard (test AUC <= 0.5)

  78 of 90 per-seed selections pick an attributor the ground truth does not rank best
    of those, 71 survive Benjamini-Hochberg at 0.05 (p <= 0.04551) on the paired ground-truth gap,
    but 19 of them have a median gap of exactly 0 -- significant by rank, no difference on the median molecule.
    51 of 90 selections are both significant and cost at least 0.10 AUROC on the median shared molecule.

  does the verdict survive the seed?
    cell                               tested  agree  gt_best / picks
    Benzene/GINE/random                     3     NO  gt_best=GuidedBackprop|InputXGradient  characterization=SubgraphX  fidelity_plus=GuidedBackprop|InputXGradient  occ_spearman=GuidedBackprop|IntegratedGradients
    Benzene/GINE/scaffold                   3     NO  gt_best=InputXGradient|IntegratedGradients  characterization=IntegratedGradients|SubgraphX  fidelity_plus=GuidedBackprop  occ_spearman=GuidedBackprop
    FluorideCarbonyl/GINE/random            3     NO  gt_best=GuidedBackprop  characterization=GuidedBackprop|IntegratedGradients|SubgraphX  fidelity_plus=IntegratedGradients|SubgraphX  occ_spearman=GuidedBackprop
    FluorideCarbonyl/GINE/scaffold          3     NO  gt_best=GuidedBackprop  characterization=GuidedBackprop|IntegratedGradients  fidelity_plus=GNNExplainer|GuidedBackprop|IntegratedGradients  occ_spearman=GuidedBackprop|SubgraphX
    MUTAG/GINE/random                       3     NO  gt_best=GNNExplainer|IntegratedGradients  characterization=IntegratedGradients|SubgraphX  fidelity_plus=InputXGradient|SubgraphX  occ_spearman=PGExplainer|SubgraphX
    MUTAG/GINE/scaffold                     3     NO  gt_best=GNNExplainer|IntegratedGradients  characterization=InputXGradient|SubgraphX  fidelity_plus=GuidedBackprop|InputXGradient|IntegratedGradients  occ_spearman=GuidedBackprop|IntegratedGradients
    MolMotif/GINE/random                    3     NO  gt_best=GuidedBackprop|InputXGradient|Saliency  characterization=GuidedBackprop|SubgraphX  fidelity_plus=GuidedBackprop|IntegratedGradients|SubgraphX  occ_spearman=IntegratedGradients|SubgraphX
    MolMotif/GINE/scaffold                  3     NO  gt_best=InputXGradient|Saliency  characterization=SubgraphX  fidelity_plus=IntegratedGradients|SubgraphX  occ_spearman=GNNExplainer|GuidedBackprop
    MolMotifHard/GINE/random                3     NO  gt_best=InputXGradient|Saliency  characterization=GuidedBackprop|PGExplainer|SubgraphX  fidelity_plus=GuidedBackprop|InputXGradient  occ_spearman=GuidedBackprop|PGExplainer
    MolMotifHard/GINE/scaffold              3     NO  gt_best=InputXGradient|IntegratedGradients  characterization=GNNExplainer|SubgraphX  fidelity_plus=GNNExplainer|GuidedBackprop  occ_spearman=GNNExplainer|PGExplainer|Saliency

  0 of 10 families with more than one tested seed reach the same verdict at every seed.
  2 of 10 agree even on which attributor the ground truth ranks best, so for the rest
    the thing the selection test is trying to recover is itself a property of the checkpoint.
  families whose pick is the same at every seed, by metric: occ_spearman 2, fidelity_plus 1, characterization 2 (of 10)

does the validity gate make the ground-truth ranking reproducible?
  paired over the 8 families testable under both conditions (reliance > 0.5)
  families whose gt_best is the same at every seed: 2 ungated -> 6 gated
  5 improved, 1 worsened, 1 already stable, 1 unstable either way
  exact McNemar p = 0.219  <-- NOT SIGNIFICANT: a direction, not yet a claim
    improved: Benzene/GINE/random, MUTAG/GINE/random, MUTAG/GINE/scaffold, MolMotifHard/GINE/random, MolMotifHard/GINE/scaffold
    worsened: FluorideCarbonyl/GINE/scaffold
    unstable_both: Benzene/GINE/scaffold
  emptied by the gate (reported, not dropped silently): MolMotif/GINE/random, MolMotif/GINE/scaffold

does the gating result depend on which attributors were in the pool?
  dropped none                     7 arms, paired=8, stable 2 -> 6, +5/-1, p=0.219
  dropped SubgraphX                6 arms, paired=8, stable 2 -> 6, +5/-1, p=0.219
  dropped PGExplainer, SubgraphX   5 arms, paired=8, stable 2 -> 6, +5/-1, p=0.219
  identical across every subset.
```
