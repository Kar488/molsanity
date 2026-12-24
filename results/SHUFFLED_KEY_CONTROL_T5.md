# Shuffled-key control — AttentiveFP on CHEMBL264_Ki

**Post hoc. Not part of Pre-registration 6.** Computed by
`scripts/shuffled_key_control.py` after the sweep returned
NOT CONFIRMED. No number here enters the pre-registered result.

Each attribution is computed once and scored against the real key
and against 20 keys whose labelled positions are
permuted within each molecule, preserving the number of labelled
atoms. Only the identity of the labelled atoms changes.

- split: `random`, epochs 150, model seed 0, permutation seed 0
- ordering accuracy 0.737 (73/99 pairs retained), 146 graphs scored

| attributor | real key | permuted mean | permuted range | perms >= real | empirical p |
| --- | ---: | ---: | --- | ---: | ---: |
| IntegratedGradients | **0.472** | 0.506 | 0.480–0.545 | 20/20 | 1.000 |
| InputXGradient | **0.465** | 0.506 | 0.454–0.540 | 19/20 | 0.952 |
| Saliency | **0.524** | 0.501 | 0.463–0.525 | 2/20 | 0.143 |
| GuidedBackprop | **0.524** | 0.504 | 0.458–0.540 | 5/20 | 0.286 |

The empirical p is one-sided with the conventional +1 correction, so its floor at 20 permutations is 0.048. It cannot go below that and a value at the floor means only that no permutation matched the real key, not that the effect is significant at any smaller level.

## What a collapse does and does not establish

A collapse to chance rules out the artefact this control was built for: an attribution that scores well by tracking some structural property the mask also tracks would keep scoring well when the labels move, because the property does not move. It does **not** prove the model uses the labelled atoms. Permuting destroys the labelled atoms' structural position as well as their identity, so a collapse is equally consistent with the attribution tracking nothing fixed at all.

It is also run on the strongest arm by design. An artefact is easiest to expose where the signal is largest, so a collapse here is more informative than a collapse on a weak arm — and a *failure* to collapse here would have been decisive against the whole AttentiveFP result.
