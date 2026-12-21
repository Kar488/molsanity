# Pre-registration 3: the detector test on a real-molecule answer key

**Written and committed before the models it tests exist.** No checkpoint for
any backbone other than GINE has been trained on these endpoints, no
`fidelity_ratio` has been read for any arm of this test, and no coefficient of
any kind has been computed between the two quantities below. The git history of
this file against the commit that adds `results/artifacts/mmp_shift/` is the
evidence.

This is the test the first two could not be. Pre-registration 1 ran on
CrippenLogP and was void: no attributor recovered its key, so the registered
target had no measurable variation. Pre-registration 2 confirmed, but on
generated graphs with planted motifs — synthetic structure, not chemistry. This
one asks the same question on **real molecules with an answer key made of
laboratory measurements**.

## Why this is now possible, and what was done first

`results/MMP_KEY.md` built a per-atom key from matched molecular pairs: two
molecules differing by one substituent, both measured, the changed atoms taken
as the cause of the measured difference. 74,129 pair-level entries.

`results/MMP_RECOVERABILITY.md` then asked Amendment 1's question — whether any
attributor recovers that key at all — **before this document was written**, and
on purpose, because the answer determines which endpoints may legitimately
appear in it. On GINE, against a same-size random fragment of the same molecule
as control:

| endpoint | median AUROC | control | median lift | arms with lift > 0 |
| --- | --- | --- | --- | --- |
| KSOL | 0.748 | 0.500 | **+0.254** | 21 of 24 |
| LogD | 0.584 | 0.493 | **+0.088** | 20 of 24 |
| MLM CLint | 0.451 | 0.501 | **−0.050** | 8 of 24 |

**MLM CLint is excluded from this test, by this document, for that reason.**
Its attributors rank the experimentally implicated atoms *below* the molecule's
other atoms, consistently and on every checkpoint. Including it would repeat the
CrippenLogP failure with the sign reversed. The exclusion is recorded here
rather than discovered later, and MLM CLint is reported alongside the result as
a measured exclusion, never dropped silently.

## The prediction, stated before the data exists

Identical to both earlier documents in every respect that can be identical.

**Signal.** `fidelity_ratio`, and only `fidelity_ratio`. No substitution on
failure. No other signal's result from this data will be reported as a finding.

**Candidate.** `faith_drop_only` — the absolute drop in cell-mean
`fidelity_ratio` from the random split to the scaffold split.

**Target.** The absolute drop in **pair-level key AUROC** over the same two
splits, computed as `scripts/mmp_recoverability.py` computes it: for one
large-change matched pair and one of its molecules, whether the attributor
ranks the swapped atoms above that molecule's other atoms, averaged over the
arm's pairs. Absolute, not fractional.

This is a different target from the earlier documents, which used `gt_auroc` on
a per-molecule mask. It has to be: `MMP_KEY.md` establishes that the
per-molecule aggregation of matched-pair evidence collapses, so the pair is the
unit. The substitution is forced by the key's construction and is fixed here,
before any coefficient, rather than chosen later from two available targets.

**Unit.** One arm = one (endpoint, backbone, attributor), seeds pooled before
the drop is taken.

**Direction.** Positive.

**Test.** Spearman ρ, one-tailed in the positive direction.

**Threshold.** p < 0.05, uncorrected. One signal, one candidate, one test.

**Arms.** 2 endpoints × 5 backbones × 4 attributors = **40**, fixed here before
the run. GNNExplainer is **excluded and the reason is measured**: on these
regression checkpoints its node mask is identically zero, so it ranks nothing
and produced 18 of 18 undefined arms in the recoverability check. PGExplainer
is excluded because its wrapper supports classification only. SubgraphX is
excluded as in every other sweep.

## Power, stated before the result

Against the ρ = 0.247 the original 13-signal search reported, at one-tailed
α = 0.05:

| arms | power |
| --- | --- |
| 25 (the CrippenLogP test) | 0.32 |
| **40 (this test)** | **0.46** |
| 101 | 0.80 |
| 120 (the synthetic test) | 0.86 |

**This test is underpowered against that effect and this document says so in
advance.** 40 arms is what two recoverable endpoints and five backbones
provide; there is no third recoverable endpoint to add, because MLM CLint was
measured and excluded. The consequence is fixed here:

* **p < 0.05, ρ positive — CONFIRMED.** The signal predicted lost localisation
  of a measurement-derived key on real molecules. Reported with its effect size
  as rank variance, with the real-molecule scope stated and no claim that it
  generalises beyond these two endpoints.
* **p ≥ 0.05 — NOT CONFIRMED, and weakly so.** At 0.46 power this is closer to
  the CrippenLogP situation than the synthetic one: a null is more likely to be
  a miss than an absence. It may be reported as a failure to replicate on real
  molecules. It may **not** be reported as evidence that the effect is absent,
  and the synthetic confirmation is **not** withdrawn on this evidence.
