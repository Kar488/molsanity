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
| MAGE | no (official repo `ngocbh/MAGE`) | n/a (not in GraphFramEx) | not probed | not probed |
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

**Triaged properly from the paper, 2026-12-26. The verdict reverses: MAGE is one
of the *more* compatible methods of the five, not the clearest exclusion.**
Evidence is from the published PDF, quoted.

*Post hoc, and black-box.* The paper divides the field explicitly: "White-box
explainers ... typically necessitate access to a model's internal structures or
gradients. In contrast, black-box explainers ... only require querying the
model's output; hence they are more versatile and applicable to a broader range
of architectures." MAGE is in the second camp — the abstract opens on "the
Shapley value ... for interpreting black-box machine learning models". It needs
forward passes and nothing else: no gradients, no embeddings, no instrumented
backbone, no retraining. That makes it **more** compatible with auditing an
existing checkpoint than GSAT, which was excluded precisely because it retrains.

*Per-instance.* Section 5 presents "a permutation-based sampling algorithm to
compute the Myerson-Taylor index **for a given graph input**". The explanation is
attached to one graph, not to the model as a whole. My earlier claim was the
opposite of what the paper says.

*It produces the quantity this audit needs.* The index attributes "the node
values and the interaction values among nodes", so per-node scores exist before
any motif is selected, and per-atom scores are what the localisation metrics
consume.

*Official implementation:* `https://github.com/ngocbh/MAGE/`, stated in the paper.
The proceedings landing page lists none, which is how I came to search the
acronym and land on an unrelated repository.

*Evaluated on datasets this audit already runs*, including MUTAG, Mutagenicity,
Benzene and BA-2Motifs, so a matched comparison would not need a new benchmark.

*The real constraint is cost, and it is the only honest reservation.* The method
evaluates the model over connected subgraphs; the paper's own complexity section
concedes "the number of connected subgraphs is still exponential in |V|", reduced
for sparse graphs and approximated by Monte Carlo sampling. The paper reports
MAGE is "much more query-efficient than other game-based methods", which is a
comparison within that family, not an escape from it. On this project's CPU-only
box the comparable game-theoretic method, SubgraphX, runs at roughly 46–56 s per
molecule. So MAGE belongs in the integration queue with a measured per-molecule
cost attached, not in the exclusions.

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

## Integration outcomes, 2026-12-27

Triage is no longer the whole story for three of these: two are integrated and
running, and one is integrated with defects fixed.

### MAGE -- INTEGRATED, benchmarked

Wrapped in `molsanity/attributors/mage.py` from the authors' repository. Four
compatibility problems were handled in the wrapper rather than by forking their
code (PyG's renamed `subgraph` module; an image masker pulling torchvision; the
`more-itertools`, `shap`, `scikit-image` and `cvxpy` dependencies; and MOSEK).

The MOSEK substitution is the one scientific deviation and is recorded in every
attribution's `meta`. The motif search calls `prob.solve(solver=cp.MOSEK)` with
GUROBI and CPLEX as commented alternatives -- three commercial solvers, none
licensed here. The program is a mixed-integer *linear* program, so its optimum is
a property of the program rather than the solver, and HiGHS is substituted; this
changes time-to-solution and tolerance, not what is optimised.

Result: 45 cells, 0 failed, on 40 held-out molecules across 5 backbones. See
RESULTS.md. The interaction allocation was corrected after the first run (a
symmetric matrix was double-counted) and all five MAGE cells were recomputed; the
values are unchanged because the matrix diagonal is exactly zero, which makes the
two formulas proportional and leaves a rank statistic invariant. Cost is 12--25 s per molecule at 150 samples against ~0.014 s for a
gradient method.

### RCExplainer -- INTEGRATED, with three upstream defects fixed

Wrapped in `molsanity/attributors/rc_explainer.py`. Three problems had to be fixed
before any number from it could be trusted, and they are the reason this entry is
not simply "it imports".

1. **The audited predictor was in the optimizer.** `RCExplainer_Batch` assigns
   `self.model = model`, registering the predictor as a submodule, and
   `get_optimizer` defaults to `scope='all'` -> `self.parameters()`.
   `train_rcexplainer` calls it with no scope. Training the explainer would update
   the model being audited, and nothing downstream would report it.
