# Reviewer comments, J. Cheminformatics, and what has been done about each

The manuscript was rejected by the Journal of Cheminformatics on 2026-12-12
after review by two reviewers. The decision letter cites the robustness and
generalisability of the findings, benchmark coverage, experimental design and
statistical analysis, and the framing, structure and presentation of the
manuscript.

Until 2026-12-17 the reviewer reports were not in this repository at all, so
nothing had been checked against them: the revision work since the rejection
was driven by the author's own reads and by adversarial reviewer *agents*, not
by these comments. This file is the first audit against the real ones.

**This file is deliberately a paraphrase.** Peer review is confidential by
convention, this repository is public, and neither the reviewers nor the
handling editor agreed to be quoted here. So the decision letter and the two
reports are **not** committed anywhere in this repository, no reviewer or
editor is named, and nothing below is a direct quotation of what they wrote.
What is quoted is the *manuscript's own* text, where a comment is about a
specific phrase in it. Every comment is restated in the author's words, which
is enough to track what has been answered and is all this file is for. The
reviewers' genders are not known, so they are referred to as *they*.

**Status key.** `DONE` — the comment is answered in the current manuscript.
`PARTLY` — something moved in that direction but the comment is not satisfied.
`OPEN` — nothing in the current manuscript answers it. `REPORTED` — the
weakness is now disclosed rather than removed, which is a legitimate answer to
some comments and not to others.

Line references are to `body.tex` at the commit that added this file.

---

## Reviewer 1

### R1.1 — too few ground-truth arms to generalise from (5 arms, Q p=0.074, I²=53%, 0/5 LOO significant, dropping MUTAG flips the sign) — **REPORTED, not fixed**

Still 5 pooled ground-truth arms (`\nPooledArms` = 5). No arm was added to the
pooled analysis; `CrippenLogP` is a sixth arm but answers a different question
(sign) and is never pooled with these.

What did change is that every one of the reviewer's own numbers is now in the
manuscript rather than inferable from it. Cochran's *Q*, the power
calculation (`\metaQPowerModest`–`\metaQPowerObserved`) and the prediction
interval for an unaudited arm (`\metaPredLo`–`\metaPredHi`) are all stated in
the body, and the MUTAG-drop sign reversal is in the lead **figure's own panel
(c)**, not in the limitations — a deliberate choice so the claim and its scope
are read together.

An earlier version of this row said the *abstract* quotes the homogeneity power
and the prediction interval. It did when written; the abstract was later
restructured to lead with the answer-key validity result and carries neither
now. Corrected 2026-12-21.

That is an honest answer to the charge that the results cannot support general
claims beyond those five tasks: the general claims were withdrawn. It is not an
answer to the charge that the base is too small, which needs more arms.

### R1.2 — the five arms are single-substructure tasks, not realistic ADMET or toxicity rationales, and ceiling effects destabilise a 7-point Spearman — **PARTLY**

The five ground-truth arms are unchanged. MolMotif/MolMotifHard/Benzene/
FluorideCarbonyl still test single substructures, and MUTAG still uses the
SMARTS nitro proxy.

What moved on 2026-12-20 is the *data*, not the rationales. Three real
multi-centre OpenADMET endpoints (LogD, kinetic solubility, mouse liver
microsomal clearance) were added and audited over 90 cell runs. These are the
realistic ADMET tasks the comment asks for — and they carry no per-atom
rationales at all, which is why they cannot close the comment. They are run
with the ground-truth axis switched off, and the manuscript now reports what
that axis-free audit can establish: on two of the three endpoints
faithfulness collapses under scaffold shift (top-1 occlusion agreement
0.841 → 0.151 on KSOL) while held-out r2 barely moves (0.484 → 0.434), an
8.0x ratio. So the comment's premise — that single-substructure synthetic
tasks are not the setting practitioners work in — is now addressed with real
data on every axis that does not need an answer key.

