# Pre-registration 4 (DRAFT, CONDITIONAL, DECLINED): widening the real-molecule answer key

**Status: DECLINED by the author on 2026-12-22. Never in force. No test has
ever run under this document and none will under this version of it.**

Its trigger condition *was* met: Pre-registration 3's gate failed on LogD at
10 measurable arms of the 12 required, and that run is void. This document was
therefore live, and the author chose the alternative it names in "The
alternative this document does not pretend away" below --- accept the void,
ship with the synthetic confirmation, and do not buy the endpoint expansion.

It is kept rather than deleted. A contingency that was written, triggered,
costed and then declined is part of the record of how the void was handled; a
deleted one leaves only the decision and none of the reasoning. Anyone
reviving it should start from the step-2 result recorded below, which already
damages its power calculation, and should re-date and re-commit it as a new
document rather than treating this text as a standing commitment.

Original status header, kept verbatim:

> **Status: draft. Not in force. No test is running under this document.**
>
> It takes effect only if Pre-registration 3's validity gate fails and the
> matched-pair run is declared VOID. If that gate passes, this file is deleted
> and nothing in it was ever a commitment.

**Written blind.** At the time of writing, 217 of Pre-registration 3's 240
cells had landed, **no `fidelity_ratio` had been read for any arm of that
test**, and no coefficient between its candidate and its target existed. The
git history of this file against the commit that adds
`results/artifacts/mmp_shift/` is the evidence, exactly as it is for
Pre-registration 3. The reason for writing it now rather than after the verdict
is that a contingency design written *after* seeing a failed coefficient cannot
be distinguished from a design chosen to rescue it.

---

## Why the obvious contingency does not work

The plan recorded against a void outcome was "a fourth pre-registration
restricted to KSOL with more arms". The first half of that is sound; the second
half is arithmetically impossible as stated, and this document exists mainly to
say so.

KSOL is the endpoint whose key is demonstrably readable: 12 of 12
control-split checkpoint-arms clear the 0.60 floor, median AUROC 0.829, median
lift +0.334 (`results/MMP_RECOVERABILITY.md`, split by checkpoint identity in
Amendment 2 of Pre-registration 3). Restricting to it removes the endpoint that
may void the test. But the arm count is the product of endpoints, backbones and
attributors, and dropping LogD halves it.

Computed with `scripts/preregistered_test.py::power`, the function both earlier
documents used, against the same ρ = 0.247 and one-tailed α = 0.05:

| design | arms | power |
| --- | ---: | ---: |
| KSOL only, 5 backbones × 4 attributors | 20 | **0.273** |
| KSOL only, 5 × 5 (Deconvolution added) | 25 | 0.322 |
| Pre-registration 3 as registered (2 endpoints) | 40 | 0.456 |

**A KSOL-only test is weaker than the test it would replace.** It would trade a
void outcome for an underpowered null, which on this project's own stated
reading is the worse of the two: a null at 0.27 power is almost uninterpretable,
and Pre-registration 3 already forbids reporting such a null as evidence of
absence.

So restriction alone is not the contingency. Arms have to be added, and the
only question that matters is where they can honestly come from.

## Where arms may come from, and where they may not

### Not from unpooling seeds

Pre-registration 3 fixes the unit as one (endpoint, backbone, attributor) with
**seeds pooled before the drop is taken**. Treating each seed as its own arm
would triple the count at a stroke — 20 becomes 60 — and is rejected here
before it can be tempting. Arms from the same (backbone, attributor) at
different seeds share a dataset, a split and an architecture, and differ only
in initialisation; counting them as independent would inflate the effective
sample against a test whose whole output is a p-value over n. The unit stays
pooled.

### From endpoints the coverage rule already ranks, and which have never been tested

The three OpenADMET endpoints in `molsanity/data/manifest.py` were chosen
**by coverage in the 5,326-row training split, before any result** — the
manifest comment records the rule and the three figures. Measured again here
from `/home/user/msdata/openadmet/expansion_data_train.csv`, all eleven
columns:

| endpoint | molecules with a value | coverage | pair-level key entries |
| --- | ---: | ---: | ---: |
| KSOL | 5128 | 96.3% | 15728 |
| LogD | 5039 | 94.6% | 15653 |
| MLM CLint | 4522 | 84.9% | 12045 |
| **HLM CLint** | **3759** | **70.6%** | **9396** |
| Caco-2 Permeability Efflux | 2161 | 40.6% | 7989 |
| Caco-2 Permeability Papp A>B | 2157 | 40.5% | 7978 |
| MPPB | 1302 | 24.4% | 2465 |
| MBPB | 975 | 18.3% | 2059 |
| MGMB | 222 | 4.2% | 816 |

