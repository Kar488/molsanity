# Point-by-point response matrix

Status of each substantive concern from the two Journal of Cheminformatics
reviews, against the committed code and results. Reviewer comments are
paraphrased at the same redaction level as `paper/REVIEWS.md`: no names, no
quotations. See `tests/test_reviews_redaction.py`.

Each item is **resolved**, **partially resolved** or **unresolved**. An item is
resolved only when the manuscript, a committed result and the code all agree.
Nothing here is marked resolved because an experiment was added; an added
experiment that does not change what the manuscript claims resolves nothing.

---

## R2.9 — Reconcile every statement with the committed results

**Status: partially resolved.** Three errors the reviewer named by example are
fixed and verified. The full sweep of every remaining statement is not done;
see *Unresolved* below.

### 9a. The 53.7% denominator — RESOLVED

The reviewer is right, and the error is larger than their example states.

`scripts/validity_gate.py::survival` deduplicates on
`(dataset, backbone, split, graph_id)`. Its own docstring says reliance is a
property of `(molecule, model)`. A molecule run under five backbones and two
splits therefore contributes **ten** rows. Measured directly from the committed
audit records:

| quantity | value |
| --- | ---: |
| rows (the reported total) | 5,031 |
| distinct `(dataset, graph_id)` | **1,330** |
| backbones per dataset | 5 on MUTAG, MolMotif, MolMotifHard, SynthMotifs; 1 on Benzene, FluorideCarbonyl |
| splits per dataset | 2 on all six |

The abstract and `body.tex` both called the 5,031 figure *molecules*, which
overstates the sample **3.8×**.

The unit itself is correct and is not being changed: validity belonging to the
benchmark–model pair rather than to the benchmark is precisely this section's
claim, so the pairing is the thing to count. What was wrong was the label.

- Abstract now reads "53.7% of 5,031 molecule–model pairs".
- `body.tex` §benchmark-validity states the unit explicitly and gives the
  distinct count alongside it.
- New macro `\nGateDistinctMolecules` (1,330) generated in
  `paper/figs/make_tables.py`, with a comment recording why both numbers ship.

### 9b. 0.388 versus 0.797 — RESOLVED

The reviewer is right. The abstract paired `\cliffOtherBackboneLo` (0.388, the
**pooled** mean of the weakest backbone over all five targets) with
`\cliffBestTargetHi` (0.797, AttentiveFP on **CHEMBL214_Ki alone**). A pooled
minimum against a single-target maximum inflates the contrast.

The matched pooled comparison, both over all five targets and gradient
attributors only, is **0.388 (MPNN) versus 0.641 (AttentiveFP)** — the figure
the reviewer names. The abstract now uses `\cliffBestBackboneMean` and says
*pooled* explicitly. `\cliffBestTargetHi` is no longer cited anywhere in the
manuscript.

The claim does not weaken: 0.388 against 0.641 is still the same molecules, the
same attributors and the same key, with only the backbone changed.

### 9c. "Atom removal" is feature masking — RESOLVED

The reviewer is right. `molsanity/audit/rationale.py::rationale_use` calls
`_batched_masked_logits(model, data, masks, baseline=baseline)` with **no
`removal` argument**, so it takes the default `removal="zero"`. Per
`molsanity/audit/occlusion.py`, that zeroes a node's input features; the atom
remains in the graph, still passes messages, and still occupies a slot in the
pooled readout. The module implements a stronger `removal="delete"` which severs
incident edges, and the gate does not use it.

The manuscript described this as *removing* atoms. Both the abstract and
`body.tex` now say masking, and `body.tex` states what masking does and does not
do and notes explicitly that it is weaker than deletion.

This matters beyond wording: the inert-operator defect the paper itself
documents is a direct consequence of `"zero"` being weak on topology-carried
labels, so calling it removal obscured the paper's own mechanism.

### Unresolved within R2.9

- A statement-by-statement reconciliation of the remaining manuscript against
  the committed results has **not** been run. Three errors were found in the
  three places a reviewer happened to look, in a manuscript that had already
  passed an audit sweep (task #10) and a 0.774-macro test suite. The base rate
  implied by that is not reassuring and the sweep should be treated as owed, not
  as likely-clean.
- The AI-use declaration is **not** written.
- "Fix contradictions about real molecular reference labels" is not yet
  addressed; the four real-key routes and their fates are stated across
  `RESULTS.md` and `LIMITATIONS.md` but have not been reconciled into one
  consistent account in the manuscript.

---

## Items not yet started

R1.1 (benchmark coverage taxonomy), R1.2 (CF-GNNExplainer, RCExplainer, GSAT,
GFlowExplainer, MAGE; structural and random baselines), R1.3 (native edge
attributions; signed contributions separate from localisation), R1.4
(fingerprint-cluster sensitivity with an independent similarity measure), R1.5
(recompute selection tables by seed; correct the 450-comparison independence
claim), R1.6 (predictive performance as a confounder), R2.7 (rewrite from a
blank outline), R2.8 (rebuild figures and tables).

**Unresolved**, all of them. R1.2 is partly addressed only in that GraphGPS now
has a matched five-target panel (`results/gps_posthoc.json`), which was run
before this assignment arrived and is reported as post hoc.

One correction to how R1.1 was previously handled in this project: the
reviewer's instruction not to treat a null result on an unsuitable reference as
evidence that the method fails is a concern the manuscript already half-meets —
the void/null distinction and the suitability check exist for exactly that — but
the abstract's "three pre-registered tests return no confirmation" is still
stated before any suitability caveat reaches the reader.