Realistic *rationales* for realistic endpoints remain the open half, and it is
the expensive half: there is no public source of per-atom ADMET rationales to
drop in. The route costed in `TASKS.md` is matched-molecular-pair-derived atom
rationales, with MolLedger (arXiv:2608.30636) as precedent. Until that exists
this stays PARTLY.

The ceiling half *is* now handled rather than denied: the arms near ceiling are
identified as such in the text, the finer ordering there is described as a
tie-break, and as of 2026-12-17 the flagship table marks every bolded leader
whose margin is inside the across-seed spread — 14 of 16 blocks on GT AUROC
(`\tierOneNTiedGt` of `\tierOneNBlocksGt`) and 8 of 12 on occlusion ρ
(`\tierOneNTiedOcc` of `\tierOneNBlocksOcc`). That is the reviewer's
instability, measured and printed. The occlusion pair read "12 of 16" here
until 2026-12-21; the macros had moved and this file had not.

### R1.3 — the 7-attributor comparison runs only on GINE; most non-GINE, non-IG combinations are untested — **DONE, and it cost us a claim**

Two things now answer this. The crossed design added since the rejection varies
attributor and backbone *together* on the same molecules, on three arms, across
GINE and a GPS graph transformer. And, landed 2026-12-20, a **fully crossed
grid**: 6 attributors × 5 backbones (GINE, GCN, GAT, MPNN, AttentiveFP) × 5
molecular ground-truth datasets × 2 splits × 3 seeds = **930 cell runs**, every
entry on the identical grid (`results/ATTRIBUTOR_TRANSPORT.md`,
Table `tab:transport`, §`sec:crossed`). SubgraphX ran on GINE only and is
excluded rather than compared across unequal pools; that exclusion is named in
the table caption.

The reviewer was right to ask, and the answer is not the comfortable one.
Ranking the attributors on GINE and transporting that ranking to another
backbone picks the same leader 25 times of 120 — 20.8%, **indistinguishable
from the 16.7% of choosing at random** among six (exact binomial p = 0.221).
Four different attributors lead on the five backbones. The control that makes
this a backbone effect rather than seed noise: holding the backbone fixed and
varying only the seed, the leader agrees 62.0% of the time. It survives
dropping any one attributor.

(`\transportGtTopOneAgree` of `\nTransportGtComparisons`,
`\transportGtTopOnePct`, `\transportGtChancePct`, `\transportGtChanceP`,
`\transportGtCtrlTopOnePct`, `\nTransportGtDistinctLeaders`. This paragraph
read 22 of 120, 18.3%, p = 0.624 and 58.7% until 2026-12-21 — the numbers the
grid gave before the third seeds and the GraphMask revalidation landed.)

So the GINE-only tables were not merely incomplete — read as general guidance
they would have steered a reader away from PGExplainer, which ranks last of six
on GINE (0.409) and **first on AttentiveFP** (0.798). The manuscript now says so
in those words, from `\transportSwingWorstBackbone`,
`\transportSwingWorstValue`, `\transportSwingBestBackbone` and
`\transportSwingBestValue`.

This row was briefly "corrected" to GAT (0.441) on 2026-12-21 and then changed
back, because the macro it was being checked against was the thing at fault.
PGExplainer ranks sixth of six on GINE, GAT *and* MPNN; the generator broke
that three-way tie with `max()`, which returns whichever backbone the dict
happened to list first. The manuscript therefore named GAT while PGExplainer's
genuinely lowest score, 0.409, sat on GINE — the one backbone the argument is
about. The tie is now broken on the score, so the named cell is the extreme one
and does not move when a dict is reordered.

Two residuals, both disclosed in `LIMITATIONS.md` and in the paper's
limitations section: all five backbones in the grid are message-passing
networks (GPS is in the smaller crossed design, not this one), and PGExplainer
on AttentiveFP runs through a modified node-embedding selection, which is the
reason the leave-one-attributor-out check exists.