Three facts follow, and none of them was known when Pre-registration 3 was
written.

1. **`results/MMP_KEY.md` already contains a key for all nine**, 74,129
   pair-level entries in total. The key is not the constraint.
2. **Only three have a `DatasetSpec`**, so only three can be trained on. The
   other six were never excluded on evidence — they fell below a coverage
   cutoff that was set for a different purpose.
3. **HLM CLint is the next endpoint by that same pre-committed rule**, with
   3,759 molecules carrying a value and 9,396 key entries. Its recoverability
   **has never been measured**, in either direction.

**Correction to the coverage figure, measured after this file was first
written.** 3,759 is the count of rows with a value; it is not the count the
model trains on. Loading `OpenADMET-HLM` drops a further **164 non-positive
clearance readouts**, which have no logarithm and are dropped and counted
rather than clipped to a floor — a floor would invent a measurement and put it
in the training target. The trainable set is **3,595 molecules** (5,326 rows −
1,567 with no HLM value − 164 non-positive − 0 unparseable), SHA-256
`2b1d5cfb8823`. That is still within 29% of LogD's 5,039, which trains to
r² = 0.750 on a scaffold split with MPNN, so the conclusion is unchanged; the
number is corrected here because the first version of this file quoted the
pre-drop figure as though it were the training set.

That last point is the substance of this document. MLM CLint was excluded on
measured evidence; HLM CLint has simply never been looked at.

### From one attributor already implemented and exercised

`Deconvolution` is the fifth member of `_CAPTUM_METHODS` and is absent from
Pre-registration 3's four without a stated reason. It is not broken: on the
synthetic ground-truth arm (`results/AUDIT_ANALYSES.md`) it returns GT AUROC
0.543–0.589 across splits and seeds, comparable to GuidedBackprop, with a
measured defect it shares with IntegratedGradients and GuidedBackprop — a
single attribution sign on 44 of 80 molecules. It is admitted here as a fifth
attributor, with that defect disclosed, because excluding it would otherwise be
a choice made with the arm count in view.

`GraphMask` is implemented (`molsanity/attributors/graph_mask.py`) and supports
regression, but appears in **no config and no result in this repository**. It is
**not** admitted. An attributor whose behaviour on these endpoints is entirely
unknown cannot be added to a registered arm set; if it is to be used, it must
first be exercised and measured on its own, as GNNExplainer and Deconvolution
were.

## The gatekeeping step, which comes first and is cheap

This document cannot fix its own arm set, because the endpoints it would use
have not been tested for recoverability. Fixing the set now would commit the
test to endpoints that may invert the key, which is the CrippenLogP failure.

So the order is the one Amendment 1 of Pre-registration 3 established, and for
the same reason — *the answer determines which endpoints may legitimately
appear in the document*:

1. Add a `DatasetSpec` for HLM CLint, and for both Caco-2 endpoints, following
   the three existing OpenADMET specs exactly. Clearance is log10-transformed
   as MLM CLint is; the Caco-2 transform is decided by the endpoint's own
   distribution and recorded before any attribution is scored.
2. Train **GINE only**, both splits, three seeds, on each candidate endpoint.
   Six trainings per endpoint at 3–7 minutes each: **under an hour per
   endpoint**, measured from this run's own log.
3. Run `scripts/mmp_recoverability.py --backbone GINE --endpoint <name>`
   against those checkpoints, with the same same-size random-fragment control.
4. **Publish that table whatever it says**, including endpoints that invert the
   key, exactly as MLM CLint was published.
5. Only then fix this document's arm set, to the endpoints that cleared the
   0.60 floor with positive median lift, and only then train the remaining four
   backbones.

Step 2 is deliberately the cheapest possible probe. The expensive matrix is
never paid for on an endpoint that has not earned it.

## Step 2 has now been run for HLM CLint, and it damages this document

Added 2026-12-22, after the probe and before any coefficient existed.

HLM CLint **cleared** the gate: median AUROC 0.607 against a control of 0.505,
median lift +0.069, 16 of 24 gradient arms above zero lift, 13 of 24 above the
0.60 floor. Full numbers in `results/MMP_RECOVERABILITY.md`. By the rule in
step 5 it is admissible, and this document may name it.

