# Pre-registration 2: a powered synthetic transfer test of `fidelity_ratio`

**Written and committed before any model was trained, any attribution computed
or any score produced on this data.** The git history of this file is the
evidence. If its first commit is not earlier than the commit adding the
`synthetic_transfer` artifacts, this document is worthless and the test it
describes must be treated as exploratory.

This is a **separate** test from the CrippenLogP one in
`PREREGISTRATION_shapeggen.md`. That document stands unchanged and its test
runs as fixed there. This one exists because that test cannot be powered.

## Why a second test, and why synthetic

`results/SHIFT_DETECTOR.md` searched 13 label-free signals for one whose
change under distribution shift predicts the loss of ground-truth
localisation. None survived correction for having looked 13 times. The
nearest miss was `fidelity_ratio` (ρ = +0.247), which cannot be cited from
that search because the search chose it.

The molecular out-of-sample test uses CrippenLogP and yields 30 arms. As
Amendment 2 of that document records, 30 arms give **power 0.37** against the
predicted effect: likelier to miss a real effect of that size than to find
one. A null there is uninformative, and no molecular data this project holds
can fix that — every other molecular ground-truth dataset was inside the
search, and 80% power needs 101 arms.

ShapeGGen is a *generator*. Fresh parent graphs can be built to order, and
each is an independent dataset, so arms can be added until the test is
powered. The cost is stated plainly and is not small: **these are generated
graphs, not molecules.** This test therefore answers a neighbouring question —
*does the signal work on synthetic structure at all* — and not *does it work
on chemistry*. This paper's own §"Separating the attributor from the backbone"
shows rankings do not transport readily between settings, and that objection
applies to this result too. It is run because a powered answer to the
neighbouring question is worth more than an unpowered answer to the real one,
not because it substitutes for it.

**It is a synthetic transfer test. It is not a scaffold replication**, and it
must not be described as one anywhere in the manuscript.

## The shift, defined before any score exists

"Scaffold shift" is unavailable here: ShapeGGen graphs carry no Bemis–Murcko
scaffold, which is why Amendment 1 of the other document dropped it as a test
set. The shift is therefore defined structurally, and fixed here.

ShapeGGen builds one parent graph by planting `num_subgraphs` motif instances
("houses") into a background and connecting them. Every node carries a motif
id: `0` for background, `1..k` for the motif it belongs to. The adapter in
`molsanity/data/datasets.py` turns each node into one instance — its k-hop
enclosing subgraph, where k is the message-passing depth — and the node's
ground-truth rationale is the motif(s) in its 1-hop neighbourhood. **The
held-out structure is therefore the ground-truth rationale itself**, which is
a closer analogue of scaffold holdout than scaffold holdout is of itself.

**Motif-holdout split.** Motifs are ordered by id. The last 35% are assigned
to test, the 10% before them to validation, the rest to train. An instance
goes to the fold of the motif side its rationale lies on. **An instance whose
rationale spans two sides is discarded**, from every fold.

**Why discard rather than assign.** Measured, before this was written: across
six generator settings the motif co-occurrence graph is always a *single
connected component* spanning 100% of motifs, so no partition of motifs exists
that no instance straddles. Dropping the straddling instances is what makes
the holdout clean; assigning them to either side would put a test instance's
rationale motif into training and make the "shift" nominal, which is the exact
defect that disqualified ShapeGGen's scaffold split.

**The control.** The random split runs over the **same retained pool** — the
instances left after the boundary drop — so the two splits differ only in how
that pool is partitioned, not in which instances exist. Comparing a shift
split against a random split over a *different* instance set would confound
the shift with the discard.

**Validity gate, fixed in advance.** The run is void as a shift regime, and
reported as void rather than as a null, unless on every dataset:

* **Leakage is exactly 0%** — no test instance's rationale motif appears as
  the rationale of any training instance. Measured and logged per dataset.
* **The boundary drop is under 35%** of instances. Above that the retained
  pool is a different population, not a partition of one.