### R1.4 — 2014–2021 baselines only; no graph-transformer backbone; motif scores sum only positive node attributions, ignoring negative effects and edge attributions — **PARTLY**

- **Graph transformer: DONE.** GPS is GraphGPS. It is now the second backbone
  of the crossed design and of the signed-oracle arm.
- **Sign / negative attributions: DONE, and it became a headline.** The
  single-sign share was recounted from the raw signed attributions rather than
  asserted, and a whole section (`CrippenLogP`, signed per-atom contributions
  summing exactly to the label) now tests whether attributions recover
  *direction*. They largely do not. This comment turned into one of the
  paper's main results.
- **Newer explainers: PARTLY** (2026-12-21). PyG's `AttentionExplainer` is now
  wrapped (`molsanity/attributors/attention.py`), chosen because it is the one
  algorithm the installed PyG exposes that was not already wrapped, because it
  is edge-native, and because it formalises a practice rather than adding a
  method: attention from GAT and AttentiveFP encoders is routinely published as
  chemical interpretation, and this package can test that against a rationale
  exact by construction. It applies to two of five backbones -- measured, not
  assumed -- and refuses on the rest as a skip. `configs/attention.yaml` exists
  and has not been run, so nothing is yet claimed about what attention does
  under the audit.
  CF-GNNExplainer, RCExplainer, GSAT, GFlowExplainer and Myerson-value/MAGE are
  still absent; none ships with PyG, so each needs a third-party implementation
  wrapped rather than a one-line adapter.
- **Edge attributions: OPEN.** Corrected 2026-12-21, having first been written
  up here as "partly" done: that was wrong. The three edge-native adapters
  compute an edge mask and immediately project it onto endpoint atoms; the edge
  vector is then read by nothing. No consumer of `Attribution.edge_attr` exists
  outside `molsanity/attributors/`, and the persisted records carry only derived
  metrics, with no edge or node attribution field at all. Eq. (motifscore) is
  node-only and the masks are not retained for offline analysis either.
  Persisting them would bump `AUDIT_SCHEMA_VERSION` and invalidate every cached
  cell, so it waits for the in-flight run rather than being ruled out.

### R1.5 — the headline 26-of-30 result is single-seed; run the selection-consistency test separately per seed — **PARTLY**

**This row read OPEN, "still not run per seed", until 2026-12-21. That was
wrong.** The re-run landed on 2026-12-21 at 02:44 (`a33f6d1`) and the row was
not revisited, including during a recount of this file's tally later the same
day — that recount checked the verdicts against each other, not against the
artifacts.

What has been run. `results/artifacts/selection/` holds three seeds for each of
the ten GINE cells behind Table 5 — the same five datasets, both splits, the
same seven attributors, the same three ranking metrics — with the seed in the
records path, 200 molecules per cell, and the comparability gate passing on all
210 arms. `scripts/selection_rerun.py` asks the selection test once per
checkpoint over that root: **78 of 90 per-seed selections are mismatches, and 0
of the 10 families with more than one tested seed reach the same verdict at
every tested seed.** The manuscript
reports it in §5.3 with generated macros (`\nSeedMismatch`, `\nSeedSelections`,
`\nSeedAgree`, `\nSeedGtBestStable`), and §5.3 now says in its opening sentence
that it *is* the headline test asked per checkpoint, which it previously left
the reader to infer.

The per-seed rate is 87%, the same as the pooled 26 of 30. That is not forced —
the two use different records roots, and the pooled test averages localisation
across seeds before selecting — so the paper now reports the agreement behind
an `\ifSeedRateMatchesPooled` flag rather than as a sentence that would quietly
become false.

