# Reviewer comments, J. Cheminformatics, and what has been done about each

The manuscript was rejected by the Journal of Cheminformatics on 2026-12-12
after review by two reviewers (editor: Gian Marco Ghiandoni). The decision
letter cites the robustness and generalisability of the findings, benchmark
coverage, experimental design and statistical analysis, and the framing,
structure and presentation of the manuscript.

Until 2026-12-17 the reviewer reports were not in this repository at all, so
nothing had been checked against them: the revision work since the rejection
was driven by the author's own reads and by adversarial reviewer *agents*, not
by these comments. This file is the first audit against the real ones.

**Status key.** `DONE` — the comment is answered in the current manuscript.
`PARTLY` — something moved in that direction but the comment is not satisfied.
`OPEN` — nothing in the current manuscript answers it. `REPORTED` — the
weakness is now disclosed rather than removed, which is a legitimate answer to
some comments and not to others.

Line references are to `body.tex` at the commit that added this file.

---

## Reviewer 1

### R1.1 — the empirical base is too thin (5 ground-truth arms, Q p=0.074, I²=53%, 0/5 LOO significant, dropping MUTAG flips the sign) — **REPORTED, not fixed**

Still 5 pooled ground-truth arms (`\nPooledArms` = 5). No arm was added to the
pooled analysis; `CrippenLogP` is a sixth arm but answers a different question
(sign) and is never pooled with these.

What did change is that every one of the reviewer's own numbers is now in the
manuscript rather than inferable from it. Cochran's *Q* and the power
calculation are stated (body ~2123–2141), the abstract itself quotes the
homogeneity power and an unaudited arm's prediction interval, and the
MUTAG-drop sign reversal is in the lead **figure's own panel (c)**, not in the
limitations — a deliberate choice so the claim and its scope are read
together.

That is an honest answer to "you cannot support general claims beyond those 5
tasks": the general claims were withdrawn. It is not an answer to "the base is
too thin", which needs more arms.

### R1.2 — no realistic multi-centre ADMET/toxicity rationales; ceiling effects make 7-point Spearman unstable — **PARTLY**

Datasets unchanged. MolMotif/MolMotifHard/Benzene/FluorideCarbonyl still test
single substructures, and MUTAG still uses the SMARTS nitro proxy.

The ceiling half *is* now handled rather than denied: the arms near ceiling are
identified as such in the text, the finer ordering there is described as a
tie-break, and as of 2026-12-17 the flagship table marks every bolded leader
whose margin is inside the across-seed spread — 14 of 16 blocks on GT AUROC,
12 of 16 on occlusion ρ. That is the reviewer's instability, measured and
printed.

### R1.3 — the 7-attributor comparison runs only on GINE; most non-GINE, non-IG combinations are untested — **PARTLY**

The crossed design added since the rejection varies attributor and backbone
*together* on the same molecules, on three arms, across GINE and a GPS graph
transformer. That is a direct answer to the design complaint, on three arms.

The sweep tables themselves are unchanged: the other four backbones still run
Integrated Gradients only, and the factorial is still 186 of 1260 cells (stated
in the abstract).

### R1.4 — 2014–2021 baselines only; no graph-transformer backbone; motif scores sum only positive node attributions, ignoring negative effects and edge attributions — **PARTLY**

- **Graph transformer: DONE.** GPS is GraphGPS. It is now the second backbone
  of the crossed design and of the signed-oracle arm.
- **Sign / negative attributions: DONE, and it became a headline.** The
  single-sign share was recounted from the raw signed attributions rather than
  asserted, and a whole section (`CrippenLogP`, signed per-atom contributions
  summing exactly to the label) now tests whether attributions recover
  *direction*. They largely do not. This comment turned into one of the
  paper's main results.
- **Newer explainers: OPEN.** No CF-GNNExplainer, RCExplainer, GSAT,
  GFlowExplainer or Myerson-value/MAGE.
- **Edge attributions: OPEN.** `body.tex` contains no occurrence of "edge
  attribution". Eq. (motifscore) is node-only.

### R1.5 — the headline 26-of-30 result is single-seed; run the selection-consistency test separately per seed — **OPEN, and the position is now worse**

Still 26 of 30 (`\nSelMismatch`, `\nSelectionTests`), still not run per seed.
Worse: the committed per-molecule records that the selection tests read are in
the old flat layout with **no seed recorded at all** — all 186 record files
report `seed=None` — so which seed produced 26/30 cannot now be recovered
without a re-run. The manuscript discloses this (body ~2914) rather than
implying the seed is known, and the table caption says the seed is unrecorded.

Disclosure is not what the reviewer asked for. He asked for the test to be run
per seed, which is a re-run of the selection arm with the seed in the records
path. The writer now records it; the committed data predates that.

The second half — only one Bemis–Murcko rule and ratio tested — is also OPEN,
and overlaps R2's splitting comment.

### R1.6 — include an AI usage declaration — **DONE**

`\section{Acknowledgements}` carries a `Generative AI disclosure` paragraph
stating that an AI coding assistant was used in software development and
manuscript preparation and was not used to generate, select or interpret
results.

Note the tension with the venue: the accepted M-JEPA manuscript at JCIM has no
Acknowledgements section and no such disclosure, although the ACS guidelines
page asks for one. Ours keeps it.

---

## Reviewer 2

Reviewer 2's framing — "the manuscript reads as largely AI-generated and
minimally edited" — is the comment with the widest blast radius, because every
specific example he gives is a symptom of the same thing: text about the
*codebase* that survived into text about the *science*. Four of his five
examples are still there.

### Unreviewed AI content

