# MolSanity — rewrite outline (R2.7, R2.8)

Written from a blank page, not by editing the existing section list. The current
manuscript has **21 Results subsections**, which is the substance of Reviewer 2's
objection: a reader cannot tell which of them carry the argument and which are
supporting detail, so the paper reads as a log of experiments rather than as a
claim with evidence.

This outline fixes the target shape first. The rewrite then moves text into it;
nothing is deleted, everything displaced goes to the Supporting Information with a
pointer.

---

## The problem, stated before any method (leads the paper)

Two sentences carry the whole paper and belong in the first paragraph:

1. **A faithful explanation need not be chemically correct.** An attribution can
   describe exactly what the model used and still point at atoms no chemist would
   call responsible.
2. **A reference label need not describe what the model learned.** Scoring an
   attribution against an answer key measures agreement with the key, and the key
   may encode a different quantity, a different mechanism, or nothing the model
   ever used.

The medicinal chemist example is retained and placed here, before any formalism:
a chemist shown a highlighted substructure cannot tell, from the picture alone,
whether the highlight reflects the model's reasoning or the benchmark's
bookkeeping. **That is the gap this paper measures.**

No method, no statistics, no framework naming until this is on the page.

---

## Three questions, and the results organised under them

### Q1 — Is the benchmark suitable to be scored against at all?

The constructive deliverable: four checks applied to an answer key *before* any
attributor is ranked on it.

- is every mask a usable label
- does any atom resolve
- does the model use the labelled atoms
- **does a trivial structural baseline already answer the key**

Evidence, in this order:

| evidence | from |
| --- | --- |
| a ring-membership rule scores AUROC 1.000 on the planted key, every backbone | `results/mage_benchmark.json` |
| key taxonomy: planted vs proxy vs experimentally derived, and whether the label describes the predicted quantity | `results/key_taxonomy.json` |
| does the model read the rationale | current §"Does the model actually read the rationale?" |
| validity is a property of the (model, benchmark) pair | current §"Whether the key is valid is a property of…" |
| the suitability check itself | current §"A suitability check for an answer key" |
| the recovered answer is not stable | current §"The answer the test is trying to recover is not stable" |

### Q2 — Is explanation quality a property of the model, not just the method?

- matched comparison at equal accuracy *and* equal calibration: median gap 0.072
  AUROC at matched accuracy, 0.068 matched on both — from `backbone_matched_v2`
- the PGExplainer exemplar: two models at 99% and 100% accuracy, well calibrated,
  localising the same motif at **0.958 vs 0.087** on the same 89 molecules
- MAGE spans 0.389 (below chance) to 0.980 across backbones on identical molecules
- separating attributor from backbone — current §"Separating the attributor from
  the backbone"
- reliability is a property of the cell — current §"Reliability is a property of
  the cell"

Stated limit: conditioning on comparable accuracy *reduces* the gap; it does not
identify a cause.

### Q3 — Can reliability loss be detected without reference labels?

- the label-free detector and its validation — current §"What to do when there is
  no ground truth"
- regimes and calibration — current §"Where attributions fail: regimes and
  calibration"
- cross-task reliability

---

## What moves to the Supporting Information

Each of these is a real result and stays in the paper's record; none of them is
one of the three questions, so none belongs in the main Results.

| current subsection | why it moves |
| --- | --- |
| Gating to the molecules the model actually reads | method detail of Q1 |
| Faithfulness is not correctness — under this paper's occlusion | supports Q1, but the general claim is made in the Problem section |
| A fidelity-only ranking picks the wrong attributor | selection-cost detail |
| Which faithfulness metric? | metric-choice sensitivity |
| Magnitude or signed? A negative result with a large variance | negative result, kept, moved |
| A signed ground truth, and whether direction is recovered | signed analysis |
| A powered test on planted ground truth | power analysis |
| A real-molecule answer key from matched molecular pairs | one of four real-key routes; summarise in Q1, detail in SI |
| The reliability signal against an experimental answer key | as above |
| An answer key about the quantity the model predicts | as above |
| Attention weights against a known answer key | backbone-restricted arm |
| Negative and degenerate results | kept in full, in SI |
| Engineering: staging, resumability, determinism | already SI-shaped |

Target: **main Results = 3 sections, one per question**, each with at most four
subsections. That is 21 → ~9–12, with the remainder in SI.

---

## Figures and tables (R2.8)

Every panel must answer one of the three questions, say its sample size, and show
uncertainty. Rules applied to all:

- no commentary text inside plot areas — it goes in the caption
- no table duplicated between main text and SI
- no repository artefact names, no internal experiment names, no promotional
  language
- every panel explained in its caption, including what the reader should conclude
  and what the panel does *not* show

Candidate main figures, one per question plus the opener:

1. **Opener** — the medicinal chemist's problem: one molecule, two attributions
   that are both defensible, with the key's answer and the model's occlusion
   response disagreeing.
2. **Q1** — the suitability battery across keys, with the trivial-baseline row
   first, since that is the row that disqualifies a key.
3. **Q2** — matched-accuracy, matched-calibration gap distribution with the
   PGExplainer exemplar inset.
4. **Q3** — the label-free signal against the label-based ground truth it is meant
   to stand in for.

---

## Reconciliation (R2.9)

Carried into the rewrite rather than treated as a separate pass:

- the 53.7% denominator is model–molecule pairs
- 0.388 vs 0.641 (matched pooled), not 0.388 vs 0.797
- "feature masking", never "atom removal"
- one consistent account of the four real-key routes
- `\nAntiAlignedResponsive` denominator
- "cell" defined once, as a 4-tuple, and used that way throughout
- an accurate AI-use declaration

---

## Order of work

1. Problem section, from scratch. ← **next**
2. Q1 section, assembling from the mapped subsections.
3. Q2, Q3.
4. Move the SI material, leaving pointers.
5. Figures.
6. Abstract last, once every number in it is final. It is currently unchanged and
   must not be rewritten before the body it summarises.