**The paper no longer leads with the single-seed number.** The author's
decision, taken 2026-12-21, was that the result the paper leads with should be
the most recent, accurate and comprehensive one. That is both seeded roots
pooled: `results/artifacts/selection/` (GINE) and
`results/artifacts/selection_backbones/` (AttentiveFP, GAT, GCN, MPNN), levelled
to the six attributors they share, giving 5 datasets × 5 backbones × 2 splits ×
3 seeds — 150 families and 450 per-seed selections, of which **348 (77%) are
mismatches** and 159 are both significant after correction and cost at least the
gate floor. The introduction, §5.6 and the conclusion open on that figure; the
abstract's stability sentence now quotes the pooled count alongside the
single-backbone one (0 of 50 families agree across seeds, against 0 of 10).

Pooling required levelling the attributor pool, because SubgraphX is in the GINE
root and in none of the others and a seven-way choice mismatches more often than
a six-way one by arithmetic alone — measured on the same GINE families, 78 of 90
on seven and 74 of 90 on six. That is why the comprehensive rate (77%) is
*lower* than the single-backbone one (87%): five backbones instead of the
hardest one, and a six-way rather than a seven-way choice. Recorded as a
weakening in `LIMITATIONS.md`, and pinned by `tests/test_selection_pooled.py`.

What is still not done, and why this is PARTLY rather than DONE. Table 5 and
Figure 5 are still computed from the old flat root, where all 186 record files
report `seed=None`, so *which* seed produced 26 of 30 cannot be recovered. They
are now framed as the worked example rather than as the headline, and §5.6 says
so in the same breath as the pooled figure, but recomputing them on the seeded
root would change numbers in a table the previous submission carried and is left
to the author.

The second half — only one Bemis–Murcko rule and ratio tested — is addressed on
the rule (Taylor–Butina fingerprint clustering, `\S` on split rules; see the R2
splitting row) and still open on the ratio: one 80/10/10 partition per regime,
with no interval over the choice.

### R1.6 — include an AI usage declaration; and figures with detailed text inside them are a common tell for AI-generated plots — **PARTLY**

`\section{Acknowledgements}` carries a `Generative AI disclosure` paragraph
stating that an AI coding assistant was used in software development and
manuscript preparation and was not used to generate, select or interpret
results. **That half is DONE.**

Note the tension with the venue: the accepted M-JEPA manuscript at JCIM has no
Acknowledgements section and no such disclosure, although the ACS guidelines
page asks for one. Ours keeps it.

**The second half was not recorded here until 2026-12-20, and the entry read
DONE on the declaration alone.** The comment also observes that an analysis
figure carrying detailed text inside the panel is a common pattern in
AI-generated plots. That converges with R2's Figure 6 panel B comment, which is
fixed, so it may be answered in substance for that panel — but it was made
about the figure set, not one panel, and no pass has been made over the others
to check how much text sits inside panels rather than in captions. Until that
pass happens this is PARTLY, not DONE.

---

## Reviewer 2

Reviewer 2's framing — that the manuscript reads as largely unedited model
output — is the comment with the widest blast radius, because every specific
example they give is a symptom of the same thing: text about the *codebase*
that survived into text about the *science*. All five examples are now
addressed (2026-12-17).

### Unreviewed AI content

| Example | Status |
| --- | --- |
| Abstract's last sentence, "committed artifacts" | **DONE** — removed 2026-12-17 |
| Table 1 caption says "the audit" rather than the name; a `seed_variance.md` note in a row | **DONE** — the `seed_variance.md` reference is gone and the caption reads "Where **MolSanity** sits relative to existing evaluation frameworks". Pinned by `test_the_related_work_table_is_named_after_the_method` |
| Table 2 (the run ledger) shows only that the experiments ran, makes no other point, and should be removed | **DONE** — no longer typeset. Its counts are quoted from macros in the coverage paragraph; the ledger ships with the released artifacts. Declared unused with its reason in `test_every_generated_table_is_used_or_declared_unused` |
| Section 5.8, a benchmark's node labels / two dependencies harder to install | **DONE** — the dependency paragraph is cut to the fact and why it is worth recording (the install narrative is gone, and was out of date: GraphXAI installs from a source checkout). The BA-2Motifs passage keeps the structural verification and the refuse-rather-than-guess guard and loses the loader internals |
| Section 9 device policy, CPU-only because of `fork` | **DONE** — condensed to its reproducibility consequence (GNNExplainer matches to two decimals, not more); the `fork` rationale is gone |