* **Both classes are present** in train and test.
* **At least 10% of instances sit in multi-member motif groups**, the same
  degeneracy guard the scaffold splitter already applies.

## Generator settings, fixed

`model_layers=2`, `num_subgraphs=50`, `subgraph_size=10`,
`prob_connection=0.05`, `max_tries_verification=30`, and parent seeds
**0, 1, 2, 3** — one dataset each. These are the settings measured to build
reliably and to give ~500 instances per parent with a ~20% boundary cost. They
are fixed here so they cannot be tuned after seeing a coefficient.

## The prediction, stated before looking

Identical to the other document in every respect that can be identical.

**Signal.** `fidelity_ratio`, and only `fidelity_ratio`. No substitution on
failure, and no other signal's result from this data will be reported as a
finding.

**Candidate.** `faith_drop_only` — the absolute drop in cell-mean
`fidelity_ratio` from the random split to the motif-holdout split.

**Target.** The absolute drop in cell-mean `gt_auroc` over the same two
splits. Absolute, not fractional, for the reason in `LIMITATIONS.md`.

**Unit.** One arm = one (dataset, backbone, attributor), seeds pooled first.

**Direction.** Positive.

**Test.** Spearman ρ, one-tailed in the positive direction.

**Threshold.** p < 0.05, uncorrected. One signal, one candidate, one test.

**Arms.** 4 parent graphs × 5 backbones × 6 attributors = **120**, fixed here
before the run so the count cannot be adjusted after seeing the coefficient.
SubgraphX is excluded, as in every other sweep.

## Power, and what each outcome licenses

This is the whole point of the second test, so the arithmetic is stated up
front rather than produced afterwards. Against the predicted ρ = 0.247, at
one-tailed α = 0.05:

| arms | power |
| --- | --- |
| 30 (the molecular test) | 0.37 |
| 101 | 0.80 |
| **120 (this test)** | **0.85** |

At 0.85 power a null is informative, which it is not at 0.37. That difference
is the entire reason this run exists.

* **p < 0.05, ρ positive — CONFIRMED.** The signal predicted lost
  localisation on data it was not selected from, in a powered test. Reported
  with its effect size as rank variance, and explicitly as *synthetic
  structure*, with the transport caveat attached. Not a tool; a result.
* **p ≥ 0.05 — NOT CONFIRMED, and this time informative.** With 0.85 power,
  a null makes an effect of the predicted size unlikely *on this kind of
  data*. The paper may then say that the fidelity-family signal is not merely
  unvalidated but probably not there at the size the original search
  suggested. It may **not** say the effect is impossible, nor that no
  label-free signal of any kind exists: 0.85 is not 1.00, a smaller effect
  than ρ = 0.247 remains compatible with a null here, and synthetic structure
  is not chemistry.
* **Validity gate failed — VOID.** Reported as a run that did not produce a
  shift regime, not as a null. No coefficient quoted.
* **Fewer than 101 arms completing — UNDERPOWERED.** If cells fail and the
  arm count falls below the 80% mark, the result reverts to the weaker
  reading of the molecular test and is reported as not powered. The count of
  completed arms is reported either way.

## Disclosures

**Structural probing already done.** Choosing the generator settings and
establishing that the holdout can be clean required building parent graphs at
seeds 0 and 1 with these settings and measuring their structure: instance
counts, motif counts, co-occurrence components, boundary-drop fraction,
leakage and label balance. The numbers quoted above come from those probes.
**No model was trained, no attribution computed and no audit score produced**,
so nothing about the quantities under test was seen. The probes are disclosed
because the settings were chosen with their help, which is a researcher degree
of freedom even when no outcome was observed, and because seeds 0 and 1 are
among the four the run will use.

**What was not done.** The signal was not re-chosen, the direction was not
re-derived, and no shift-versus-random contrast of `fidelity_ratio` or
`gt_auroc` was computed on any ShapeGGen data at any point.

**Prior ShapeGGen data exists and is not reused.** `results/artifacts/audit`
holds 14 ShapeGGen cells at 50 molecules from the default generator settings
and its degenerate scaffold split. Those cells take no part in this test; this
run builds fresh parents under the settings fixed above, and the arms are
disjoint.