* **Validity gate failed — VOID.** As below.
* **Fewer than 12 arms completing — UNDERPOWERED, not tested.** No coefficient
  quoted.

## Validity gate, fixed in advance

Carrying Amendment 1's condition forward, because that amendment exists
precisely so the next document would not need to learn it again. The run is
**void rather than null** unless, on each endpoint:

* **At least 12 arms are target-measurable** — key AUROC ≥ 0.60 on the
  *random* (control) split. The control split only: letting the shift half
  decide which arms test it would let the quantity under test choose its own
  jury.
* **The median control lift is positive** on the random split — the arms beat a
  same-size random fragment of the same molecule. An AUROC above 0.60 that does
  not beat that control is a statement about where attribution mass sits, not
  about the key.
* **Both splits produce records** for every arm counted.

The floor is 0.60, `crippen_posthoc.WEAK_FLOOR`, unchanged from the two earlier
documents and from the recoverability check.

## Disclosures

**What has been computed on this key already.** The recoverability check, on
GINE only, on all three endpoints, on 60 pairs per arm, reported in
`results/MMP_RECOVERABILITY.md` and quoted above. It used **the random and
scaffold checkpoints together without distinguishing them**, so it is a
measurement of recoverability overall and not of either split; no split
contrast, no drop and no coefficient was computed from it. That is why the
numbers above cannot stand in for this test's target.

**What the key's construction already cost.** Three labelling rules were tried
before the pair was kept as the unit (`MMP_KEY.md`). That search was over the
*key*, not over any result: no attribution had been scored against any version
of it when the rule was fixed. It is disclosed because it is a researcher degree
of freedom even so.

**What has not been done.** No backbone other than GINE has been trained on
these endpoints. No `fidelity_ratio` has been read for any arm of this test. No
split contrast of either quantity has been computed on this key at any point.

**Threats this document cannot remove.** The key labels *atoms that caused this
difference*, not *atoms that matter* — the core may be essential and merely
constant. One backbone family dominated the recoverability evidence. And a
matched pair's rationale is always a small peripheral fragment, which is why the
random-fragment control is part of the validity gate rather than a robustness
check.

---

## Amendment 1 --- 2026-12-21: one stated exclusion reason was an artefact

**Written while the run is still training. No cell of this test has been
landed, no `fidelity_ratio` of any arm has been read, and no coefficient
between the candidate and the target has been computed.** The git history of
this amendment against the commit that adds `results/artifacts/mmp_shift/` is
the evidence, as it is for the document above.

### What was wrong

The document above excludes GNNExplainer and gives a measurement as the reason:
"on these regression checkpoints its node mask is identically zero, so it ranks
nothing and produced 18 of 18 undefined arms in the recoverability check."

That measurement was an artefact of the script that produced it.
`build_attributor(name, model)` defaults `task="graph-classification"`, which
sets the explainer's mode to `multiclass_classification`. Applied to a
one-output regression head, GNNExplainer's objective is degenerate and the mask
comes back identically zero. `scripts/mmp_recoverability.py` never passed the
argument. The 18 undefined arms were undefined **by construction**, and the
sentence above attributes to the checkpoints what belonged to the call. On
`gine_01cf05febeb155e4.pt` the mask has one unique value in classification mode
and 24 in regression mode.

`run_all.run_cell` has always passed `task=task`, so no cell of this run, and no
committed result anywhere in the repository, is affected.

### What the corrected measurement says

`results/MMP_RECOVERABILITY.md` was re-run with the task taken from each
checkpoint's own payload and `ig_steps` from the run budget --- 90 arms in place
of 72, because GNNExplainer now produces scores.

**The four gradient attributors are materially unchanged.** Their per-attributor
medians are identical to three decimals except IntegratedGradients, which moved
by 0.001 because `ig_steps` is now 50 rather than the library default of 25.
Restricted to the four attributors this test uses, the endpoint picture that
justified every other decision in the document above is unchanged:

| endpoint | arms | AUROC median | control | lift median | lift > 0 |
| --- | --- | --- | --- | --- | --- |
| KSOL | 24 | 0.748 | 0.500 | +0.254 | 22 of 24 |
| LogD | 24 | 0.584 | 0.494 | +0.088 | 20 of 24 |
| MLM CLint | 24 | 0.437 | 0.501 | **-0.063** | 8 of 24 |

**MLM CLint's exclusion stands, on corrected numbers.** Its median lift over the
four gradient attributors is -0.063 where the first measurement said -0.050;
the sign, the magnitude and the 8-of-24 count are the same finding.