### Structure

- **Confusing overall structure; the introduction forward-references splits,
  cells and method terminology before defining them, then gives numerical
  results — DONE** (2026-12-21). The forward references were fixed earlier
  ("cell" is defined at first use, the Faber objection is answered early). The
  numbered contributions list — nine items, each a paragraph of macro-driven
  statistics — is now prose organised around the answer-key argument, with
  section pointers instead of restated numbers. Every statistic removed was
  checked macro-by-macro to appear later in the body first; all 20 sampled did,
  which is itself the evidence for the objection. Intro macro count fell from
  about 60 to 11.
- **"None of this makes faithfulness metrics wrong" should be top of mind at
  the start of the introduction — DONE.** It is now at `body.tex:48`.

### Scientific and methodological

| Comment | Status |
| --- | --- |
| "a chemist reasons about a nitro group, not atom 14" is not necessarily true | **DONE** — replaced with a paragraph conceding that chemists reason at several levels, reframing the claim as being about the unit a reported rationale is checkable against |
| Why should we care that an underfit checkpoint makes a different chemistry decision? | **DONE** — a motivation paragraph now follows the Stability definition: it is a property of the explainer, never a judgement of the early model |
| Replace Tier 2/3 datasets (MoleculeNet, SIDER, Tox21) with OpenADMET | **PARTLY** — three OpenADMET endpoints (LogD, KSOL, mouse liver microsomal clearance) were added on 2026-12-20, 90 cell runs, and are reported in `\subsection{What to do when there is no ground truth}`. They are *added*, not substituted: the MoleculeNet/Tox21 arms still appear, because removing them would delete the cross-task comparison the paper makes. OpenADMET publishes no per-atom rationales, so these arms cannot carry the ground-truth axis either — what they contribute is real, multi-centre, measured chemistry on every axis that does not need an answer key |
| Why include datasets with no attribution ground truth? | **DONE** — the comment now has an answer rather than a defence. On the OpenADMET arms, which have no answer key by construction, the answer-key-free axes alone show that attribution faithfulness collapses under scaffold shift on 2 of 3 endpoints while predictive accuracy barely moves (8.0x and 3.0x loss ratios) — a failure a practitioner checking held-out error could not detect, established with no ground truth anywhere in the measurement. The reason to include such datasets is that they are the only place that claim can be made, and they are the data practitioners actually hold. LogD shows no such effect and is reported as the negative result |
| Some datasets lack scaffolds to split on; try fingerprint clustering instead | **DONE** (2026-12-21) — `fingerprint_split`, Taylor--Butina clustering of ECFP4 at Tanimoto distance 0.35, with whole clusters assigned by the same rule the scaffold split uses so a difference between them is a difference in grouping and nothing else. Implemented, tested (19 tests) and measured against scaffold and random on the 15 real-molecule datasets that load. **Its headline result did not survive its own validity check and is reported as not surviving**: the new rule leaves fewer test molecules with a close training analogue on 15 of 15 datasets under ECFP4 at 0.65 — the kernel and threshold it clusters on, so that comparison is circular — and on 8 of 15 under MACCS at 0.85, exact sign test p = 1.000. What may be claimed is that an alternative grouping not requiring a shared ring system exists, is wired in, and gives different folds on every dataset. No audit cell has yet been run across it. The byproduct is in LIMITATIONS.md: under the *scaffold* split a clear majority of OpenADMET test molecules still have a close training analogue, so "scaffold shift" overstates the regime |
| **Check model performance as a confounder; it may wipe out the attributor effect** | **DONE** — this is exactly what the crossed design controls. Test AUC between the two backbones is reported with every comparison (within 0.020 on MUTAG, `\crossAucSpread`; this row said 0.018 until 2026-12-21, the spread before the third seed landed), and where the gap is wider (MolMotifHard) the manuscript says so and says the preserved ranking there is measured across a *wider* gap in predictive quality, not a narrower one |

