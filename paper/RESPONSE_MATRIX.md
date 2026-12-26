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

## Items not yet started

R1.1 (benchmark coverage taxonomy), R1.2 (CF-GNNExplainer, RCExplainer, GSAT,
GFlowExplainer, MAGE; structural and random baselines), R1.3 (native edge
attributions; signed contributions separate from localisation), R1.4
(fingerprint-cluster sensitivity with an independent similarity measure), R2.7
(rewrite from a blank outline), R2.8 (rebuild figures and tables).

**Unresolved**, all of them. R1.2 is partly addressed only in that GraphGPS now
has a matched five-target panel (`results/gps_posthoc.json`), which was run
before this assignment arrived and is reported as post hoc.

One correction to how R1.1 was previously handled in this project: the
reviewer's instruction not to treat a null result on an unsuitable reference as
evidence that the method fails is a concern the manuscript already half-meets —
the void/null distinction and the suitability check exist for exactly that — but
the abstract's "three pre-registered tests return no confirmation" is still
stated before any suitability caveat reaches the reader.
