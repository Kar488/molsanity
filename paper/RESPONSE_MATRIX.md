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

## R1.5 — Recompute the selection table from seed-labelled results

**Status: resolved for the recomputation itself; the manuscript text correcting
it is still owed.**

The manuscript says Table~\ref{tab:selection} "cannot be recomputed this way,
because the records behind it predate that layout and record no seed at all".
That is true of *that table's own records root* and false as a claim about the
question. A fully seeded root already sits at `results/artifacts/selection` and
covers the **identical ten cell families** — five datasets on GINE, both splits,
three seeds each — with the same eligible molecule counts (MUTAG 58
in-distribution, 53 under scaffold shift, 200 elsewhere) and a seven-attributor
pool. The reviewer's request therefore needs **no new compute at all**. It needed
the table generated from the other root, which
`scripts/selection_table_by_seed.py` now does; it trains nothing.

`results/SELECTION_BY_SEED.md` and `results/selection_by_seed.json`:

- The **ground-truth-best attributor is stable across seeds in only 4 of 10
  families.** The answer key's own verdict about which attributor wins moves when
  nothing changes but initialisation.
- Each ranking metric's top pick is stable in 2–3 of 10 families
  (`occ_spearman` 2, `fidelity_plus` 2, `characterization` 3).
- Uncertainty is reported at the family level. Ten families with three seeds is
  thirty trained models, not ninety independent experiments: selections inside a
  family share a dataset, a split and an eligible-molecule pool, and the seeds
  share everything but initialisation. No aggregate here uses the
  (family × seed × metric) count as a denominator.

On the reviewer's related point about confusing failure to reject with proof of
no effect: the seeded passage already in the manuscript does the harder version
of this correctly — it declines to quote its own significant count as the cost,
because a majority of those have a median paired gap of exactly zero, and reports
a smaller defensible figure instead. That passage stands.

**Still owed:** the manuscript's impossibility claim must be replaced with this
result, and the new numbers wired through macros rather than quoted by hand.

## R1.6 — Predictive performance as a confounder

**Status: unresolved. Two attempts, both flawed, in opposite directions.**

*First attempt (withdrawn).* Five backbones on one dataset, accuracy ~
localisation rho = +0.667, concluding the backbone claim was confounded. Five
points in which accuracy and architecture are perfectly confounded; within
SynthMotifs over its 22 cells the same relationship is +0.038.

*Second attempt (also insufficient).* `scripts/backbone_matched.py` over 142
cells. The within-dataset correlations stand: median rho **−0.037** for accuracy
and **−0.071** for calibration, so neither explains localisation within a
benchmark. **The matched-pair conclusion does not stand**, for three reasons found
on independent check:

- **All 20 matched pairs use IntegratedGradients**, across four datasets. The
  panel collapsed to one method and I did not report it.
- **Matching is on seed means, not checkpoints.** `acc` is a three-seed mean with
  `acc_sd` up to 0.047, so cells can match within 0.02 on the mean while their
  individual models sit far apart. The largest surviving contrast (GAT vs MPNN,
  MUTAG scaffold, 0.824 vs 0.837) is not reliably matched.
- **Nothing held the predicted class fixed**, so "the same molecules" does not
  mean the same prediction is being explained.

**What it needs:** per-checkpoint accuracy and calibration rather than seed means,
the predicted class fixed per molecule, and more than one attributor — i.e.
re-deriving from per-seed records rather than the pooled table. Recorded in
TASKS.md.

## R2.9 — Audit punch list for the rewrite

**Status: audited; nothing applied to the body, by the authors' instruction to
leave it untouched until the rewrite.** Each item below names the location, the
defect and the evidence, so the rewrite can consume it directly.

**Already fixed, verified this pass.** The three defects review named by number
are gone from the body and are now macro-driven, with no stray literals: the
faithful-but-wrong figure is stated as a count over a named denominator rather
than a bare percentage; `0.388`, `0.797` and `0.641` appear nowhere as literals;
and "atom removal" has zero occurrences against one for feature masking, so the
operator is described as what it is.

**1. "Cell" is defined two incompatible ways.** `paper/body.tex:22`, `:95` and
`:299` define a cell as **(dataset, backbone, attributor, split)**, a 4-tuple, and
that is what the counts follow — `\nGtCells{}` = 142 is built from result rows
that each carry an `attributor` field. But the formal definition at `:491` is
`c = (D, f_theta, pi)`: dataset, backbone and split, with the attributor set
ranging *within* the cell. The selection analysis needs the 3-tuple, because one
selects among attributors inside a cell. So one word denotes two different units,
and the section that does the statistics silently redefines it. This is the noun
family review asked to be made consistent, and it is not cosmetic: the two
readings differ by roughly the number of attributors.

**2. The faithful-but-wrong rate invites the wrong denominator.**
`paper/body.tex:1172–1178` reads: of the 142 cells, **33** are anti-aligned, and
**13 of those** are also positively faithful — then states two lines later that the
13 is taken over the **116** responsive cells. The 13 is genuinely a subset of the
33, so no sentence is false, but a reader computing 13/33 = 39.4% is using a
denominator the numerator was not computed over. Anti-aligned **and** responsive is
**31**, giving **41.9%**. A macro `\nAntiAlignedResponsive{}` = 31 is now generated
for the rewrite to use. As with the congeneric counts, the error understates the
paper's own finding.

**3. The four real-key routes still need one consistent account.** The two figure
captions were reconciled earlier. The body still describes the MMP-ADME, SoM,
activity-cliff and congeneric routes in separate places without a single statement
of what each yielded, which is what makes the "no real dataset carries per-atom
labels" phrasing keep resurfacing. `results/key_taxonomy.json` now provides the
table that account should be built from.

**4. Two claims the new results weaken, left standing at the authors'
instruction.** The fingerprint split rule's leakage advantage (R1.4) and any
absolute leakage figure, which is a statement about 80/10/10 only. Both are
recorded in LIMITATIONS.md and must be reconciled in the rewrite.

**Unresolved:** the "cells vs cell-runs vs arms" usage counts (16 "cell-run", 6
"cell run", 159 "cells", 165 "arms") have not been individually adjudicated —
only the definitional contradiction above has. That adjudication belongs to the
rewrite, where the nouns will be rewritten anyway.

## Items not yet started

R1.1 (benchmark coverage taxonomy: planted rationales vs chemically motivated
proxies vs experimentally derived atom labels, and whether each real label
relates to the exact property predicted), R2.7 and R2.8 (rewrite from a blank
outline, and rebuild figures and tables around the three questions).

R1.4's remainder: the matched fingerprint-split comparison is running.

R1.6's remainder: matching on a common performance band, and separating
implementation differences from architecture.
