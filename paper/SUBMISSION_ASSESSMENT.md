# What would stop this paper, read as a sceptical reviewer

Written 2026-12-28, against tag `v2.0.0-jcim-revision`. This is an internal
document and is not part of the submission.

The brief asked for the finished paper plus an honest account of what still
prevents submission, approached the way a reviewer would: if this went to JCIM
tomorrow, what could they reasonably reject it for? That is what follows. The
first section says what exists; the second is the part that matters.

---

## 1. State of the deliverables

| Deliverable | State |
|---|---|
| Revised manuscript | `paper/main.pdf`, 46 pages, organised around RQ1/RQ2/RQ3, each Results section ending in a direct answer to its question |
| Supporting Information | `paper/si.pdf`, 28 pages, a separate document with its own numbering (S1, S2, ...) |
| Figures | 8 in the main text, 4 of them built from the research questions; 3 moved to the SI |
| Abstract | the author-approved text, within JCIM's 250-word cap, verified by `paper/make_submission_abstract.py --check` |
| Cross-references | zero undefined in either document, enforced by a test using the pattern LaTeX actually writes |
| Numbers | 2,400 macros, every one traced to an artifact by `scripts/trace_claims.py`; the prose swept for hand-typed values and the two results found there removed or computed |
| Response matrix | `paper/RESPONSE_MATRIX.md`, reconciled against the evidence rather than against its own earlier status |
| Reproducibility | tag `v2.0.0-jcim-revision`; a clean shallow clone builds both documents with no undefined references **and produces text identical to the authors' build**, checked by `scripts/verify_freeze.sh` |
| AI-use declaration | rewritten to describe what was actually done; needs the authors' sign-off |

---

## 2. What a reviewer could reject it for

Ranked by how likely the objection is to be fatal rather than addressable in
another round.

### 2.1 The central label-free result is weak, and the paper says so

RQ3's detector correlates with loss of localisation at Spearman +0.286 across
120 configurations. The paper is explicit that these are 4 datasets x 5
backbones x 6 explainers rather than 120 independent experiments, that a
dataset-level permutation test gives p = 0.375 against a floor of 0.0417, and
that no real-molecule transfer was confirmed. A reviewer who thinks a reliability
audit should deliver a usable detector will read that as the paper's main
promise going unmet.

There is no fix short of more data. The honest defence is that RQ3 is posed as a
question and answered negatively with the uncertainty stated, which is a
legitimate contribution. Whether an editor agrees is a judgement call, and it is
the single most likely reason for rejection.

### 2.2 Three of the four suitability checks are demonstrated mostly on planted
benchmarks

The protocol is the methodological contribution. Its sharpest result, that a
ring-membership rule reproduces a benchmark's reference labels at 0.803 AUROC
without consulting any model, is on Benzene, whose labels name benzene rings.
A reviewer can say the check is tautological there.

The paper now answers this directly: the two other GraphXAI keys label
conjunctions and the best blind rule on each is at chance (0.497 and 0.498), so
the finding is about key shape rather than about real molecules, and the paper
says exactly that. It remains true that no experimentally derived key in this
study has a measured model-blind floor, because AZ-SoM is not a registered
dataset here.

### 2.3 The architecture effect has no attributed cause

RQ2 is solid as a measurement: 396 comparisons from 66 model pairs matched on
accuracy to 0.02 and ECE to 0.05, median absolute gap 0.068 AUROC with a
model-pair-resampled interval of [0.050, 0.094], 43% of comparisons over 0.10.
Matching narrows the gap by 27% and does not remove it.

What is missing is why. The paper declines to attribute the residual to any
architectural property and says architecture is confounded with initialisation
and optimisation path. A reviewer may find that unsatisfying. It is, however,
the correct thing to say given the design, and inventing a cause would be worse.

### 2.4 Scale, relative to the nearest comparator

MolFaith covers roughly 14,000 molecules on the faithfulness axis against 31,785
per-molecule records here across a wider set of axes. The paper states this and
claims no faithfulness-coverage advantage. A reviewer who weights scale heavily
may still prefer the larger study.

### 2.5 Two experiments are absent rather than negative

GraphCFE is implemented but not wired into the sweep, and GFlowExplainer never
completed a training run. Both are recorded as not run. A reviewer asking for
coverage of modern explainers can reasonably count these as gaps, and the paper
does not pretend otherwise.

### 2.6 One comparison cannot be strengthened from what is stored

There is no paired equivalence test for MAGE against the structural baselines.
`results/mage_benchmark_benzene.json` keeps per-cell summaries and not
per-molecule scores, so closing this needs a re-run of the benchmark rather than
re-analysis. The manuscript claims no such test.

### 2.7 Things that were wrong and are now fixed

