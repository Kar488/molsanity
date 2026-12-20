# The selection test, asked once per checkpoint

```
selection test, once per checkpoint, over selection/
  120 (dataset, backbone, split, seed) families
  120 tested, 0 excluded by the chance guard (test AUC <= 0.5)

  274 of 360 per-seed selections pick an attributor the ground truth does not rank best
    of those, 207 survive Benjamini-Hochberg at 0.05 (p <= 0.03862) on the paired ground-truth gap,
    but 28 of them have a median gap of exactly 0 -- significant by rank, no difference on the median molecule.
    125 of 360 selections are both significant and cost at least 0.10 AUROC on the median shared molecule.

  does the verdict survive the seed?
    cell                               tested  agree  gt_best / picks
    Benzene/AttentiveFP/random              3     NO  gt_best=GNNExplainer|PGExplainer  characterization=IntegratedGradients|PGExplainer  fidelity_plus=IntegratedGradients|PGExplainer  occ_spearman=GNNExplainer|PGExplainer
    Benzene/AttentiveFP/scaffold            3     NO  gt_best=PGExplainer  characterization=IntegratedGradients  fidelity_plus=IntegratedGradients  occ_spearman=GNNExplainer|IntegratedGradients
    Benzene/GAT/random                      3     NO  gt_best=IntegratedGradients  characterization=IntegratedGradients  fidelity_plus=InputXGradient|IntegratedGradients  occ_spearman=GuidedBackprop|IntegratedGradients|PGExplainer
    Benzene/GAT/scaffold                    3     NO  gt_best=IntegratedGradients  characterization=IntegratedGradients  fidelity_plus=IntegratedGradients  occ_spearman=IntegratedGradients|Saliency
    Benzene/GCN/random                      3     NO  gt_best=GuidedBackprop|Saliency  characterization=InputXGradient|IntegratedGradients|Saliency  fidelity_plus=GuidedBackprop|IntegratedGradients|Saliency  occ_spearman=GNNExplainer|GuidedBackprop|IntegratedGradients
    Benzene/GCN/scaffold                    3     NO  gt_best=GuidedBackprop|Saliency  characterization=IntegratedGradients|Saliency  fidelity_plus=InputXGradient|IntegratedGradients|Saliency  occ_spearman=InputXGradient|IntegratedGradients
    Benzene/MPNN/random                     3     NO  gt_best=GuidedBackprop  characterization=IntegratedGradients|Saliency  fidelity_plus=InputXGradient|Saliency  occ_spearman=GuidedBackprop|InputXGradient
    Benzene/MPNN/scaffold                   3     NO  gt_best=GuidedBackprop|IntegratedGradients  characterization=IntegratedGradients|Saliency  fidelity_plus=InputXGradient|Saliency  occ_spearman=InputXGradient|IntegratedGradients
    FluorideCarbonyl/AttentiveFP/random      3     NO  gt_best=GuidedBackprop|InputXGradient  characterization=GNNExplainer|IntegratedGradients  fidelity_plus=GNNExplainer  occ_spearman=GNNExplainer|InputXGradient
    FluorideCarbonyl/AttentiveFP/scaffold      3     NO  gt_best=GuidedBackprop|InputXGradient  characterization=GNNExplainer|InputXGradient|IntegratedGradients  fidelity_plus=GNNExplainer|InputXGradient|IntegratedGradients  occ_spearman=InputXGradient|IntegratedGradients
    FluorideCarbonyl/GAT/random             3     NO  gt_best=IntegratedGradients  characterization=IntegratedGradients|PGExplainer  fidelity_plus=GNNExplainer|IntegratedGradients  occ_spearman=GNNExplainer|IntegratedGradients|PGExplainer
    FluorideCarbonyl/GAT/scaffold           3     NO  gt_best=IntegratedGradients  characterization=IntegratedGradients  fidelity_plus=GNNExplainer|IntegratedGradients  occ_spearman=IntegratedGradients|PGExplainer
    FluorideCarbonyl/GCN/random             3     NO  gt_best=IntegratedGradients|Saliency  characterization=GNNExplainer|IntegratedGradients  fidelity_plus=GNNExplainer|IntegratedGradients  occ_spearman=GNNExplainer|GuidedBackprop|Saliency
    FluorideCarbonyl/GCN/scaffold           3     NO  gt_best=GuidedBackprop  characterization=GuidedBackprop  fidelity_plus=GuidedBackprop|IntegratedGradients  occ_spearman=GuidedBackprop
    FluorideCarbonyl/MPNN/random            3     NO  gt_best=IntegratedGradients  characterization=GNNExplainer|IntegratedGradients  fidelity_plus=GNNExplainer|IntegratedGradients  occ_spearman=InputXGradient|IntegratedGradients|PGExplainer
    FluorideCarbonyl/MPNN/scaffold          3     NO  gt_best=IntegratedGradients  characterization=GNNExplainer|IntegratedGradients  fidelity_plus=GNNExplainer|IntegratedGradients  occ_spearman=InputXGradient|Saliency
    MUTAG/AttentiveFP/random                3     NO  gt_best=PGExplainer  characterization=IntegratedGradients  fidelity_plus=InputXGradient|IntegratedGradients  occ_spearman=InputXGradient|IntegratedGradients
    MUTAG/AttentiveFP/scaffold              3     NO  gt_best=PGExplainer  characterization=InputXGradient|IntegratedGradients  fidelity_plus=InputXGradient|IntegratedGradients  occ_spearman=GuidedBackprop|IntegratedGradients
    MUTAG/GAT/random                        3     NO  gt_best=GNNExplainer|GuidedBackprop|PGExplainer  characterization=InputXGradient|IntegratedGradients|Saliency  fidelity_plus=PGExplainer|Saliency  occ_spearman=InputXGradient|IntegratedGradients|Saliency
    MUTAG/GAT/scaffold                      3     NO  gt_best=GuidedBackprop|PGExplainer  characterization=IntegratedGradients  fidelity_plus=IntegratedGradients  occ_spearman=IntegratedGradients|Saliency
    MUTAG/GCN/random                        3     NO  gt_best=GNNExplainer|PGExplainer  characterization=IntegratedGradients|Saliency  fidelity_plus=GuidedBackprop|InputXGradient|Saliency  occ_spearman=GuidedBackprop|InputXGradient|IntegratedGradients
    MUTAG/GCN/scaffold                      3     NO  gt_best=GNNExplainer|InputXGradient|PGExplainer  characterization=GuidedBackprop|IntegratedGradients  fidelity_plus=GuidedBackprop|InputXGradient|IntegratedGradients  occ_spearman=GuidedBackprop|InputXGradient|IntegratedGradients
    MUTAG/MPNN/random                       3     NO  gt_best=PGExplainer  characterization=GuidedBackprop|IntegratedGradients  fidelity_plus=GuidedBackprop|InputXGradient|IntegratedGradients  occ_spearman=GuidedBackprop|InputXGradient|IntegratedGradients
    MUTAG/MPNN/scaffold                     3     NO  gt_best=GNNExplainer|PGExplainer  characterization=IntegratedGradients|PGExplainer  fidelity_plus=IntegratedGradients|PGExplainer  occ_spearman=GNNExplainer|InputXGradient|IntegratedGradients
    MolMotif/AttentiveFP/random             3     NO  gt_best=InputXGradient|PGExplainer  characterization=GuidedBackprop|IntegratedGradients  fidelity_plus=GuidedBackprop|IntegratedGradients  occ_spearman=IntegratedGradients
    MolMotif/AttentiveFP/scaffold           3     NO  gt_best=IntegratedGradients  characterization=GuidedBackprop|IntegratedGradients  fidelity_plus=GuidedBackprop|IntegratedGradients  occ_spearman=GuidedBackprop|InputXGradient|IntegratedGradients
    MolMotif/GAT/random                     3     NO  gt_best=GuidedBackprop|InputXGradient|Saliency  characterization=GuidedBackprop  fidelity_plus=GuidedBackprop  occ_spearman=GuidedBackprop|IntegratedGradients
    MolMotif/GAT/scaffold                   3     NO  gt_best=InputXGradient  characterization=InputXGradient|PGExplainer  fidelity_plus=GuidedBackprop|InputXGradient  occ_spearman=GuidedBackprop|InputXGradient
    MolMotif/GCN/random                     3     NO  gt_best=InputXGradient  characterization=InputXGradient|PGExplainer  fidelity_plus=IntegratedGradients  occ_spearman=GuidedBackprop|PGExplainer
    MolMotif/GCN/scaffold                   3     NO  gt_best=InputXGradient|IntegratedGradients|Saliency  characterization=GuidedBackprop|InputXGradient|Saliency  fidelity_plus=GuidedBackprop|InputXGradient|IntegratedGradients  occ_spearman=GuidedBackprop|IntegratedGradients|PGExplainer
    MolMotif/MPNN/random                    3     NO  gt_best=GuidedBackprop  characterization=PGExplainer  fidelity_plus=GNNExplainer|IntegratedGradients  occ_spearman=GuidedBackprop|PGExplainer
    MolMotif/MPNN/scaffold                  3     NO  gt_best=GuidedBackprop  characterization=PGExplainer  fidelity_plus=IntegratedGradients  occ_spearman=GuidedBackprop|PGExplainer
    MolMotifHard/AttentiveFP/random         3     NO  gt_best=GuidedBackprop|IntegratedGradients  characterization=IntegratedGradients  fidelity_plus=GuidedBackprop|IntegratedGradients  occ_spearman=GuidedBackprop|IntegratedGradients
    MolMotifHard/AttentiveFP/scaffold       3     NO  gt_best=GuidedBackprop|PGExplainer  characterization=InputXGradient|IntegratedGradients  fidelity_plus=InputXGradient|IntegratedGradients  occ_spearman=GuidedBackprop|InputXGradient
    MolMotifHard/GAT/random                 3     NO  gt_best=GuidedBackprop  characterization=GuidedBackprop|PGExplainer  fidelity_plus=GuidedBackprop|IntegratedGradients  occ_spearman=GuidedBackprop|IntegratedGradients|PGExplainer
    MolMotifHard/GAT/scaffold               3     NO  gt_best=GuidedBackprop  characterization=IntegratedGradients|PGExplainer  fidelity_plus=GuidedBackprop|IntegratedGradients  occ_spearman=IntegratedGradients|PGExplainer
    MolMotifHard/GCN/random                 3     NO  gt_best=Saliency  characterization=InputXGradient|IntegratedGradients  fidelity_plus=IntegratedGradients  occ_spearman=InputXGradient|IntegratedGradients
    MolMotifHard/GCN/scaffold               3     NO  gt_best=GuidedBackprop|Saliency  characterization=InputXGradient|PGExplainer|Saliency  fidelity_plus=InputXGradient|IntegratedGradients|Saliency  occ_spearman=GuidedBackprop|PGExplainer
    MolMotifHard/MPNN/random                3     NO  gt_best=GuidedBackprop|InputXGradient  characterization=GNNExplainer|Saliency  fidelity_plus=GNNExplainer|InputXGradient|Saliency  occ_spearman=IntegratedGradients
    MolMotifHard/MPNN/scaffold              3     NO  gt_best=GuidedBackprop|InputXGradient|Saliency  characterization=IntegratedGradients|Saliency  fidelity_plus=InputXGradient|IntegratedGradients  occ_spearman=GuidedBackprop|IntegratedGradients

  0 of 40 families with more than one tested seed reach the same verdict at every seed.
  20 of 40 agree even on which attributor the ground truth ranks best, so for the rest
    the thing the selection test is trying to recover is itself a property of the checkpoint.
  families whose pick is the same at every seed, by metric: occ_spearman 3, fidelity_plus 8, characterization 11 (of 40)

does the validity gate make the ground-truth ranking reproducible?
  paired over the 29 families testable under both conditions (reliance > 0.5)
  families whose gt_best is the same at every seed: 15 ungated -> 13 gated
  0 improved, 2 worsened, 13 already stable, 14 unstable either way
  exact McNemar p = 0.500  <-- NOT SIGNIFICANT: a direction, not yet a claim
    worsened: FluorideCarbonyl/MPNN/scaffold, MolMotifHard/GCN/random
    unstable_both: Benzene/AttentiveFP/random, Benzene/GCN/random, Benzene/GCN/scaffold, Benzene/MPNN/scaffold, FluorideCarbonyl/AttentiveFP/random, FluorideCarbonyl/GCN/random, MolMotif/AttentiveFP/random, MolMotif/GAT/random, MolMotif/GCN/scaffold, MolMotifHard/AttentiveFP/random, MolMotifHard/AttentiveFP/scaffold, MolMotifHard/GCN/scaffold, MolMotifHard/MPNN/random, MolMotifHard/MPNN/scaffold
  emptied by the gate (reported, not dropped silently): FluorideCarbonyl/AttentiveFP/scaffold, MUTAG/AttentiveFP/random, MUTAG/AttentiveFP/scaffold, MUTAG/GAT/random, MUTAG/GAT/scaffold, MUTAG/GCN/random, MUTAG/GCN/scaffold, MUTAG/MPNN/random, MUTAG/MPNN/scaffold, MolMotif/MPNN/random, MolMotif/MPNN/scaffold

does the gating result depend on which attributors were in the pool?
  dropped none                     6 arms, paired=29, stable 15 -> 13, +0/-2, p=0.500
  dropped SubgraphX                6 arms, paired=29, stable 15 -> 13, +0/-2, p=0.500
  dropped PGExplainer, SubgraphX   5 arms, paired=29, stable 16 -> 14, +0/-2, p=0.500
  NOT invariant: the result depends on the pool and must be reported as such.
```
