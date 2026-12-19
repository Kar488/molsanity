# RATIONALE_USE.md — does the model actually read the ground truth?

Faber et al. (KDD 2021) argue that scoring attributions against a known
rationale misleads when the trained model did not use that rationale: a
low GT AUROC would then be a fact about the model, not the explanation.
This is testable. Occlude the ground-truth substructure; if the
prediction collapses, the model *is* using it.

- molecules where the model reads the ground truth: **2703**
- molecules where it does not (Faber applies): **2328**
- mean GT AUROC when the model reads it: **0.787** (over 7166 attribution records)
- mean GT AUROC when it does not: **0.697** (over 5343 attribution records)

Reliance depends on the model and the mask, not on the attributor, so
a molecule is counted once however many attributors scored it, at the
median reliance over its records. GT AUROC is a property of an
attribution, so the two means are over records. 2 dataset(s) are excluded because
occlusion does not move the prediction there, which makes reliance a
ratio of noise to noise; on 51 molecule(s)
the arms disagree about reliance despite sharing a model and a mask,
which means an arm was scored against a different predictor.

## The number that answers the objection

**1316** attributions (0.184 of the 7166 measured on molecules the model
demonstrably reads the ground truth from) are anti-aligned with it.
On those, no appeal to an alternative rationale
explains the result: the attribution misdescribes a model that is
provably using the substructure the attribution ranks lowest.
