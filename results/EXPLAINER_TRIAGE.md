# The modern explainers review asked about: what is usable here, and why

**2026-12-26.** Review named five methods — CF-GNNExplainer, RCExplainer, GSAT,
GFlowExplainer and MAGE — asked that compatible reproducible implementations be
selected, and asked that exclusions be justified scientifically. This file
records the triage. `scripts/explainer_triage.py` produces the machine-readable
half (`results/explainer_triage.json`); the judgements below are the part a
script cannot settle, each tied to the evidence it rests on.

## Probe results

| method | on PyPI | graph-level entry point | imports bare | imports with our shim |
| --- | :-: | :-: | :-: | :-: |
| CF-GNNExplainer | no | yes | no | no |
| RCExplainer | no | yes | no | **yes** |
| GSAT | **wrong package** | yes | no | no |
| GFlowExplainer | no | yes | **yes** | yes |
| MAGE | no | not present | — | — |
| GraphCFE *(not asked for)* | — | yes | **yes** | yes |

## Two findings that change the shape of the answer

**Four of the five are implemented in GraphFramEx**, which this paper already
benchmarks against in its related-work matrix. Its `explainer/` tree carries
`cfgnnexplainer.py`, `rcexplainer.py`, `gsat.py` and `gflowexplainer.py`, each
with an `explain_*_graph` entry point for graph classification. Wrapping those is
consistent with this project's rule against reimplementing published methods;
writing our own CF-GNNExplainer would break it. The honest-sounding exclusion
"no maintained implementation exists" would have been false.

**The PyPI package named `gsat` is not GSAT.** It is *General Small RNA-seq
Analysis Tool*, by a different author, for sequencing data. Installing it on the
strength of the name would have produced a comparison against unrelated software,
and the failure would have been silent, because the import would have succeeded.
The probe therefore records package *identity*, not just availability.

## Per-method verdict

**GFlowExplainer and GraphCFE — usable now.** Both import unmodified against
this environment's PyG and torch. GFlowExplainer needs `gym`, which installs
from PyPI without incident. These are the two to integrate first.

**RCExplainer — usable with a dependency shim, which is written and tested.** It
needs `torch_scatter`, which cannot be built here: the C++ sources compile and the
wheel step then dies on `AttributeError: install_layout`, an attribute modern
setuptools removed, and pinning setuptools below 69 does not restore it. But
GraphFramEx's whole `explainer/` tree needs exactly two symbols from that
package, and PyG 2.x scatters natively, so `molsanity/compat/scatter_max.py`
provides `scatter_max` and `scatter_add` over `torch_geometric.utils.scatter`.
With it registered, `explainer.rcexplainer` imports.

The shim is validated rather than assumed: `_selftest` brute-forces the same
answers with a Python loop over randomised segmentations, and `install()` runs it
before registering, so a successful import has been checked. `scatter_max`
returns `(values, argmax)` and RCExplainer uses the argmax at all three of its
call sites, so returning values alone would have been quietly wrong rather than
loudly absent. `tests/test_scatter_shim.py` pins the empty-segment convention
(-1, distinguishable from a legitimate argmax of 0), the tie-break, negative
values, and the rule that installing never shadows a real `torch_scatter`. A
multi-dimensional `scatter_max` raises `NotImplementedError` instead of guessing
at semantics inside someone else's algorithm.

**GSAT — excluded, on two independent grounds.**

*Technical:* it needs `segment_csr` as well, a CSR-format segment reduction whose
contract we would be guessing at. A subtly wrong shim inside a published method is
worse than an honest exclusion, so the shim stops at the two symbols it can
validate.

*Scientific, and the one that would stand even if the import worked:* GSAT is not
post hoc. Its `GSAT(nn.Module)` takes a classifier and an extractor and trains
them jointly — its loss combines prediction with an information constraint, and
the classifier is called as `clf(..., edge_atten=edge_att)`, so the backbone must
be instrumented to accept per-edge attention at every layer. This project's
backbones are not, and more importantly the audit scores attributions **against a
given trained checkpoint**. A GSAT run would produce explanations of a *different
model*, trained under a different objective. Comparing those with the other
methods' explanations of our checkpoints would confound the explainer with the
model — exactly the confounder R1.6 asks us to separate. Its README's
`from_scratch: false` option does not resolve this, as it still fine-tunes under
the GSAT objective.

**CF-GNNExplainer — excluded, implementation-blocked in both available forms.**
GraphFramEx's port imports `from code.utils...`, and `code` is a Python standard
library module, not a package, so the import cannot resolve without shadowing the
standard library — an upstream naming collision rather than a configuration
problem. The authors' own repository (`a-lucic/cf-gnnexplainer`) is built on
`GCNSynthetic` with a `forward(x, adj)` dense-adjacency signature for **node
classification** on synthetic benchmarks; this work is graph classification on
edge-attributed molecular graphs. Bridging that gap means rewriting the
perturbation machinery, which is reimplementation, not wrapping.

**MAGE — the exclusion below was wrong and is withdrawn. 2026-12-26.**

~~MAGE is a **model-level** explainer: it generates motifs characterising what a
trained model responds to in general, not a per-atom attribution for a given
molecule. Its repository trains its own target model (`train_target_model.py`).
A single global explanation has no per-molecule score to enter those
comparisons. This is the clearest exclusion of the five.~~

**What was wrong.** I triaged the wrong software. I searched the acronym, found
`ZhaoningYu1996/MAGE`, read that its README trains a target model, and concluded
the method was model-level. That repository's README does not name a paper or
expand the acronym, so it could not be tied to the method under review at all,
and I asserted a scientific verdict on it anyway — calling it "the clearest
exclusion of the five", which made an unsupported claim sound like the most
secure one.

The method review meant is **MAGE, the Myerson–Taylor Structure-Aware Graph
Explainer**, Bui, Nguyen, Nguyen and Ying, *Explaining Graph Neural Networks via
Structure-aware Interaction Index*, ICML 2024 (PMLR 235:4854–4883,
`https://proceedings.mlr.press/v235/bui24b.html`). Its abstract describes using a
second-order Myerson–Taylor index "to identify the most important motifs
influencing the model prediction, both positively and negatively", and calls the
output "subgraph explanations" — i.e. explanations attached to a prediction, not
a single global summary. The ground on which I excluded it does not hold.

**Current status: not triaged.** The proceedings page lists no official code
repository, and the abstract alone does not settle whether the method explains an
existing checkpoint post hoc or needs its own training, which is the question that
decided GSAT. Settling that requires reading the paper and locating an
implementation. Until then MAGE is an open item, not an exclusion, and it is the
one method of the five with no verdict.

## What is not done

Integration. Three methods import; none is wrapped in the audit's uniform
adapter yet. The remaining work is scoped rather than vague: GraphFramEx's
explainers call `model.get_emb`, `model.get_graph_rep`, `model.get_pred` and
`model.edge_emb`, none of which this project's backbones expose. An adapter
supplying those four over the existing backbones is the enabling step, and the
per-explainer argument plumbing follows it.

Until that is done, this file is a triage and not a comparison, and the
manuscript should say so rather than implying a head-to-head that has not been
run.