**GNNExplainer's exclusion stands, for a different and now real reason.** It is
not that it ranks nothing. It is that it ranks the experimentally implicated
atoms *below* the rest, on every arm: 0 of 18 above chance, AUROC 0.099 to
0.500, lift -0.417 to -0.006, median -0.183, negative on all three endpoints.
That is the same condition MLM CLint fails, and the document above excludes on
exactly that condition.

### What changes, and what does not

**The arm set does not change.** 2 endpoints x 5 backbones x 4 attributors = 40,
as fixed above. The signal, the candidate, the target, the unit, the direction,
the test, the threshold, the power table and the validity gate are all
unchanged. Nothing in this amendment relaxes a condition or adds an arm.

**What changes is a sentence of justification**, from a false one to a measured
one, and the correction is recorded rather than applied silently. Had the
corrected numbers put GNNExplainer or MLM CLint back inside the arm set, this
amendment would have had to say so and the config would have had to grow; it is
reported here that they did not, which is a weaker claim than it would have been
had it gone the other way, and is stated in those terms deliberately.

### One further disclosure

**GuidedBackprop scores 97 of 120 molecules per arm, not 120**, because its
attribution is constant across the atoms of roughly one molecule in five, which
ranks nothing. This was visible in the corrected run and is disclosed now rather
than discovered in the result. It does not change the arm set: an arm whose
score rests on 97 molecules instead of 120 is still an arm, and the pre-registered
unit is the arm. It does mean GuidedBackprop's target is estimated from fewer
pairs than the other three attributors', which is a difference in precision
between arms and not a difference in what is being measured.

---

## Amendment 2 --- 2026-12-21: a partial look at the target, disclosed in full

**Still written before any cell of this test has landed and before any
`fidelity_ratio` of any arm has been read.** No coefficient between the
candidate and the target exists.

### What was looked at, and why

The document above makes the validity gate turn on key AUROC **on the random
(control) split**. `results/MMP_RECOVERABILITY.md` measures key AUROC on GINE
but mixes the random and scaffold checkpoints, as Amendment 1 and the
disclosures above both state. To forecast whether the gate can pass at all ---
LogD's pooled median is 0.584, *below* the 0.60 floor, so a gate failure was
foreseeable --- the committed recoverability arms were split by which
checkpoint belongs to which split, using the pipeline's own checkpoint
identity.

That computation cannot produce the control column alone. Separating the
checkpoints produces both, so **the target's value on both splits, for GINE, on
all three endpoints, has now been seen.** Stating it plainly rather than
describing it:

| endpoint | split | checkpoint-arms | >= 0.60 | AUROC median | lift median |
| --- | --- | --- | --- | --- | --- |
| KSOL | random | 12 | 12 | 0.829 | +0.334 |
| KSOL | scaffold | 12 | 7 | 0.662 | +0.148 |
| LogD | random | 12 | 7 | 0.615 | +0.120 |
| LogD | scaffold | 12 | 4 | 0.518 | +0.031 |
| MLM CLint | random | 12 | 3 | 0.416 | -0.085 |
| MLM CLint | scaffold | 12 | 3 | 0.508 | -0.013 |

Four attributors, three seeds, 60 pairs each. GINE contributes 4 of each
endpoint's 20 registered arms once seeds are pooled, so this is a look at the
target for **8 of the 40 arms**, on one backbone of five.

### What this does and does not compromise

It does **not** touch the candidate. No `fidelity_ratio` has been read for any
arm of this test, on either split, so no pair of quantities has been put
side by side and no coefficient could have been computed from what was seen.
The test's coefficient is a rank correlation between the two, and only one of
them has been looked at.

It does mean the target's **direction** on GINE is known in advance: key AUROC
falls from the random split to the scaffold split on both recoverable
endpoints. That is the sign the document predicts, and a reader is entitled to
know it was visible before the result. It is a property of the target alone and
says nothing about whether the signal tracks it, which is the entire question.

### What is NOT changed

Nothing. Not the arm set, not the signal, not the candidate, not the target,
not the unit, not the direction, not the threshold, not the power table, not
the validity gate, not the floor. In particular the floor stays at 0.60 **even
though the forecast below says LogD may fail the gate at that floor.** Lowering
it now, with the target's control-split values in hand, is exactly the
researcher degree of freedom this document exists to prevent.

### The forecast, recorded so it cannot be claimed afterwards

On the control split GINE clears the floor on 7 of 12 LogD checkpoint-arms.
If the other four backbones behave similarly, roughly 12 of LogD's 20
registered arms would be target-measurable --- against a gate that requires at
least 12. **LogD's gate is therefore at genuine risk, and the run may be VOID
rather than null or confirmed.** KSOL's is not: 12 of 12.

This is written down now so that a void outcome reads as something that was
foreseen and accepted at the stated floor, and a passing outcome reads as
something that was not assumed. If the gate fails, the pre-registered
consequence applies unchanged: void, with the coefficient reported only so it
cannot be computed again later and presented as new.