Listed because a reviewer who read an earlier draft would look for them, not
because they are open.

- 95 cross-references typeset as `??` while a check reported zero, because the
  check used a pattern LaTeX never writes. Now zero, with a test.
- Two results asserted in the abstract and absent from the body. Both now in the
  Results.
- `results/backbone_matched_v2.json`, the only accuracy-and-calibration-matched
  evidence for RQ2, read by no generator and therefore absent from the paper.
- A rank correlation of 0.100 quoted to support a contrast that the current
  artifacts invert at +0.964. The number is now computed and the paragraph makes
  the methodological argument instead.
- A GPU-to-CPU range with no artifact behind it. Removed; what can be measured
  without a second device now is, and the paper says GPU parity was not measured.
- The manuscript did not build from a clean checkout of its own release tag,
  and then built but did not match. Three distinct faults, all from the paper
  depending on state the working tree had and a fresh checkout did not: a
  gitignored generator input, a macro borrowed from another tag's block, and a
  paragraph measured live from git. All fixed, verified, and checked by a
  script.

---

## 2.8 Four issues raised on review of the frozen revision, and what each turned out to be

All four were raised against tag `v2.0.0-jcim-revision` and all four are closed.
They are recorded here because three of them were real errors in the science,
not presentation, and one of them was found only by recomputing a figure.

**The bond-to-atom crossing count was the wrong comparison.** The Supporting
Information reported 6 of 25 cells pooled and 7 per molecule going from above
chance on bonds to below chance on atoms. Both counts compared
`node_auroc_native` with `node_auroc_projected`, which are two atom scores;
neither touched `edge_auroc`. The true count is 1 of 25 either way, and that
cell's interval on the projected side is [0.370, 0.556], containing chance. The
claim that projection reverses the reading is withdrawn.

**The protocol illustration did not run the protocol.** It computed its own
occlusion and passed a molecule when the labelled-atom drop beat the
rest-of-molecule drop; the audit passes on reliance above a threshold, and the
two agree only while both drops are positive. It also thresholded the labelled
fraction at a half, a cut that exists nowhere in the analysis. Both fixed; the
figure now calls the audit's own function and reports check 2 without a verdict.

**Checkpoint identity was asserted rather than verified.** Three places said a
training partition was "recoverable from the hash in the file name". A hash does
not invert. The 10 checkpoints the conclusions rest on are now verified by
rebuilding the configuration and reproducing the hash, which also exposed that
the hash does not identify the dataset: Benzene and SynthMotifs, both 1000
graphs, collide on all five backbones.

**The RQ2 interval used the wrong resampling unit.** A trained model appears in
6 comparisons at the median and up to 24, so neither comparisons nor model pairs
are exchangeable. A cluster bootstrap over models gives [0.037, 0.137] against
the [0.050, 0.095] reported. The finding survives; the interval is 2.2 times
wider and the manuscript now quotes it.

A fifth error surfaced while closing these: a matched stratum was described in
the text by its key name rather than its definition. Found by rendering the
figure and reading its axis labels against the artifact. Checking the prose
against the figure would have agreed with itself.

## 3. Blocked on the authors

These cannot be closed by computation.

1. **Sign-off on the AI-use declaration.** It now says the assistant wrote most
   of the analysis code, drafted and revised manuscript and SI text, built the
   figures and tables, and proposed analyses, while no reported quantity came
   from it. Only the authors can attest that this describes their process.
2. **Zenodo deposit of `v2.0.0-jcim-revision`.** Needs their account. The older
   `v1.0.0-jcheminf` tag is deliberately unmoved because the earlier deposit is
   keyed to it.
3. **Originality and submission declarations, and the TOC graphic.**
4. **The affiliation statement.** Both `main.tex` and `si.tex` carry
   "Present address: University of Technology Sydney, Ultimo, New South Wales
   2007, Australia". If formal enrolment is still pending, that line should
   come out or be softened before submission. This is a factual claim about the
   author that only the author can settle, and it is on the title page of both
   documents.
5. **Reading the complete PDF.** The standing instruction is that nothing is
   submitted until the authors have reviewed the full manuscript and the
   response matrix.

---

## 4. The honest summary

The paper is submittable in the sense that it builds, every number traces to an
artifact, the reviewer concerns are answered or explicitly left open, and it
reproduces from a frozen tag. It is not a paper with a strong positive result.
Its contribution is a protocol plus a set of measurements showing that existing
molecular attribution benchmarks do not support the readings routinely taken
from them, and one negative result about label-free reliability detection.

If a reviewer wants a method that works, this will disappoint them. If a
reviewer wants to know whether the field's measurements mean what they are taken
to mean, it answers that carefully. Section 2.1 is where the decision will be
made.
