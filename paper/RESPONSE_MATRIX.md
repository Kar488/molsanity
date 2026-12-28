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

## Status at a glance

One row per reviewer item, one status each. Where a section below disagrees with
this table, this table is the one that was checked last; conflicting statuses were
consolidated on 2026-12-27, when two items each had two sections asserting different
things.

| item | status | what is still open |
| --- | --- | --- |
| R1.1 benchmark coverage and key provenance | resolved | — |
| R1.2 modern explainers and baselines | **partially resolved** | GraphCFE unwired; GraphGPS panel untouched. The model-blind floor is now measured on a real-molecule key (Benzene, 0.803) as well as the synthetic one, so the comparison is no longer confined to a benchmark a trivial rule solves outright |
| R1.3 native edge attributions | resolved for the planted substrate | no real edge key exists; the per-molecule statistic is still pooled |
| R1.4 split sensitivity and leakage | resolved | — |
| R1.5 selection tables, seeds and uncertainty | **partially resolved** | the clustered re-analysis is done, the registered transfer p is out of the abstract, and the body's confirmation sentence now points at the re-estimate; the 450-comparison uncertainty is quantified but the selection tables are not themselves re-fitted with clustering |
| R1.6 predictive performance as a confounder | **partially resolved** | the matched comparison is now reported in the manuscript, which it was not: median 0.068 AUROC over 66 model pairs matched on accuracy and calibration. The residual gap is still not attributed to a cause |
| R2.7 / R2.8 structure and figures | **partially resolved** | four figures are now built from the questions and the Supporting Information is a separate document; the older figures have not been retired and the page budget is not yet settled |
| R2.9 reconciliation with committed results | **partially resolved** | declaration rewritten 2026-12-27; needs the author's sign-off |

