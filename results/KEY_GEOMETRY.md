# Where each answer key puts its atoms

**Post hoc.** Not part of any pre-registration and not a hypothesis
test. Each baseline below ranks atoms by a structural property alone
-- no model, no attribution -- and is scored against the key with the
same AUROC code the audit uses. `random` is a control and must land
at chance.

A baseline far below 0.5 means that ranking atoms by that property
puts the key's atoms last, so an attributor which concentrates there
will score below chance on this key whatever it has found.

That is a possible explanation for a low score, not a licence to
discount one. Read the synthetic rows before using geometry to excuse
anything: where a synthetic key is as peripheral as a real one and
attributions still localise it well, geometry is not sufficient to
depress a score, and a low score on the real key has to be explained
some other way.

| key | kind | mols | labelled | in ring | in_ring | degree | centrality | peripherality | random |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ActivityCliff | real | 2122 | 6.6% | 1.6% | 0.128* | 0.178* | 0.146* | 0.854* | 0.497 |
| AZ-SoM | real | 95 | 8.4% | 30.1% | 0.303* | 0.403* | 0.403* | 0.597* | 0.487 |
| MUTAG | synthetic | 188 | 24.4% | 0.0% | 0.034* | 0.282* | 0.114* | 0.886* | 0.494 |
| SynthMotifs | synthetic | 1000 | 16.7% | 100.0% | 1.000* | 0.786* | 0.254* | 0.746* | 0.498 |
| FluorideCarbonyl | synthetic | — | — | — | — | — | — | — | *DatasetBlocked: FluorideCarbonyl requires GraphXAI's FluorideCarbonyl, which is not importable (No module named 'graphxai'). GraphXAI's published wheel omits its subpackages; install from a source checkout. Skipping and logging.* |
| MolMotif | synthetic | 453 | 21.3% | 74.0% | 0.529* | 0.458* | 0.300* | 0.700* | 0.506 |
| MolMotifHard | synthetic | 500 | 28.5% | 9.9% | 0.297* | 0.459* | 0.309* | 0.691* | 0.494 |

`labelled` is the mean share of a molecule's atoms the key marks.
`in ring` is the mean share of the *labelled* atoms that sit in a
ring. A `*` marks a baseline whose 95% interval excludes chance.

## Measured localisation beside the baselines

The mean `gt_auroc` each attributor actually achieved on a key, next
to that key's structural baselines. An attributor whose score sits on
a baseline has not been shown to *be* that baseline -- these are means
over cells, not a comparison of the rankings themselves, which would
need the per-atom attributions and those are not persisted. It is a
coincidence worth naming and not more than that.

**AZ-SoM** (250 cells from `/home/user/som_run`)

| attributor | cells | mean gt_auroc | key's in_ring baseline |
| --- | ---: | ---: | ---: |
| GNNExplainer | 50 | 0.308 | 0.303 |
| GuidedBackprop | 50 | 0.526 | 0.303 |
| InputXGradient | 50 | 0.532 | 0.303 |
| IntegratedGradients | 50 | 0.538 | 0.303 |
| Saliency | 50 | 0.545 | 0.303 |

**ActivityCliff** (250 cells from `/home/user/cliff_run`)

| attributor | cells | mean gt_auroc | key's in_ring baseline |
| --- | ---: | ---: | ---: |
| GNNExplainer | 50 | 0.179 | 0.128 |
| GuidedBackprop | 50 | 0.437 | 0.128 |
| InputXGradient | 50 | 0.452 | 0.128 |
| IntegratedGradients | 50 | 0.463 | 0.128 |
| Saliency | 50 | 0.452 | 0.128 |