### Figures

| Comment | Status |
| --- | --- |
| Figure 2 panels A and B are averaged over 3 seeds with no error bars | **DONE** — both panels draw ±1 across-seed sd on each axis. Pinned by `test_the_lead_figures_scatters_carry_the_across_seed_spread`, which checks the extents are the sds the data carry |
| Figure 2 panel C is shown but not described | **DONE** — the caption now describes panel (c) at length and says why it sits beside (a) and (b) |
| "Leave one arm out" is never described | **DONE** — `\paragraph{Leave-one-arm-out}` added to `\subsection{Estimation and inference}` |
| Figure 6 panel B has a large editorial comment inside the panel | **DONE** — checked against the render: the legend carried per-seed pre-guard/under-guard text. The exclusion is now named once; which seeds predate the guard is said in the caption |

### Minor comments

| Comment | Status |
| --- | --- |
| "indexed" → "attributed" in the introduction | **DONE** — no "indexed to" remains |
| Add context before the medicinal-chemist example | **DONE** — the introduction now opens with why an attribution is reported at all, then gives the example |
| Simpson's paradox trap needs a citation | **DONE** — `\bibitem{simpson1951}` added and cited |
| "Frameworks and the explicit delta" paragraph: single-citation argument | **DONE** — the paragraph now says each line of work is named by the work we compare against rather than treated as the whole of its line, and points at Adebayo, Hooker and the Yuan survey for the wider field |
| Figure 1 caption: "cell" defined too late | **DONE** — "cell" is defined at first use in the introduction as well as in the Figure 1 caption |
| Cite the original SSSR paper | **DONE** — `\bibitem{figueras1996}` added and cited at the motif-cover definition |
| Include the Δm symbol where the selection gap is defined | **DONE** — `\Delta_m`, the cell median of the per-molecule gap, is defined at Eq. (gapmed) and used where the gap is reported |
| The two-sided t-test should be one-sided | **DONE** — the one-sided paired Wilcoxon is computed and reported beside the two-sided one, each FDR-corrected over its own family, as a `q₁` column in the selection table. The earlier answer, which told the reader to halve every p, is withdrawn: halving is the right transformation only where the observed effect runs in the hypothesised direction, and the claim that no conclusion turned on the choice is now computed and was false — one of 26 selections crosses 0.05 (q 0.091 two-sided, 0.046 one-sided) and is reported as borderline rather than promoted |
| "dissociate" is a poor word choice | **DONE** — replaced with "disconnect"/"come apart"/"are uncorrelated" in all five reader-visible places; only the internal figure label is unchanged |
| Move the Section 5.4 misleading-attributions reference into the introduction | **DONE** — the Faber objection is stated and answered in summary in the introduction, guarded on `\ifHasFaberPartition` so it cannot claim a partition that was not evaluated |
| Combine Tables 6–9 under one number, breaking across pages | **DONE** — `\ContinuedFloat` puts the four parts under one table number |
| Supporting Information S4 duplicates the main text | **DONE** — S4 no longer repeats the manuscript's list of additional files; it gives only their columns, which the manuscript does not carry |

---

## Tally

Counted from the verdict markers in the sections above, by section as this
document actually groups them rather than by the reviewer's own numbering.
`tests/test_reviews_tally.py` recounts and fails if this table drifts from the
rows it summarises, which it had done: before 2026-12-21 it still showed the
introduction restructure as open and the fingerprint split as partly done,
both of which had landed.

Recounted a second time later on 2026-12-21, after R1.5 was checked against the
artifacts rather than against its own row. The first recount compared the
verdicts with each other and found them consistent; they were consistently
stale. R1.5 moved OPEN to PARTLY, which leaves **no OPEN comment**. That is not
the same as finished: five comments are PARTLY, one is answered by withdrawing
the claim rather than by evidence, and two of the PARTLY rows turn on decisions
that are the author's to take, not measurements that are missing.

