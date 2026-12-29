# RATIONALE_USE.md — does the model actually read the ground truth?

Faber et al. (KDD 2021) argue that scoring attributions against a known
rationale misleads when the trained model did not use that rationale: a
low GT AUROC would then be a fact about the model, not the explanation.
This is testable. Occlude the ground-truth substructure; if the
prediction collapses, the model *is* using it.

- molecule-model evaluations where the model reads the ground truth: **2703**
- molecule-model evaluations where it does not (Faber applies): **2328**
- distinct molecules behind those 5031 evaluations: **1,330**
- mean GT AUROC when the model reads it: **0.787** (over 7166 attribution records)
- mean GT AUROC when it does not: **0.697** (over 5343 attribution records)

The unit above is a molecule-model evaluation, not a molecule. Reliance
depends on the model and the mask, not on the attributor, so however many
attributors scored a molecule under one model it counts once, at the
median reliance over its records. The same molecule under a different
backbone, split or seed is a separate evaluation, which is why 5031
evaluations rest on 1,330 distinct molecules. GT AUROC is a property of an
attribution, so the two means are over records. 2 dataset(s) are excluded because
occlusion does not move the prediction there, which makes reliance a
ratio of noise to noise; on 51 evaluation(s)
the arms disagree about reliance despite sharing a model and a mask,
which means an arm was scored against a different predictor.

Those disputed evaluations are resolved at the median, which does not
establish that the arms scored the same predictor. Dropping them entirely
bounds what they can be worth: the rate is 53.7% over all 5031 evaluations, and between 53.3% and 54.3% over the 4980 that are undisputed, a swing of at most 1.0 points.

## The number that answers the objection

**1316** attributions (0.184 of the 7166 measured where the model demonstrably reads the ground truth) are anti-aligned with it. On those, no appeal to an alternative rationale explains the result: the attribution misdescribes a model that is measurably dependent on the substructure the attribution ranks lowest: masking that substructure's features collapses the prediction. That is dependence under this occlusion operator, not proof of use.