---

## Amendment 1 — 2026-12-21: the validity gate never asked whether the target is measurable

**Written while the run is still in flight and before any coefficient, any
`gt_drop`, any `faith_drop` or any distribution of `gt_auroc` from this run
has been read.** What had been read when this was written is recorded under
*Exactly what was seen* below. The git history of this file against the
commit that adds `results/synthetic_transfer/` is the evidence.

**Why.** The first pre-registration's test ran today on CrippenLogP and did
not confirm. Examining it afterwards showed something the gate had not been
built to catch: every structural condition passed, and yet **no attributor
reached 0.60 `gt_auroc` on any arm, on either split** — the planted answer was
not recoverable at all, even on the unshifted control. The registered target
was the *drop* in `gt_auroc`, so the test had been asking whether a signal
predicts a change between two coin-flips. That is not a null. It is a
measurement of nothing, and `LIMITATIONS.md` now records it as such.

The validity gate above inherits exactly that blind spot. Leakage, boundary
drop, class presence and group degeneracy are all properties of the *split*.
None of them is a property of whether the quantity under test can be measured.
All four can pass on a dataset where the target is dead. This amendment adds
the missing condition, and it must be added now or not at all: once the
coefficient is read, a threshold on the target is a threshold chosen with
knowledge of the result.

**The condition, fixed here.** An arm is **target-measurable** when its
cell-mean `gt_auroc` on the *random* split — the unshifted control, where
recovery should be easiest — is at least **0.60**.

That number is not new and is not chosen for this data. It is `WEAK_FLOOR` in
`scripts/crippen_posthoc.py`, committed earlier today for the post-hoc
examination of the first test, before this run produced an arm. It is reused
unchanged precisely so that it cannot have been fitted here.

**What the condition does and does not change.**

* The **primary registered outcome is unchanged**: Spearman ρ, one-tailed
  positive, over all usable arms, exactly as fixed above. This amendment adds
  no filter to it. The headline result of this test is the same number it
  would have been without this paragraph.
* A **declared secondary** is added: the same test restricted to
  target-measurable arms, reported alongside the primary with its own arm
  count and its own power. It is labelled secondary in every report.
* A **fifth validity condition** is added, and it is the only one that can
  change a verdict: if **fewer than 12 arms are target-measurable** — the same
  `MIN_ARMS` floor the test already uses — the run is reported as **VOID for
  the same reason CrippenLogP was void**, not as a null, and no claim about
  the signal's absence is drawn from it. Between 12 and 101 measurable arms
  the secondary is reported as underpowered.

The asymmetry is deliberate. A void verdict is the one outcome that cannot be
manufactured by filtering, because it is the refusal to report a result at
all. Restricting the arms could only ever *help* the signal look better, so
the restricted test is secondary and the unrestricted one stays primary.

**Exactly what was seen before this was written.** Full disclosure, because
the value of an amendment is entirely in when it was written:

* The cell tally: 385 of 720 cell-runs complete, 0 failed.
* Arm counts: 65 arms formed, 64 with both halves present.
* The names of the datasets, backbones and attributors appearing so far.
* The structural validity gate, computed before the run and already committed
  as `results/synthetic_transfer_validity_gate.json` (verdict PASS).
* **One `gt_auroc` value, incidentally.** A `PROGRESS.md` line printed while
  tailing the run log read `ShapeGGenT2 | GINE | PGExplainer | done |
  acc=0.81 gt_auroc=0.5886…`. That is a single random-split cell out of 720.
  It is disclosed because it was seen, it was not sought, and no further
  `gt_auroc` was read after it. It happens to sit just below the 0.60 floor,
  which is noted here so that nobody has to wonder later whether the floor was
  placed around it: a floor chosen to flatter the run would have been placed
  below that value, not above it.

**What was not seen.** No `gt_drop`, no `faith_drop`, no coefficient, no
p-value, no per-dataset or per-arm distribution of `gt_auroc`, and no
comparison of any kind between the random and motif splits.
