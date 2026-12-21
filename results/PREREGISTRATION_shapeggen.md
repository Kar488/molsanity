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

**One deviation, declared now:** CrippenLogP is a regression task, so
`accuracy` is undefined on it. This does not touch the pre-registered
candidate — `faith_drop_only` needs no accuracy term — but it does mean the
`excess` variant cannot be computed here at all. That variant was already
excluded by the original document, and it stays excluded; it is not being
dropped now because of anything seen in the data.

---

## Amendment 2 — the inference rule was wrong (2026-12-20, before any score)

**Committed before the replacement run was launched and before any
out-of-sample coefficient existed.** Same standard as Amendments 0 and 1.

This amendment corrects **this document**, not the data. Two of its claims
were wrong, and one of them would have let us publish an overclaim.

### 2a. A nonsignificant result does not refute the signal

The original "What each outcome licenses" said that `p ≥ 0.05` would show the
nearest miss "was the luckiest of 13 draws" and that the fidelity-family
result should be "explicitly withdrawn as a candidate". **That inference is
invalid**, and the arithmetic says so plainly. For the effect actually
predicted (ρ = 0.247), a one-tailed Spearman test at α = 0.05 has:

| arms | power to detect ρ = 0.247 |
|---|---|
| 12 (this document's floor) | 0.19 |
| 30 (the CrippenLogP run) | 0.37 |
| 50 | 0.53 |
| 101 | 0.80 |

At 30 arms the test is **more likely to miss a real effect of that size than
to find it**. The smallest effect this design can detect at 80% power is
ρ = 0.445, nearly twice the effect predicted. A null here is therefore
consistent with both "there is nothing" and "there is something of the
predicted size and we could not see it", and nothing in the result
distinguishes them.

The 12-arm floor was itself badly calibrated: it was chosen as a round number
for "enough to compute a rank correlation", not from any power argument, and
19% power is not a floor worth having. It is retained only as the point below
which no coefficient is computed at all.

**The outcome space is corrected to two, not three:**

* **p < 0.05, ρ positive — CONFIRMED.** Unchanged, and still meaningful: a
  test can find an effect it was underpowered to guarantee finding. Reported
  with its effect size (ρ² as rank variance) and as one dataset, not a tool.
* **p ≥ 0.05 — NOT CONFIRMED.** The prediction did not replicate out of
  sample *in a test underpowered to refute it*. The paper reports that no
  label-free detector was **validated**, which is the claim the evidence
  supports. The fidelity-family signal is **not** reported as a fluke, is
  **not** withdrawn as false, and is **not** cited as support either. It
  stands as an untested lead, with the power figure stated so a reader can
  see why.
* **Fewer than 12 arms — NOT TESTED.** Unchanged.

"Refuted" is removed as an available outcome of this test. No run reachable
with this project's out-of-sample data can supply it: 80% power needs 101
arms, and CrippenLogP admits 30 (5 backbones × 6 attributors on one dataset).
Every other molecular ground-truth dataset is in-sample. **We state that as a
limit rather than hiding it behind a null**, and the power figure is computed
by `scripts/preregistered_test.py` from the pre-registered effect size, not
quoted from here.

### 2b. The ShapeGGen audit is larger than Amendment 1 implied

Amendment 1 corrected the original claim that ShapeGGen was "never audited".
Measured precisely: `results/artifacts/audit` holds **14 ShapeGGen cells**
(1 backbone × 7 attributors × 2 nominal splits) at **50 molecules each**, not
a small spot check. ShapeGGen was never a candidate test set by the time of
Amendment 1 and is not one now, so this does not change the design — but the
record should be accurate about how much of it already exists.

**Disclosed peek.** In the course of confirming the above I read `gt_auroc`
on all 14 of those ShapeGGen cells, on both nominal splits. I did not read
`fidelity_ratio` on them and computed no correlation of any kind. ShapeGGen
is not the test set, so this does not touch the CrippenLogP test; it is
recorded because a pre-registration that only discloses the peeks that turned
out to be harmless is not a pre-registration.

### 2c. What this test is, named correctly

With CrippenLogP as the test set the term "scaffold shift" is literal, not a
courtesy: CrippenLogP is molecular, its Bemis–Murcko scaffold split is
genuine, and the repository's degeneracy guard does not fire on it. Had
ShapeGGen been retained, the honest name would have been a **synthetic
transfer test** and not a scaffold replication, because its splitter puts
every graph in its own bucket. That alternative was abandoned for exactly
that reason, not renamed.

**Still unchanged from the original:** the signal (`fidelity_ratio` alone),
the candidate (`faith_drop_only`), the target (absolute `gt_auroc` drop),
seed-pooled arms, positive direction, one-tailed Spearman, p < 0.05
uncorrected, the 12-arm floor, and the 30 arms fixed by
`configs/crippen_oos.yaml`. **No other signal will be substituted if this one
fails.**

---

## Amendment 3 — 2026-12-21: the design asked for an attributor the task cannot run

Written after `configs/crippen_oos.yaml` finished and **before any correlation
coefficient was computed**. The run's cell tally was read; no arm's
`fidelity_ratio`, no arm's `gt_auroc`, and no relation between them was looked
at before this amendment was committed.

### 3a. What happened

The run completed 150 of 180 cell-runs. All 30 failures share one cause,
recorded identically in `logs/`:

> `PGExplainer wrapper currently supports classification only.`

CrippenLogP is a regression target. PGExplainer therefore cannot produce an
attribution for it at all — 5 backbones × 1 attributor × 2 splits × 3 seeds =
the 30 missing cell-runs exactly. Nothing failed intermittently, nothing
failed for a reason that a re-run would fix, and no cell failed for any other
reason.

### 3b. This was my error, and it was discoverable without any data

The limitation is a static property of the wrapper, visible by reading it. It
was knowable when Amendment 1 fixed the design on CrippenLogP and I did not
check. Fixing "30 arms (5 backbones × 6 attributors)" in a pre-registration
for a regression dataset was asking for a number the task could never supply.

### 3c. The corrected arm count, and what it costs

The achievable count is **25 arms** (5 backbones × 5 attributors), not 30.
Recomputed from the same pre-registered effect size ρ = 0.247, by the same
function, with nothing else changed:

| arms | power to detect ρ = 0.247 | smallest ρ detectable at 80% |
|------|---------------------------|------------------------------|
| 25 (achievable) | 0.32 | 0.485 |
| 30 (registered) | 0.37 | 0.445 |
| 101 | 0.80 | 0.246 |

The test was already more likely to miss a real effect of the predicted size
than to find it; it now misses slightly more often. The conclusion Amendment 2
reached is unchanged and, if anything, firmer: **a null from this test is "not
confirmed", never "refuted"**, and the arithmetic above is why.

### 3d. What is NOT changed

25 is above the pre-registered 12-arm floor, so the test proceeds as
registered rather than being declared inconclusive. The signal
(`fidelity_ratio` alone), the candidate (`faith_drop_only`), the target
(absolute `gt_auroc` drop), seed-pooled arms, the positive direction, the
one-tailed Spearman at p < 0.05 uncorrected, and the 12-arm floor are all
unchanged. **No signal is substituted, and no attributor is added to make the
count back up.** The honest report is 25 arms with power 0.32, not 30 arms
obtained by relaxing something else.
