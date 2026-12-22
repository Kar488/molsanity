# Attention as an attributor: the R1.4 arm

Run `configs/attention.yaml`, 2026-12-22. Ten cells (five ground-truth
datasets × GAT and AttentiveFP), two splits, three seeds: **60 cell-runs, 60
landed, 0 skipped, 0 failed**. Records at `results/artifacts/attention`.

This arm exists because the first review asked whether the audit covers newer
and architecture-native explainers. Attention weights are the most widely used
architecture-native explanation in molecular property prediction, and they are
very often read as an explanation without being validated against anything.
This arm validates them against a known answer key.

**Why these datasets.** All five carry per-atom ground truth that is certain
rather than inferred: MUTAG's mutagenic fragments, MolMotif and MolMotifHard's
planted motifs, Benzene's rings, FluorideCarbonyl's functional groups. The
question "does the attribution find the atoms that determine the label" has an
exact answer here, which is why a chance-level score is interpretable rather
than ambiguous.

## Result: the models are right and their attention does not say why

| dataset | backbone | split | acc median | GT AUROC median | GT AUROC range |
| --- | --- | --- | ---: | ---: | --- |
| Benzene | AttentiveFP | random | 0.910 | 0.450 | 0.436–0.524 |
| Benzene | AttentiveFP | scaffold | 0.840 | 0.458 | 0.409–0.469 |
| Benzene | GAT | random | 0.960 | 0.563 | 0.544–0.584 |
| Benzene | GAT | scaffold | 0.960 | 0.558 | 0.553–0.603 |
| FluorideCarbonyl | AttentiveFP | random | 0.660 | 0.500 | 0.448–0.520 |
| FluorideCarbonyl | AttentiveFP | scaffold | 0.650 | 0.523 | 0.500–0.549 |
| FluorideCarbonyl | GAT | random | 0.720 | 0.548 | 0.498–0.558 |
| FluorideCarbonyl | GAT | scaffold | 0.790 | 0.546 | 0.505–0.547 |
| MUTAG | AttentiveFP | random | 0.810 | **0.344** | 0.341–0.352 |
| MUTAG | AttentiveFP | scaffold | 0.770 | **0.342** | 0.333–0.342 |
| MUTAG | GAT | random | 0.720 | **0.342** | 0.338–0.481 |
| MUTAG | GAT | scaffold | 0.790 | **0.337** | 0.331–0.342 |
| MolMotif | AttentiveFP | random | 0.980 | 0.451 | 0.443–0.496 |
| MolMotif | AttentiveFP | scaffold | 0.990 | 0.447 | 0.410–0.522 |
| MolMotif | GAT | random | 0.990 | **0.756** | 0.756–0.771 |
| MolMotif | GAT | scaffold | 1.000 | **0.749** | 0.715–0.796 |
| MolMotifHard | AttentiveFP | random | 0.970 | 0.465 | 0.456–0.473 |
| MolMotifHard | AttentiveFP | scaffold | 0.970 | 0.455 | 0.432–0.486 |
| MolMotifHard | GAT | random | 0.960 | 0.509 | 0.495–0.572 |
| MolMotifHard | GAT | scaffold | 0.980 | 0.536 | 0.494–0.564 |

Over all 60 cells: **median accuracy 0.900, median GT AUROC 0.496.** Twenty-eight
of 60 above chance, **7 of 60 at or above the 0.60 floor.**

The MolMotif rows carry accuracy 0.98–1.00 with AttentiveFP attention at
0.447–0.451. The model has effectively solved a task whose answer key is
planted and known, and its attention weights locate that key no better than a
coin toss.

## MUTAG inverts, tightly and on both architectures

Eleven of the twelve MUTAG cells fall between 0.331 and 0.352, with one
excursion to 0.481. Both backbones, both splits, every seed: the attention
weights rank the mutagenic atoms *below* the molecule's other atoms, and the
spread is a few thousandths. A noisy attributor scatters around 0.5; this does
not scatter. It is consistently, reproducibly pointed the wrong way, which is a
finding about what attention is doing on this task rather than a missing
measurement.

## This is not "every attributor fails on these datasets"

That is the obvious objection and the data refuses it. Restricted to **the same
five datasets, the same two backbones, the same two splits and the same three
seeds** — 60 cells per attributor, so like for like:

| attributor | cells | GT AUROC median | min | max | ≥ 0.60 |
| --- | ---: | ---: | ---: | ---: | ---: |
| IntegratedGradients | 60 | 0.839 | 0.011 | 0.997 | 47 |
| GuidedBackprop | 60 | 0.785 | 0.011 | 0.999 | 43 |
| Saliency | 60 | 0.746 | 0.011 | 1.000 | 44 |
| InputXGradient | 60 | 0.719 | 0.002 | 1.000 | 42 |
| PGExplainer | 60 | 0.626 | 0.087 | 1.000 | 32 |
| GNNExplainer | 60 | 0.526 | 0.109 | 0.961 | 24 |
| **Attention** | **60** | **0.496** | **0.331** | **0.796** | **7** |

Attention is last of seven. Head-to-head on identical (dataset, backbone,
split) cells, out of 20 comparisons each:

* IntegratedGradients beats attention **16–4**
* Saliency beats attention **16–4**
* GuidedBackprop beats attention **16–4**
* InputXGradient beats attention **16–4**
* PGExplainer beats attention 13–7
* GNNExplainer beats attention 11–9

So the answer key on these datasets *is* recoverable, by four gradient
attributors, comfortably, on the very same checkpoints. Attention is
specifically uninformative about it.

## What this licenses, and what it does not

**It licenses the claim that attention weights are not a validated explanation
on these five datasets and these two architectures.** A reader who inspects an
attention map here and concludes that the model is "looking at" the highlighted
atoms would be wrong more often than a coin toss on MUTAG, and no better than
one on MolMotif under AttentiveFP.

**It does not license a claim about attention in general.** Two attention-emitting
backbones, five datasets, one pooling rule, one budget. GAT on MolMotif is a
genuine success at 0.749–0.756 and it would be dishonest to average it away:
attention there does find the planted motif. The result is that attention's
agreement with ground truth is erratic across datasets in a way the gradient
attributors' is not, not that attention is always wrong.

**It does not establish why.** Attention is normalised over a neighbourhood and
is one factor in a product; a low weight on an atom does not mean the atom is
unused downstream. That mechanism is a plausible explanation for the
chance-level scores and this arm does not test it.

## Relation to the rest of the audit

The 2026-12-22 matched-pair probe found the gradient attributors' *ranking*
reverses between endpoints (`results/MMP_RECOVERABILITY.md`). This arm is the
same lesson from the other side: a method's agreement with ground truth is a
property of the method **and** the dataset **and** the architecture together,
never of the method alone. An attributor validated once has been validated
once.