The probe also returned something step 5 does not test for and this document
assumed away. **On HLM CLint the ranking of the gradient attributors reverses.**
InputXGradient 0.763 and Saliency 0.742 clear the floor on 5 of 6 checkpoints
each; IntegratedGradients 0.410 clears it on 1 of 6 and is negative on 4 of 6 —
and IntegratedGradients is the *best* gradient attributor on the other three
endpoints. All five attributors read the same six checkpoints, so this is not
the endpoint's weak model quality (test r2 0.230–0.324) showing through; model
quality is held constant across that comparison.

The power table below multiplies endpoints by backbones by attributors as
though every product were an equivalent arm. That is now measurably false. An
endpoint where two of five attributors recover the key and three do not does
not contribute five arms of the same kind as an endpoint where four of five do.
The nominal arm count overstates the real one, and the tabulated power is
therefore an **upper bound**, not an estimate.

This document does not get to resolve that by picking the attributors that
worked. Dropping IntegratedGradients on HLM CLint while keeping it on KSOL
would select attributors per endpoint on measured performance, which is the
researcher degree of freedom this whole programme exists to close. Either the
arm set is uniform across endpoints and the power is an upper bound that must
be reported as one, or a future document pre-commits to a per-endpoint
attributor rule *before* seeing a fifth endpoint — and this draft does not.

The honest consequence: the figures below stand as written, with the
qualification that they count nominal arms. Whoever puts this document in force
must either accept that or re-derive the power from arms weighted by measured
recoverability, and say which they did.

## What the arm set would be, conditional on step 4

Not fixed here. Recorded so the cost and the power are visible in advance.
**Read with the section above: these are nominal arm counts and the power
column is an upper bound.**

| endpoints clearing the floor | arms (× 5 backbones × 5 attributors) | power |
| --- | ---: | ---: |
| KSOL alone | 25 | 0.322 |
| KSOL + 1 | 50 | 0.534 |
| KSOL + 2 | 75 | 0.690 |
| KSOL + 3 | 100 | 0.799 |

`arms_for_power(0.247, 0.80)` returns **101**. Four recoverable endpoints at
five backbones and five attributors would be the first adequately powered
real-molecule test in this programme; three would be the first to beat the
synthetic test's 0.86 — it would not, and that should be said rather than
implied.

**Everything else is inherited unchanged from Pre-registration 3**: the signal
(`fidelity_ratio`, no substitution on failure), the candidate
(`faith_drop_only`), the target (absolute drop in pair-level key AUROC), the
unit (seeds pooled), the direction (positive), the test (one-tailed Spearman),
the threshold (p < 0.05 uncorrected), and the validity gate **including the
0.60 floor, which is not reopened by this document**. The gate's arm minimum
scales with the design and is set when the arm set is fixed at step 4, at the
same 60% fraction the 12-of-20 minimum represents.

## What it costs

Per endpoint that clears the floor, the full matrix is 5 backbones × 2 splits
× 3 seeds = **30 trainings**. MPNN dominates: six of those at ~133 minutes each
on LogD-sized data is **~13 hours**, against minutes for GCN, GAT and GINE and
rather more for AttentiveFP. Call it **15–18 hours of wall clock per endpoint**
on this four-core box, plus a matched-pair test pass of 1.5–3 hours at the end.

Three additional endpoints is therefore the better part of a week of compute,
run serially because two heavy jobs on this box measurably stall each other.

## The alternative this document does not pretend away

A fourth test is not the only honest response to a void outcome. The other is
to **accept it and ship**: report the void with its coefficient burned, report
the synthetic transfer test as the confirmation it is, and state plainly in
`LIMITATIONS.md` that the real-molecule version of the claim was attempted
twice and reached no verdict either time — once for want of a recoverable key
(CrippenLogP) and once for want of enough measurable arms (matched pairs).

That is a weaker paper than one with a real-molecule confirmation. It is not a
dishonest one, and it costs a week less. Which of the two to take is the
author's decision and is not pre-empted here.

## Conditions under which this draft is void

- The gate passes → delete this file. It was a contingency that did not fire.
- HLM CLint and both Caco-2 endpoints fail the recoverability check → the
  expansion has nowhere to go, the KSOL-only design stands at 0.322 power and
  should not be run, and the alternative above is the only remaining option.
- Any attempt to reach the arm count by unpooling seeds, by lowering the 0.60
  floor, or by admitting GraphMask without first measuring it → this document
  has been violated rather than amended.
