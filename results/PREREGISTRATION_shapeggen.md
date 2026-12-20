# Pre-registration: out-of-sample test of `fidelity_ratio` on ShapeGGen

**Written and committed before any ShapeGGen data was generated, audited or
inspected.** The git history of this file is the evidence for that claim: if
its first commit is not earlier than the commit that adds the ShapeGGen
artifacts, this document is worthless and the test it describes should be
treated as in-sample.

## Why this exists

`results/SHIFT_DETECTOR.md` searched 13 label-free signals for one whose
change under scaffold shift predicts the loss of ground-truth localisation.
Four were nominally significant at 0.05 and none survived Bonferroni
correction over the 26 tests. The nearest miss was `fidelity_ratio`
(ρ = +0.247, p = 0.00196 against α = 0.00192).

That number cannot be used as evidence, because the signal was *chosen* by
that search. Grading it on the arms it was selected from is marking its own
homework. The only way to tell "a real weak effect" from "the luckiest of 13
draws" is to name the signal in advance and test it somewhere untouched.

The 155 arms in that sweep exhaust every ground-truth dataset already audited
(MUTAG, MolMotif, MolMotifHard, Benzene, FluorideCarbonyl). ShapeGGen is the
one remaining ground-truth generator this project has never audited.
**Spending it spends it**: once looked at, it is in-sample too, and there is
no second attempt.

## The prediction, stated before looking

**Signal.** `fidelity_ratio`, and only `fidelity_ratio`. No other signal will
be substituted if this one fails, and no other signal's result from this
dataset will be reported as a finding.

**Candidate.** `faith_drop_only` — the absolute drop in cell-mean
`fidelity_ratio` from the random split to the scaffold split. Not the
`excess` variant, which placed fourth in the original sweep.

**Target.** The absolute drop in cell-mean `gt_auroc` over the same two
splits. Absolute, not fractional, for the reason recorded in
`LIMITATIONS.md`: ground-truth AUROC reaches 0.0036 on some arms and dividing
by that manufactures 77-fold "improvements".

**Unit.** One arm = one (dataset, backbone, attributor), seeds pooled before
anything else. Three seeds of a cell are three measurements of one cell.

**Direction.** Positive. The original sweep gave ρ = +0.247, so a negative
coefficient here is a failure, not a success with the sign flipped.

**Test.** Spearman ρ between the two, one-tailed in the positive direction,
since the direction is predicted rather than discovered.

**Threshold.** p < 0.05, uncorrected. One signal, one candidate, one test —
there is nothing to correct for, which is the entire point of fixing it in
advance.

**Minimum arms.** 12. Below that the test will be declared underpowered and
reported as inconclusive rather than negative, because failing to detect
ρ ≈ 0.25 at n < 12 says nothing.

## What each outcome licenses

* **p < 0.05, ρ positive.** `fidelity_ratio` predicted lost localisation on
  data it was not selected from. This is the first real evidence for a
  label-free reliability signal and should be reported as such — while
  noting that ρ ≈ 0.25 is roughly 6% of rank variance, so it is a weak
  indicator and not a decision rule.
* **p ≥ 0.05.** The nearest miss was the luckiest of 13 draws. The paper
  reports that no label-free detector was found, with this test as the
  reason, and the fidelity-family result in `SHIFT_DETECTOR.md` is explicitly
  withdrawn as a candidate.
* **Fewer than 12 arms.** Inconclusive. Reported as not tested, not as a
  negative.

## What this test cannot do

ShapeGGen is a synthetic generator, not molecules. A positive result would
show the signal works on *some* data outside the search, not that it
transports to chemistry — and §"Separating the attributor from the backbone"
already shows this project's rankings do not transport readily. A negative
result is correspondingly the stronger conclusion of the two: a signal that
fails even on an easy synthetic case is unlikely to be rescued by a harder
real one.

The audit itself is unchanged for this run. No metric, threshold or guard was
modified to accommodate ShapeGGen.

---

## Amendment 1 — the dataset changed, the prediction did not (before any data)

**Committed before the replacement run was launched.** Same standard as the
original: if this amendment's commit is not earlier than the commit adding the
CrippenLogP out-of-sample artifacts, it is worthless.

**ShapeGGen cannot serve as the test set.** Measured, not assumed: **100% of
its 164 graphs carry no Bemis–Murcko scaffold** (0 distinct non-empty
scaffolds), so this repository's own guard fires on it —

> Scaffold split is DEGENERATE: only 0.0% of molecules share a scaffold with
> another molecule, so this partition is deterministic but not a chemical
> shift regime. Do not report it as scaffold shift.

A prediction about what happens *under scaffold shift* cannot be tested with a
random-versus-random contrast. BA-2Motifs, SynthMotifs and SynthMotifsXL are
non-molecular and fail for exactly the same reason. The original document's
claim that ShapeGGen was simply "never audited" was also wrong: it appears in
a committed arm. What it was never part of is the signal search, which is the
property that actually matters — but the scaffold defect is fatal regardless.

**Replacement: CrippenLogP.** It is molecular, carries exact per-atom ground
truth (Crippen contributions), admits a genuine scaffold split, and — the
condition an out-of-sample test actually requires — **took no part in the
13-signal search.** That search read only `results/artifacts/selection` and
`results/artifacts/selection_backbones`. `fidelity_ratio` was therefore
selected without reference to any CrippenLogP data.

**What is weaker about this, stated plainly.** This is
previously-generated-but-unused data, not never-seen data: `crippen` and
`crippen_gps` exist as committed arms at 20 molecules and 2 seeds. I have not
examined their shift behaviour and the signal was not chosen from them, so the
forking path is closed — but "a dataset I never looked at for this question"
is a weaker guarantee than "a dataset that did not exist", and the result
should be read with that discount.

**Unchanged from the original:** the signal (`fidelity_ratio` alone), the
candidate (`faith_drop_only`), the target (absolute `gt_auroc` drop),
seed-pooled arms, positive direction, one-tailed Spearman, p < 0.05
uncorrected, 12-arm minimum, and what each outcome licenses. **No other
signal will be substituted if this one fails.**

**Powering.** The existing CrippenLogP arms give only 10 (5 attributors × 2
backbones), below the pre-registered minimum of 12, so peeking at them would
be underpowered by this document's own rule. `configs/crippen_oos.yaml`
therefore runs 5 backbones × 6 attributors = **30 arms** at the selection
sweep's budget (200 molecules, 3 seeds, 180 cell runs). The 30 arms are fixed
here, before the run, so the arm count cannot be adjusted after seeing the
coefficient.

**One further deviation, declared now:** CrippenLogP is a regression task, so
`accuracy` is undefined on it. This does not touch the pre-registered
candidate — `faith_drop_only` needs no accuracy term — but it does mean the
`excess` variant cannot be computed here at all. That variant was already
excluded by the original document, and it stays excluded; it is not being
dropped now because of anything seen in the data.