| Section | DONE | PARTLY | OPEN | REPORTED |
| --- | --- | --- | --- | --- |
| Reviewer 1 (6) | 1 | 4 | 0 | 1 |
| R2: unreviewed AI content (5) | 5 | 0 | 0 | 0 |
| R2: structure (2) | 2 | 0 | 0 | 0 |
| R2: scientific and methodological (6) | 5 | 1 | 0 | 0 |
| R2: figures (4) | 4 | 0 | 0 | 0 |
| R2: minor (12) | 12 | 0 | 0 | 0 |
| **Total (35)** | **29** | **5** | **0** | **1** |

REPORTED is a fourth outcome and not a softer DONE. It holds exactly one
comment, R1.1, which the paper answered by *withdrawing* the claim the reviewer
attacked rather than by producing the evidence they asked for. Counting that as
done would say the generalisation was established; counting it as open would
say nothing was done about it. Neither is true, so it has its own column.

Movements recorded rather than silently applied. R1.6 moved DONE to PARTLY on
2026-12-20; it had been counted done on the AI-usage declaration while the
second half of the comment was not recorded at all. R1.3 moved PARTLY to DONE
on 2026-12-20 when the fully crossed 6-attributor x 5-backbone grid landed. On
2026-12-21 three moved to DONE --- the fingerprint-clustering split, the
introduction restructure and the sidedness of the tests --- and R1.4's
newer-explainers half moved OPEN to PARTLY with the attention attributor, while
its edge-attributions half was corrected back to OPEN after an earlier entry
overstated it.

Also on 2026-12-20, with the OpenADMET arms: "replace Tier 2/3 with OpenADMET"
moved OPEN → PARTLY (added, not substituted, and still without rationales) and
"why include datasets with no attribution ground truth" moved OPEN → DONE (the
no-answer-key axes alone now carry a result the ground-truth axes cannot
produce). R1.5 then moved OPEN → PARTLY when its row was checked against the
artifacts, which leaves **no** OPEN comment in the set — five PARTLY, one
REPORTED, and one of the five still turning on an author's decision rather than
on a measurement.

Still open or partly done, and why:

- **R1.5 / the per-seed selection re-run** — *the re-run itself has landed.*
  `results/artifacts/selection/` carries three seeds per cell with the seed in
  the records path, and §5.3 reports the selection test asked once per
  checkpoint over it: 78 of 90 mismatches, 0 of 10 families stable across
  seeds, the same 87% rate as the pooled table. The author has since decided
  what the paper should lead with, and it is no longer that table: §5.6, the
  introduction, the conclusion and the abstract now open on both seeded roots
  pooled — 348 of 450 per-seed selections over five backbones, 77%. What has
  not changed is Table 5 itself, still computed from the old flat root in which
  every record reports `seed=None`, so which seed produced 26 of 30 remains
  unrecoverable. It is now presented as the worked example behind the pooled
  figure; recomputing it on the seeded root would move numbers the previous
  submission carried, so that part stays with the author.
- **R2: replace Tier 2/3 datasets with OpenADMET** — not done. This is a new
  experimental programme, not an edit.
- **R2: why include datasets with no attribution ground truth?** — the
  manuscript says what they are for (the no-ground-truth axis and the
  abstention analysis) but the reviewer's question is whether that is worth
  the space.
- ~~**R2: fingerprint clustering as an alternative split** — the degenerate-split
  problem is disclosed and guarded; no alternative splitting rule was added.~~
  Done 2026-12-21: `fingerprint_split` (Taylor--Butina on ECFP4) is implemented,
  tested and measured against scaffold and random on all 15 real-molecule
  datasets that load. Its headline result did not survive its own validity
  check and is reported as not surviving. No audit cell has yet been run across
  the new rule, which is the remaining work.