2. **It was given the ground-truth label**, both to select the per-class head
   (`graph.y[ava_action_batch]`) and inside the reward. An explainer told the right
   answer explains the dataset, not the model.
3. **`rc_explainer.train()` flips the predictor into training mode**, again via the
   submodule, so dropout goes live. This was found by the verification rather than
   by reading: the first checked run had bit-identical weights and buffers and
   still moved its predictions.

A fourth was fixed on 2026-12-27: the label substitution had been applied during
training but not at INFERENCE, so `attribute()` still handed `graph.y` to the
policy, which reads it to choose the per-class head. Every explanation was steered
by the label, and most consequentially on the molecules the model gets wrong.
`RCEXPLAINER_VERSION` 2.

All three are fixed, and the fix is *verified*: the state_dict is hashed and a
probe graph's logits compared before and after training, and a mismatch raises.
Measured on GINE/SynthMotifs -- weights `065b3d95f471c8db` unchanged, predictions
unchanged, mode restored, 123,842 parameters optimised (all the explainer's own).

Not benchmarked. `num_episodes` is hardcoded at 30 upstream and GraphFramEx drives
it at `topk_ratio=1.0`, so each episode performs a full edge-by-edge rollout per
graph: a fit on 54 graphs exceeded 45 CPU-minutes without completing on 4 cores. A
fit on 12 graphs completes in about 20 minutes. Scoring a matrix is therefore out of
reach on this hardware, which is a measured cost rather than a judgement.

### GFlowExplainer and GraphCFE -- UNBLOCKED, not yet wired

Both are distributed through GraphFramEx and were blocked on the same thing
RCExplainer was: the model API (`get_graph_rep`, `get_emb`, `edge_emb`) that
GraphFramEx's reference model implements and MolSanity's backbones do not.
`molsanity/attributors/_graphframex_api.py` now supplies it, verified on all five
backbones. GraphCFE additionally trains a generative model for 4000 epochs per
dataset in GraphFramEx's own driver, which on this hardware is the same cost
problem as RCExplainer.

## GFlowExplainer: integrated, not run, 2026-12-27

`molsanity/attributors/gflow_explainer.py`, `tests/test_gflow_adapter.py`.

**Status: INTEGRATED but NOT BENCHMARKED, on measured cost.** No GFlowExplainer
score is reported anywhere, and none should be quoted from this work.

Four concrete problems in the upstream implementation were found and handled. Each
would have produced a wrong or hung run rather than an error:

1. `gflow_parse_args` ends in `parser.parse_args()` with no argv, so it parses the
   *calling process's* command line. Run from any script with a flag of its own it
   exits with "unrecognized arguments" instead of returning defaults.
2. `create_agent` reads `args.n_input`, which `gflow_parse_args` never defines --
   upstream's own caller patches it in from the dataset afterwards, so the parser's
   defaults are incomplete on their own.
3. `train_agent` calls `torch.autograd.set_detect_anomaly(True)` and never restores
   it. That flag is process-wide: left on, every later backward pass in the process
   runs the anomaly detector.
4. On a sampler-thread failure it calls `pdb.post_mortem`, an **interactive
   debugger**. Unattended, that blocks forever on a closed stdin instead of failing.

Items 3 and 4 are handled by a context manager that restores both on the way out,
including on an exception, and replaces `post_mortem` with a function that raises.
Sampler threads are forced to one, because thread scheduling makes the trajectory
order irreproducible even with the seed pinned.

**Why it is not benchmarked.** Measured on this 4-core CPU container: training did
not complete for **two** graphs within 28 minutes, after the MDP construction was
confirmed instant (<0.1 s for four graphs) and the model adapter's hooks were
confirmed absent from the forward path. The cost is the GFlowNet trajectory sampling
itself. Upstream's own caller trains on up to 500 graphs; at the observed rate that
is days per backbone, and the panel has five.

Against that cost: the only answer key this panel has is the SynthMotifs planted
motif, which a model-blind ring-membership rule already scores at AUROC 1.000. A
benchmark a trivial baseline solves perfectly cannot separate methods, so days of
compute would buy one more number that cannot discriminate. The deferral is on cost
against value, not on the method failing -- it was never run far enough to fail.

What is verified: the wrapper imports, builds its agent, and its safety machinery is
tested (5 tests). What is **not** verified: that a completed training run produces
sensible scores. No fit ever completed.