| Example | Status |
| --- | --- |
| Abstract's last sentence, "committed artifacts" | **DONE** — removed 2026-12-17 |
| Table 1 caption says "the audit" rather than the name; a `seed_variance.md` note in a row | **PARTLY** — the `seed_variance.md` reference is gone (no occurrence anywhere in `body.tex`); the caption still reads "Where **the audit** sits relative to existing evaluation frameworks" |
| Table 2 (the run ledger) "shows only that the experiments ran successfully... should be removed" | **OPEN** — `tab:ledger` is still in the main text |
| Section 5.8, a benchmark's node labels / two dependencies harder to install | **OPEN** — the paragraph "Two dependencies that are harder to install than to use" is still in the main text (~2659), as is the BA-2Motifs node-ordering recovery passage (~2552) |
| Section 9 device policy, CPU-only because of `fork` | **OPEN** — still in the main text (~3153). Since the rejection this paragraph was *extended*, not moved to Supporting Information |

### Structure

- **Confusing overall structure; the introduction forward-references splits,
  cells and method terminology before defining them, then gives numerical
  results — OPEN.** The introduction still carries a numbered contributions
  list with results and macro-driven statistics in it. Nothing has been
  restructured.
- **"None of this makes faithfulness metrics wrong" should be top of mind at
  the start of the introduction — DONE.** It is now at `body.tex:48`.

### Scientific and methodological

| Comment | Status |
| --- | --- |
| "a chemist reasons about a nitro group, not atom 14" is not necessarily true | **OPEN** — the sentence is unchanged (~426) |
| Why should we care that an underfit checkpoint makes a different chemistry decision? | **OPEN** — the stability metric still has one justifying sentence that does not answer the objection (~499–508) |
| Replace Tier 2/3 datasets (MoleculeNet, SIDER, Tox21) with OpenADMET | **OPEN** — no occurrence of OpenADMET |
| Why include datasets with no attribution ground truth? | **OPEN** — still present and still largely used only for the no-ground-truth axis |
| Some datasets lack scaffolds to split on; try fingerprint clustering instead | **PARTLY** — the degenerate-split problem is disclosed and a guard refuses such arms, but no alternative splitting rule was added |
| **Check model performance as a confounder; it may wipe out the attributor effect** | **DONE** — this is exactly what the crossed design controls. Test AUC between the two backbones is reported with every comparison (within 0.018 on MUTAG), and where the gap is wider (MolMotifHard) the manuscript says so and says the preserved ranking there is measured across a *wider* gap in predictive quality, not a narrower one |

### Figures

| Comment | Status |
| --- | --- |
| Figure 2 panels A and B are averaged over 3 seeds with no error bars | **OPEN** — `fig_lead` panels (a) and (b) are still unadorned scatters of cell means |
| Figure 2 panel C is shown but not described | **DONE** — the caption now describes panel (c) at length and says why it sits beside (a) and (b) |
| "Leave one arm out" is never described | **OPEN** — used 10 times, never defined. `\subsection{Estimation and inference}` does not mention it |
| Figure 6 panel B has a large editorial comment inside the panel | **PARTLY** — the crossed-design figure was rebuilt after a separate defect (it was silently dropping the third seed); whether an in-panel annotation remains has not been checked against the rendered figure |

### Minor comments

| Comment | Status |
| --- | --- |
| "indexed" → "attributed" in the introduction | **OPEN** — "indexed to" is still used (4 places) |
| Add context before the medicinal-chemist example | **OPEN** |
| Simpson's paradox trap needs a citation | **OPEN** — Simpson is named twice, cited nowhere |
| "Frameworks and the explicit delta" paragraph: single-citation argument | **OPEN** |
| Figure 1 caption: "cell" defined too late | **OPEN** |
| Cite the original SSSR paper | **OPEN** — SSSR named twice, cited nowhere |
| Include the Δm symbol where the selection gap is defined | **OPEN** |
| The two-sided t-test should be one-sided | **OPEN** — `\subsection{Estimation and inference}` still specifies two-sided throughout |
| "dissociate" is a poor word choice | **OPEN** — used twice |
| Move the Section 5.4 misleading-attributions reference into the introduction | **OPEN** |
| Combine Tables 6–9 under one number, breaking across pages | **PARTLY** — the ground-truth table is split on dataset boundaries into `tab:tier1` plus `tab:tier1part2–4`, so it breaks across pages but still carries four numbers |
| Supporting Information S4 duplicates the main text | **OPEN** |

---

## Tally

| | DONE | PARTLY | OPEN |
| --- | --- | --- | --- |
| Reviewer 1 (6) | 1 | 4 | 1 |
| Reviewer 2 major (12) | 3 | 3 | 6 |
| Reviewer 2 figures (4) | 1 | 1 | 2 |
| Reviewer 2 minor (12) | 0 | 1 | 11 |
| **Total (34)** | **5** | **9** | **20** |

## What this means for the resubmission

The revision work since the rejection has been deep on a narrow front. It
answered the two comments that bear hardest on the science — backbone
performance as a confounder (R2) and the missing sign/direction analysis
(R1.4) — and the second of those became a new section and a new headline
result. It also withdrew the general claims R1.1 attacked.

It has barely touched the presentation complaints, which is what the editor's
letter led with ("significant improvements are needed in the scientific
framing, structure and presentation"). Reviewer 2's central charge is that the
manuscript reads as unedited model output, and four of his five examples of
that are still in the main text, as is almost every one of his twelve minor
points. Those are cheap to fix and expensive to leave: at a new venue they
will read exactly as they did at the old one.

Two of the open items are not cheap and should be decided deliberately:

- **R1.5**, running the selection-consistency test per seed, needs the
  selection arm re-run so the records carry their seed. The headline 26-of-30
  rests on it.
- **R2's restructure**, which the editor explicitly called "beyond the scope of
  a conventional revision". Nothing has been done here, and nothing in the
  current plan does it.