- ~~**R2: introduction restructure** — the forward references are fixed
  ("cell" is defined at first use, the Faber objection is answered early, the
  example has context), but the numbered contributions list with macro-driven
  statistics is still in the introduction.~~ Done 2026-12-21: the nine-item
  list is replaced by prose organised around the answer-key argument, with
  section pointers in place of restated numbers. Every statistic removed was
  checked to appear later in the body first.
- ~~**R2: one-sided tests** — explained rather than changed.~~ Done
  2026-12-21: both sidednesses are now computed and published. See the row
  above; the finding worth noting is that the earlier *explanation* was itself
  wrong on one of its two claims.
- **R1.6: text inside figure panels** — the figure set has now had that pass
  (2026-12-21). Every figure's embedded text was extracted and measured:
  `fig_dissociation` carries the most at 436 words, then `fig_heatmaps` at 286,
  with the remaining thirteen between 27 and 88. One figure carried the defect
  the comment names. `fig_heatmaps` had a six-line explanatory paragraph in its
  note box — "Of the 18 datasets audited, 8 carry node-level labels...
  Faithfulness is auditable everywhere; correctness only where a benchmark was
  built for it" — which the caption already says in almost the same words. It
  is removed; the counts stay as one line, since the caption does not carry
  them and a reader comparing two panels of different height needs them. 286
  words to 244.
  **Two judgement calls were left to the author rather than taken.** (i)
  `fig_dissociation` annotates each of its ten panels with three rank
  correlations. That is data rather than editorial comment, and moving it to a
  table would cost the panel-to-number adjacency that is the figure's point —
  but ten such lines is undeniably busy. (ii) `fig_overview` is a schematic
  whose text *is* its content, so the word count does not mean there what it
  means in an analysis panel; its closing line is a result statement rather
  than a label, which a reviewer could read either way.

## What this means for the resubmission

The revision work since the rejection was deep on a narrow front first. It
answered the two comments that bear hardest on the science — backbone
performance as a confounder (R2) and the missing sign/direction analysis
(R1.4) — and the second of those became a new section and a new headline
result. It also withdrew the general claims R1.1 attacked.

The presentation complaints, which is what the decision letter led with — it
asked for significant improvement in the scientific framing, structure and
presentation — were then worked through on 2026-12-17. Reviewer 2's central
charge is that the manuscript reads as unedited model output; all five of their
examples are now addressed and eleven of their twelve minor points are done.

What is left is of two kinds. Most of it is a decision, not a task: whether to
replace the Tier 2/3 datasets with OpenADMET and whether the no-ground-truth
datasets earn their space. Each is recorded above with what the manuscript
currently says. Two items that were on this list — the fingerprint-clustering
split and the sidedness of the tests — were resolved on 2026-12-21 by doing
them rather than deciding about them, on the grounds that both were cheap
enough that measuring was faster than arguing. Both turned up something the
decision would have missed: the fingerprint rule's apparent advantage is
circular, and the manuscript's own defence of the two-sided test contained a
false claim.

One item is neither cheap nor decided, and one was decided on 2026-12-21:

- **R1.5's remainder — decided, and acted on.** The author's instruction was
  that the paper should lead with the most recent, accurate and comprehensive
  result. It now does: both seeded roots pooled, 348 of 450 per-seed selections
  over five backbones and three recorded seeds, in the introduction, §5.6, the
  conclusion and the abstract. What was *not* decided, and remains with the
  author, is whether Table 5 and Figure 5 should be recomputed on the seeded
  root. They are now framed as the worked example rather than the headline, so
  leaving them is defensible; recomputing them would move numbers the previous
  submission carried.
- **R2's restructure.** The decision letter judged the work needed here to go
  beyond what a conventional revision covers, and said so of the submission as
  a whole, not of this comment alone — it also asked for the experimental
  strategy to be reconsidered. The forward references the comment named are
  fixed, but the introduction still carries a numbered contributions list with
  statistics in it, which is the shape that was objected to.
