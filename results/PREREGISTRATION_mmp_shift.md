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