Two things in this file are **not** claims of resolution and should not be read as
such: text marked *Superseded* records what an earlier pass asserted and why it was
wrong, and the "withdrawn attempts" kept on the record are there because they were
reported before being retracted.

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
- The AI-use declaration is written (rewritten 2026-12-27 to stop
  understating the assistant's role) and awaits the author's sign-off.
- "Fix contradictions about real molecular reference labels" is not yet
  addressed; the four real-key routes and their fates are stated across
  `RESULTS.md` and `LIMITATIONS.md` but have not been reconciled into one
  consistent account in the manuscript.

---

### Audit punch list for the rewrite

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

**Resolved 2026-12-27.** All three are now defined in the Notation section, and
"arm" was found to have been defined WRONGLY earlier in this revision -- as a
dataset, when the transfer experiment's 120 arms are 4 datasets x 5 backbones x
6 attributors. See the clustering section. Superseded text: the counts (16 "cell-run", 6
"cell run", 159 "cells", 165 "arms") have not been individually adjudicated —
only the definitional contradiction above has. That adjudication belongs to the
rewrite, where the nouns will be rewritten anyway.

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

## R1.6a — Seed variation and held-out accuracy spread

**Status: partially resolved.** The same seeded root carries per-seed held-out
accuracy, so the confounder can be measured rather than argued about.

Within-family test-AUC spread is **0.293 at worst, 0.008 at the median**. The
worst case is MUTAG under scaffold shift, where three seeds give 0.929, 0.886 and
**0.636** — the last is a checkpoint that barely fits, and a selection made on it
is not evidence about attributors.

The separation the reviewer asks for comes out cleanly, and it does not go the
way a confounding story would predict: **Benzene scores 1.000 test AUC at every
seed and its ground-truth-best attributor still changes** (InputXGradient,
GuidedBackprop, InputXGradient on the random split). Where accuracy is identical
and saturated, the key's verdict still moves. Instability is therefore not an
artefact of uneven model quality, though MUTAG shows the two can compound.

**Still owed:** matching on calibration as well as accuracy, and separating
implementation differences, neither of which this root can answer.

## R2.9d — Numbers with no reproducible provenance

**Status: resolved for every case found; the detection method is now systematic.**

The four errors the reviewers named were all of one kind: a number no code
produced. Rather than fix only those, every numeric literal in `paper/body.tex`
was extracted and classified, separating thresholds, resample counts and
bibliography page ranges from claims. Seventy-eight literals; eight were claims.

**What re-derivation found.** `scripts/congeneric_search.py` was written to
replace a manual ChEMBL search that left no script and no committed source. It
scans every binding activity record for the three sampled targets (56,021,
27,093 and 21,419) with no request cap reached, so it reports counts rather than
lower bounds.

| claim | manuscript | re-derived |
| --- | ---: | ---: |
| EGFR binding assays | 551 | **5,654** |
| VEGFR2 binding assays | 481 | **2,458** |
| PI3K$\alpha$ binding assays | 413 | **1,745** |
| EGFR largest assay | 225 cmpd | **916** |
| VEGFR2 largest assay | 209 cmpd | **647** |
| PI3K$\alpha$ largest assay | 574 cmpd | **574** |
| CHEMBL3706088 compounds | 574 | **574** |
| CHEMBL3706088 pairs/compound | 34.0 | **34.0** |

The two load-bearing numbers held exactly. The three that failed all failed in
the same direction, understating the paper's own argument that congeneric
corpora are abundant: they are four to ten times more abundant than published.
The manuscript now says "thousands" rather than "hundreds" and names
CHEMBL3706088 as the densest rather than the largest, which it is not.

`scripts/fetch_chembl_az.py --manifest` closes the same gap for the three
AstraZeneca assay sizes, which reproduce exactly (4,195 / 1,763 / 744).

**All eleven numbers are now generated as macros** from committed artifacts, so
the manuscript cannot drift from them. The `\cite`d MolFaith figure of roughly
14,000 molecules was checked and is correctly attributed to that work, not
recomputed here, and needs no change.

**Honest limitation.** The original manual filter was never recorded, so it is
not possible to say *why* the published counts were low — only that they are.
The re-derived query is now the definition.

## R2.9c — An accurate AI-use declaration

**Status: unresolved, and it needs the author, not me.**

The manuscript currently says:

> An AI coding assistant was used during software development and manuscript
> preparation. It was not used to generate, select or interpret results: every
> number, figure and table is computed by the released code from the committed
> artifacts. The authors designed the study, verified the analyses and take full
> responsibility for the content.

Two things are wrong with it.

**1. "Not used to ... interpret results" does not match what happened.** The
claim about *generating* results is true and verifiable: every number comes from
the released code over committed artifacts, and that is what the reproduction
section demonstrates. But the interpretive prose in this manuscript — including
the passages arguing what the negative results mean, the "localisation is a
property of the triple" framing, and the sentence explaining why a below-chance
interval is not a sign-convention bug — was drafted by the assistant and then
reviewed and corrected by the author. Saying it was not used to interpret
results is not accurate.

It is also demonstrably a place where review mattered rather than rubber-stamped:
within this project the assistant's interpretations were overturned more than
once by the author pressing on them, and at least three interim readings were
withdrawn after further data. That is a reason to describe the arrangement
accurately, not to hide it.

**2. "Compute for the reported sweep was provided by Google Colab" is going
stale.** Earlier arms ran on Colab; later arms ran on a CPU cloud container; the
fingerprint sweep (R1.4) is running on a local RTX 5090. Once R1.4 is reported
this sentence is simply false and must list all three.

Proposed replacement, **for the author to accept, amend or reject** — this is a
statement the authors sign, so it is not mine to commit:

> **Generative AI disclosure.** An AI coding assistant (Claude Code) was used
> extensively to write the software, to run the reported analyses, and to draft
> the manuscript, including interpretive text. It was not used to generate or
> alter any reported number: every number, figure and table is computed by the
> released code from the committed artifacts (\S\ref{sec:repro}), and the
> pre-registered analyses were fixed before their data existed. The authors set
> the research questions, directed the work, reviewed and corrected the
> interpretations, and take full responsibility for the content.

The compute sentence should become a factual list of the three environments once
the fingerprint arm lands.

## R1.3 — Native edge attributions

**Status: resolved for the planted substrate; no real edge key exists to extend it to.**

`scripts/edge_attribution.py`, `results/edge_attribution.json`, RESULTS.md
("Native edge attributions"), LIMITATIONS.md ("Edge attributions are evaluated on
one planted substrate only").

The audit discarded edge scores entirely: the adapters already carried
`edge_attr` and `edge_attr_signed`, nothing consumed them, and no edge ground
truth was loaded anywhere. The labels existed unread — PyG's `Explanation`
carries `edge_mask` beside the `node_mask` the loader used.

- **Scores preserved, not projected.** 25 cells, 200 graphs, five backbones from
  saved checkpoints.
- **Projection quantified, which is what was asked.** It costs up to 0.683 AUROC
  (AttentiveFP/IntegratedGradients, 0.825 native against 0.142 projected — below
  chance, so inverted rather than blurred) and *improves* the score in 2 of 25
  cells.
- **Signed separated from localisation.** GAT/InputXGradient: 0.881 unsigned,
  0.589 signed.
- **GNNExplainer below chance on edges on all five backbones** (0.327–0.387)
  while reaching 0.70–0.74 at the atom level on the same molecules.

**Resolved 2026-12-26, after two corrections.** The arm now scores 100 held-out
graphs against five checkpoints trained on that exact partition, each verified by
recomputing the hash from the partition digest (5 of 5). GNNExplainer remains
below chance on edges on all five backbones (0.295–0.487) on models that are
98–99% accurate, and projection improves localisation in only 2 of 25 cells. Two
figures are **weaker** than earlier drafts and are corrected rather than replaced:
projection flips a cell from above to below chance in **6 of 25**, not 10, and the
worst projection cost is 0.371, not 0.672 — the earlier numbers were computed on
checkpoints whose training partition was unknown.

The first run of this arm scored graph indices 0–199
with **no split applied**. On SynthMotifs that is **159 training graphs and 17
test graphs** under the random split, and 200 training graphs under the
degenerate scaffold split — so the original table was overwhelmingly a
measurement on molecules the models were fitted to, and was not test evidence.
`scripts/edge_attribution.py` now takes `--split`, refuses a degenerate rule,
and records the partition in the artifact.

**Unresolved:** no real molecular edge key of comparable validity was found, so
this rests on planted labels. Backbone and accuracy are confounded in this arm.
The checkpoint provenance gap is **closed for this arm**: the committed
checkpoints were orphans of a pre-2026-08-03 cache key (which is why one hash
spanned two datasets of different sizes), and the arm now runs against
checkpoints keyed to the partition being scored. It remains open for the 72 other
committed checkpoint files, which no run would serve. See LIMITATIONS.md.

## R1.2 — Modern explainers and baselines

**Status: partially resolved.** Baselines resolved; triage complete; two of the
five named explainers integrated, one benchmarked; the comparison itself still
rests on a key a trivial baseline solves. The sections below are in the order
the work happened: the triage first, then what each verdict became.

*Baselines (resolved).* `molsanity/attributors/baselines.py`,
`scripts/baseline_floor.py`, `results/baseline_floor.json`. Three model-blind
baselines registered as ordinary attributors. The result is a finding, not a
formality: **RingMembership answers SynthMotifs' key at AUROC 1.000** and degree
alone reaches 0.786, because the injected motifs are rings. The molecule-native
keys pass — best baseline 0.526 (MolMotif), 0.493 (MolMotifHard), 0.505
(CrippenLogP). This is the paper's own fourth suitability test applied to its own
benchmark, and recorded in LIMITATIONS.md rather than by dropping the arm.

### The triage, and what each verdict became

*Triage inputs.* `scripts/explainer_triage.py`,
`results/explainer_triage.json`, `results/EXPLAINER_TRIAGE.md`.

- **GFlowExplainer, GraphCFE** — import unmodified.
- **RCExplainer** — imports with `molsanity/compat/scatter_max.py`, a validated
  two-symbol shim over PyG's native scatter, added because `torch_scatter` cannot
  be built here.
- **GSAT** — excluded. Not post hoc: trains classifier and extractor jointly and
  requires `edge_atten` in the backbone forward, so it would explain a different
  model than the checkpoint under audit.
- **CF-GNNExplainer** — excluded. GraphFramEx's port collides with the stdlib
  `code` module; the authors' own repo is dense-adjacency node classification.
- **MAGE** — **my exclusion was wrong and is withdrawn; the verdict reverses.** I
  triaged `ZhaoningYu1996/MAGE`, a repository whose README names no paper, and
  called it model-level — "the clearest exclusion of the five". Read from the
  published paper (Bui, Nguyen, Nguyen, Ying, ICML 2024, PMLR 235:4854–4883),
  MAGE is **post hoc and black-box** — the paper puts black-box explainers as
  those that "only require querying the model's output", needing no gradients,
  embeddings or instrumented backbone — and **per-instance**, computing its index
  "for a given graph input". It attributes "the node values and the interaction
  values among nodes", so it yields the per-atom scores this audit consumes, and
  it ships an official implementation at `github.com/ngocbh/MAGE/` evaluated on
  MUTAG, Mutagenicity, Benzene and BA-2Motifs — datasets already in this panel.
  It is therefore **more** compatible with auditing a fixed checkpoint than GSAT,
  which was excluded for retraining. The one real reservation is cost: the index
  ranges over connected subgraphs, "still exponential in |V|", Monte-Carlo
  sampled, and the comparable game-theoretic method here (SubgraphX) runs at
  roughly 46–56 s per molecule on this CPU box.

*Superseded 2026-12-27.* This section previously closed with "none of the three
importable methods is wrapped in the uniform adapter yet". Two now are; the
current position is the table below, and the one live Unresolved list is at the
end of this section. PyPI package named `gsat` is unrelated software, and installing it on the
strength of its name would have failed silently.

### Integration outcomes, 2026-12-27

Two of the five named explainers are now
integrated and one is benchmarked; the position on each is evidence-based rather
than asserted, and one earlier exclusion has already had to be withdrawn.

| explainer | status | basis |
| --- | --- | --- |
| MAGE | integrated, benchmarked | 45 cells, 0 failed, 40 held-out molecules, 5 backbones |
| RCExplainer | integrated, three upstream defects fixed and verified | weights and predictions provably unchanged by explainer training |
| GFlowExplainer | unblocked, not wired | model-API adapter verified on all five backbones |
| GraphCFE | unblocked, not wired | same adapter; 4000-epoch generative fit per dataset upstream |
| GSAT | excluded | not post hoc: trains classifier and extractor jointly |
| CF-GNNExplainer | excluded | GraphFramEx port imports a package named `code`, colliding with the stdlib; authors' repo is dense-adjacency node classification |

**The benchmark's headline is about the benchmark.** On the planted key, a
ring-membership rule that never consults the model scores **1.000 on every
backbone**, and no attributor beats it anywhere. The comparison therefore
establishes model-dependence and cost, and cannot establish which attributor reads
a model better. Stated as a limitation rather than buried.

**What was fixed in RCExplainer before any number was taken from it**: the audited
predictor was inside the explainer's optimizer (it is registered as a submodule and
`get_optimizer` defaults to `scope='all'`); the ground-truth label was used both to
select the per-class head and in the reward; and `rc_explainer.train()` flipped the
predictor into training mode. All three are fixed and *verified* by hashing the
state_dict and comparing probe logits before and after, with a mismatch raising.


**GFlowExplainer is now wired but deliberately not benchmarked** (2026-12-27). Four
upstream defects were found and handled, two of which would have hung or corrupted an
unattended run: a parser that reads the calling process's command line, a required
argument the parser never defines, a process-wide autograd flag that is set and never
restored, and an interactive debugger opened on a worker-thread failure. Training was
then measured and does not complete for two graphs in 28 minutes on the available
CPU, with the MDP construction and the model adapter ruled out as the cost. No score
is reported. The judgement not to spend days of compute rests on the key, not the
method: the only panel available is one a model-blind rule already answers at AUROC
1.000, so another number on it could not be told apart from that baseline.

**Unresolved**: GraphCFE is not wired; no explainer comparison
has been run on a key a trivial baseline does not solve; and GraphGPS on a matched
panel is untouched.

## R1.4 — Independent similarity measure for leakage

**Status: resolved, and it went against us.**

`scripts/leakage_independence.py`, `results/leakage_independence.json`,
RESULTS.md, LIMITATIONS.md ("The fingerprint split rule does not demonstrably
reduce leakage").

`split_rule_comparison.py` already recorded leakage under both ECFP4 and MACCS
keys; nobody had asked the two columns the question they were collected for. Over
the 15 datasets where both rules are non-degenerate:

- Under **ECFP4**, the kernel the fingerprint rule clusters on, it leaks less in
  **15 of 15** datasets, median advantage **+0.109**, exact sign test
  **p = 6.1e-05**.
- Under **MACCS**, independent, it leaks less in **7** and more in **6**, median
  advantage **+0.010**, **p = 1.0**.
- The advantage **shrinks in all 15** and **reverses sign in 6**.

So the general claim — that this split rule reduces similarity leakage — is not
supported, and the fingerprint rule was added to this paper in response to earlier
review. What survives is narrower: it partitions by a stated reproducible
criterion, and the ECFP4 figures are correct for what they measure.

**Split ratios (resolved).** `scripts/split_ratio_sweep.py`,
`results/split_ratio_sweep.json`. Every leakage number in the manuscript comes
from 80/10/10. Four representative benchmarks were re-split at 80/10/10, 70/15/15,
60/20/20 and 50/25/25 under all three rules: 48 cells, none failed, none
degenerate. The circularity result replicates at every ratio — fingerprint leaks
less in **16 of 16** ECFP4 comparisons and **7 of 16** MACCS comparisons. Leakage
*levels* are strongly ratio-dependent (ESOL scaffold MACCS: 0.386 → 0.093 as
training drops 0.8 → 0.5), so absolute leakage figures are statements about
80/10/10 and need labelling as such. On ESOL under MACCS the scaffold rule leaks
less at all four ratios, so the ECFP4 column has that dataset's ordering backwards
throughout.

**R1.4's matched attribution comparison is now done** (2026-12-27): 51 pairs holding
dataset, backbone, attributor and seed fixed and varying only the split rule, found
on the GPU machine where the sweep had completed. Localisation metrics rise under
the fingerprint rule (GT AUROC median +0.030, lower in 12 of 51) while occlusion
faithfulness falls (Fidelity+ median −0.114, lower in 38 of 51) -- the two families
move in opposite directions. Reported with three limits stated: the arms score
different molecules by construction, the cells are not independent so the
sign-test p values are optimistic, and the medians are small against per-cell
spreads of 0.19--0.24. See RESULTS.md.

**Unresolved:** nothing of R1.4 remains outstanding. The matched attribution
comparison, which this section used to carry as "still running", is the result
immediately above. Neither similarity measure is ground truth, so the leakage
finding retires the general claim without establishing its inverse.

## R1.6b — Matched comparison on comparable-performing models

**Status: partially resolved by a third attempt, after two were withdrawn.**
`scripts/backbone_matched_v2.py`, `results/backbone_matched_v2.json`, built on the
930 records recovered by `scripts/checkpoint_provenance.py`. It matches on
**per-checkpoint** accuracy, pairs backbones within a fixed (dataset, split, seed,
attributor) so the seed is identical on both sides, joins **per molecule on
`graph_id`**, and keeps only molecules where both models predict the same class.
Balanced panel: **432 pairs, 72 per attributor across all six**, five datasets,
median within-pair accuracy gap **0.005**.

- *Conditioning* on comparable accuracy reduces the median localisation gap from
  **0.092 to 0.072**, and **44% of matched pairs still differ by more than 0.10
  AUROC**. Matching on per-checkpoint **ECE** as well (computed from each
  checkpoint's own confidence and correctness rows, since `calibration_linkage` is
  not a calibration metric) leaves it at **0.068** over 396 pairs. An earlier draft
  said accuracy "explains a fifth" of the difference; matching is not an
  identification strategy and that wording claimed a causal decomposition this
  design cannot support.
- **The exemplar:** MolMotif, scaffold, seed 2, PGExplainer, AttentiveFP against
  GAT — accuracy 0.990 vs 1.000, ECE 0.014 vs 0.007, agreeing on 198 of 200
  predicted classes, and mean per-molecule GT AUROC **0.958 vs 0.087** on the 89
  scorable molecules. Replicates on the random split (0.999 vs 0.162; 1.000 vs
  0.244). A model can be accurate, confident and well-calibrated while the
  explanation of its correct predictions points at the wrong atoms.
- Holding the predicted class fixed earns its place: matched pairs drop a median
  **1.7%** of shared molecules for disagreeing predictions, unmatched pairs
  **14.5%**.
- **The effect's size depends on the attributor**, which is the reportable
  finding: at matched accuracy GuidedBackprop 0.023, Saliency 0.028,
  InputXGradient 0.030, IntegratedGradients 0.094, GNNExplainer 0.138,
  PGExplainer 0.381. Gradient methods are near backbone-invariant; learned-mask
  methods are strongly backbone-dependent.

**Still unresolved:** the residual gap is not attributed to anything — backbones
differ in receptive field, aggregation, parameter count and optimisation path, and
none of those is isolated here. Pairs share datasets and seeds so no p-value is
appropriate. Implementation differences are not separated from architecture. Every
key in the panel is planted or proxy, so nothing is shown about a real
experimental key.

### The two withdrawn attempts, kept on the record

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

## R2.7 / R2.8 — manuscript structure: partially resolved 2026-12-27

**Done.** Written from a blank outline (`paper/OUTLINE_V2.md`), which maps every one
of the 21 Results subsections to a question or to the supplement with a reason.

- The Results section now has **three subsections, one per question** -- benchmark
  suitability, model-dependent explanation quality, detecting reliability loss
  without reference labels -- with nine subsubsections under them. Each question
  opens by stating why it is asked.
- The other **twelve analyses moved intact** to a Supporting analyses section that
  says why they are there: none answers one of the three questions. The negative and
  degenerate results are among them and are kept in full, not summarised away.
- The Introduction now **states both propositions as claims**. The second -- a
  reference label need not describe what the model learned -- previously appeared
  only as an objection from the literature to be rebutted. The medicinal chemist
  example is kept and still leads.
- Reconciliations landed with the rewrite: the occlusion operator is described as
  feature masking in all four places that said "removal"; the faithful-but-wrong
  denominator now uses the responsive-cell count the generator already computed
  (13 of 31, not of 33); one figure caption no longer calls a 3-tuple a "cell"; the
  four real-molecule answer keys are named once where they are first counted.

**Not done, and not claimed.** The figures have not been rebuilt around the three
questions -- `fig_heatmaps` had already had its in-plot paragraph moved to its
caption in an earlier pass, but no figure has been redesigned to answer one question
each. `fig_dissociation`'s per-panel annotations remain an author judgement call. The
abstract is **deliberately untouched**: it summarises a body that is still changing,
and it will be the last thing rewritten, after which
`paper/make_submission_abstract.py --check` must pass the 250-word JCIM limit.

## Items not yet started

*Superseded 2026-12-27.* Every item this section listed has since been done, and
leaving the list standing would have misreported the state of the revision. What
it said, and what replaced it:

- *R1.1, the benchmark coverage taxonomy.* Done: `results/key_taxonomy.json`
  classifies all nine keys by provenance and records, for each, whether the label
  names the quantity the model predicts and whether a model-blind rule
  reproduces it.
- *R2.7 and R2.8, rewrite and rebuild figures.* The rewrite is done against the
  three research questions. Four figures are now built from the questions
  (`paper/figs/make_rq_figures.py`, `paper/figs/make_protocol_figure.py`). The
  older figures remain and have not been retired.
- *R1.4's matched fingerprint-split comparison.* Finished; reported.
- *R1.6's matching on a common performance band.* Done, and the result reached
  the manuscript only on 2026-12-27: `results/backbone_matched_v2.json` had been
  computed but was read by no generator block, so none of it was in the paper.

## What is genuinely open 2026-12-27

Listed as a sceptical reviewer would, worst first.

1. **The AI-use declaration is rewritten and now needs only the author's
   sign-off.** The previous wording said the assistant "was not used to
   generate, select or interpret results" and mentioned manuscript preparation
   in passing, which reads as though the prose were written by hand. It was not.
   The declaration now states that the assistant wrote most of the analysis
   code, drafted and revised manuscript and Supporting Information text, built
   the figures and tables, and proposed analyses and candidate readings of
   results, and it keeps the one narrower claim that is true and checkable: no
   reported quantity was supplied by the assistant, because every quantity is
   computed by released code from committed artifacts. What remains is for the
   authors to confirm it describes their own process, since only they can
   attest to the direction and the checking it credits them with.
   `tests/test_paper_checks.py` fails if the understated wording returns.
2. **An archive tag now exists for this revision: resolved 2026-12-27.**
   `v2.0.0-jcim-revision` is cut at the state the revised manuscript and
   Supporting Information were built from, and holds all 16 artifact arms on
   disk. `v1.0.0-jcheminf` is left where it is, because the Zenodo deposit of
   the Journal of Cheminformatics submission is keyed to it, and the paper
   continues to report which arms that older tag is missing. The availability
   section no longer tells a reader to take the head of a branch, which moves.

   The tag as first cut was already stale, and the check built alongside it did
   not notice. It counted artifact arm directories present in the tag's tree
   and reported 16 of 16, but the AlkaneCarbonyl measurement changed
   `results/baseline_floor.json` and `results/key_taxonomy.json` in place
   without creating an arm directory, so the count could not move while the
   manuscript went on asserting the tag held the state behind its numbers. The
   check now diffs every path under `results/`, `configs/`, `molsanity/` and
   `scripts/` between the tag and the working tree, and the availability
   section says in words when they differ. `tests/test_paper_checks.py` pins
   that it is the content check and not the arm count that drives the claim.

   The tag is now cut at the frozen revision and verified, not asserted. A
   clean shallow clone of `v2.0.0-jcim-revision` builds both documents with no
   undefined references and produces text identical to the build here, for the
   manuscript and the Supporting Information alike. `scripts/verify_freeze.sh`
   repeats that check.

   Getting there took four re-cuts and found three faults that the working tree
   had been hiding: the macro generator read four values out of gitignored
   `data/`, so the Supporting Information would not build anywhere else; the
   revision-tag paragraph used a macro only the older tag's block emits, which a
   shallow clone of one tag does not carry; and the availability section was
   measured live from git, so a reviewer's copy lost a paragraph the authors'
   copy had. All three are fixed, and the recorded tag measurement deliberately
   omits the commits-since count, which changes on every commit and would make
   the freeze impossible to settle.

   What remains is the Zenodo deposit, which needs the author's account.
3. **The model-blind floor is measured on seven of ten keys; one candidate
   remains unregistered.** AlkaneCarbonyl was named in the sweep's candidate
   list and failed with "Unknown dataset" because the loader knew it but the
   manifest carried no spec for it. The spec was added on 2026-12-27 and the
   key measured: 375 molecules carry a usable mask and the best model-blind
   rule reaches 0.498, at chance. Every pre-existing value in
   `results/baseline_floor.json` is unchanged by the re-run. AZ-SoM is still
   not a registered dataset, and MUTAG carries no mask that resolves to single
   atoms. The new measurement also bounds the Benzene result rather than
   extending it: the two keys that label conjunctions are both at chance, so
   what a blind rule answers is a key shaped like the rule, not a real-molecule
   benchmark as such. The paper now says that.
4. **The residual architecture gap has no attributed cause.** Matching on
   accuracy and calibration narrows the median explanation gap by 27%. What
   accounts for the remaining 0.068 is not established, and the manuscript says
   architecture is confounded with initialisation and optimisation path.
5. **The label-free signal has no confirmed transfer to real molecules.** Four
   pre-registered attempts, none confirmed, one void because its key failed the
   suitability protocol. Reported as an untested lead.
6. **The edge statistic is now reported per molecule: resolved 2026-12-27.**
   Ranking inside each molecule and resampling molecules for the interval, 7 of
   25 cells go from above chance on bonds to at or below chance on atoms,
   against 6 under the pooled form, so the finding does not rest on the choice
   of unit. All 25 pooled values reproduce bit-identically in the re-run. One
   cell changes sign between the two readings, GAT with Integrated Gradients at
   0.609 pooled and 0.400 per molecule with an interval of [0.306, 0.953],
   which is a cell that supports no claim either way and whose pooled form
   concealed that. Reported in a new Supporting Information section, with a
   pointer from the contributions paragraph.
7. **No paired equivalence test was run for MAGE against the structural
   baselines, and it cannot be run from what is stored.** The manuscript does
   not claim one. `results/mage_benchmark_benzene.json` keeps per-cell
   summaries (mean, median, standard deviation, fraction above chance) and not
   the per-molecule scores a paired test needs, so closing this would require
   re-running the MAGE benchmark rather than re-analysing it. The author has
   ruled out further sweeps for this revision, so it stays open and is stated
   as open.
8. **GraphCFE is unwired and GFlowExplainer never completed a training run.**
   No score is claimed for either.
9. **Verbatim reviewer text is not available.** `paper/REVIEWS.md` is a
   deliberate paraphrase written to keep the reports out of a public repository.
   Each concern here is answered against that paraphrase, which means the
   wording of the original reports cannot be matched point by point.


## R1.2b — The model-blind floor on a real-molecule key: resolved 2026-12-27

**The concern.** The claim that a rule consulting no model can reproduce an
attribution benchmark's reference labels rested entirely on SynthMotifs, which
is this project's own synthetic dataset. A reviewer is entitled to read that as
a property of a benchmark we built rather than of benchmarks.

**What was done.** GraphXAI was checked out from source (commit `a11e65f`, MIT),
since its published wheel omits the subpackages and does not import. That
unblocked Benzene and FluorideCarbonyl, which `results/baseline_floor.json` had
recorded as errors. Five Benzene checkpoints were trained on a stated partition
so the hash in each file name is a function of the partition digest; all five
verify. The blind rules and five attributors then scored the same 45 eligible
molecules through the same pipeline: 40 cells, none failed.

**Result.** `results/mage_benchmark_benzene.json`. A ring-membership ranking
reaches 0.803 AUROC on every backbone. It is beaten, but not reliably: 9 of 25
model-reading cells fall below it, and all five attributors fall below it on at
least one backbone. The same attributor reaches 1.000 on one backbone and 0.504
on another.

**Where it is in the manuscript.** Section *A suitability check for an answer
key*, the paragraph under `\ifHasBlindMatchedReal`; Figure 2 panel (b);
the answer to RQ1.

**Status: resolved for the benchmarks that can be loaded.** Six of nine keys are
measured. The three that are not are recorded above and in `LIMITATIONS.md`.

## R2.7c — Figures built from the research questions: partially resolved 2026-12-27

**Done.** Four figures, each answering one question and nothing else, generated
from committed artifacts with no hand-entered values:

| Figure | Source | What it shows |
| --- | --- | --- |
| Protocol | `make_protocol_figure.py` | the four checks applied to one Benzene molecule, chosen by a stated rule; three pass, the fourth fails because a ring rule selects the same six atoms |
| RQ1 | `make_rq_figures.py` | per-benchmark reliance at both thresholds with sample sizes; best model-blind score by label provenance; the protocol applied, one row per benchmark |
| RQ2 | `make_rq_figures.py` | the explanation gap against the predictive gap as matching tightens; paired scores in the strictest group; that group by benchmark |
| RQ3 | `make_rq_figures.py` | the label-free signal per generated dataset; within-cluster coefficients with cluster-resampled intervals; the four real-molecule attempts with their outcomes |

Uncertainty is drawn at the sampling unit in each case: whole model pairs for
RQ2, whole clusters for RQ3. No panel carries an explanatory paragraph.

**Not done.** The older figures have not been retired, so the manuscript carries
both. The page budget has not been settled against JCIM's expectations.

## R2.7d — Em dashes removed 2026-12-27

The author asked twice. There were 325 across the manuscript and the Supporting
Information; there are none. `scripts/dedash.py` chooses the replacement per
construction rather than substituting one character everywhere, and prints every
change. Six the rules could not classify and two sentences they left grammatical
but unreadable were rewritten by hand.
