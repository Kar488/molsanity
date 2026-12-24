# Pre-registration 6 — the reliability signal against an activity-cliff key

Written and committed **before the key is built and before any attribution is
scored**. The feasibility probe in `results/CLIFF_ROUTE.md` established only
that a key can be resolved at scale; it scored nothing and tested nothing.

## Why this test exists

Pre-registration 5 returned not confirmed, and the descriptive follow-up showed
why it could not have resolved the question either way: ground-truth
localisation sat at chance (0.490, 95% CI [0.472, 0.508]). A hepatic-clearance
model predicts *how fast*; the site-of-metabolism key says *where*. The model
was never obliged to use the labelled atoms, so a faithful attribution could
have declined to point at them and been right to.

That is the defect this design removes. It does not remove it by assumption. It
removes it by **selecting for models that demonstrably used the atom**.

## The construction

An activity cliff is a matched pair of compounds differing at one position with
a large potency difference. Within the pair everything else is held constant,
so the differing atoms are causal *for that pair* by construction.

Two properties follow, and both are the point:

1. **No portable sign is required.** The matched-pair key of Pre-registration 4
   was void because it demanded an atom's effect hold direction across every
   context — near-additivity, true of lipophilicity and false of potency. A
   single pair demands nothing of other contexts.

2. **The shortcut escape is closed by selection.** Two compounds differing at
   one position by at least 1.0 log unit cannot both be ranked correctly from
   global descriptors alone: a model ignoring the differing atom must mis-order
   at least one pair. Pairs are therefore retained **only where the trained
   model orders the pair correctly**, and on those pairs the model provably
   used the differing atom.

Consequence, stated before any data exists: **both outcomes are informative.**
If attributions localise the differing atoms, that is real-molecule transfer.
If they do not, that is a genuine failure of the attributors, because the
information was demonstrably used and no "the attribution was right to look
elsewhere" reading survives. Pre-registration 5 had no such property.

## Fixed in advance

**Corpus.** MoleculeACE (van Tilborg, Alenicheva & Grisoni, *J. Chem. Inf.
Model.* 2022), 30 ChEMBL targets, 48,714 compounds. Retrieved at commit
`7e6de0b`.

**Targets.** The five with the most compounds, by that rule and not by any
result: CHEMBL234_Ki (3657), CHEMBL214_Ki (3317), CHEMBL233_Ki (3142),
CHEMBL244_Ki (3097), CHEMBL264_Ki (2862).

**Key construction, every threshold fixed here.**
- Matched pair: shared core of at least `MIN_CORE_ATOMS = 8`, from this
  project's existing `scripts/mmp_key.py` fragmentation. No new fragmenter.
- Potency gap: at least **1.0 log unit** (tenfold), the conventional cliff
  threshold.
- Sharpness: at most **3 differing atoms** on either side. Chosen before any
  key is built, from the probe's distribution, because a median of 9 differing
  atoms is a substituent rather than a point change. The probe measured 3.9% of
  pairs surviving this on CHEMBL233_Ki — 297 pairs over 349 compounds — so the
  threshold is known to be survivable but was not tuned to any outcome.
- The key is evaluated **per pair**, never unioned across the pairs a compound
  appears in. The probe's 6071 figure unions and therefore overstates; it is
  not the design.

**Model selection rule (the new element).** For each pair, the trained model
must order the two members correctly in the direction of measured potency.
Pairs it mis-orders are excluded from scoring for that arm. This is applied per
arm, so different arms retain different pairs, and the retained count is
reported per arm.

**Arms.** 5 targets x 5 backbones (GINE, GCN, GAT, MPNN, AttentiveFP) x 5
attributors (IntegratedGradients, InputXGradient, Saliency, GuidedBackprop,
GNNExplainer) = **125 arms**, 250 cell-runs. PGExplainer and SubgraphX are
excluded for the reason established in Amendment 1 of Pre-registration 5: they
do not run on graph regression, and potency is regression.

**Power.** 0.873 against the standing effect size rho = 0.247 at alpha = 0.05,
one-tailed, by `scripts/preregistered_test.py::power`. Same instrument and same
predicted effect as every preceding pre-registration.

**Primary hypothesis.** The drop in the reliability signal `fidelity_ratio`
between a randomly-split and a scaffold-split model predicts the drop in
ground-truth localisation `gt_auroc` against the cliff key over the same two
models. One-tailed Spearman, positive direction, alpha = 0.05, minimum 12
usable arms. `refuted` is not an available outcome.

**Secondary, declared here rather than discovered afterwards.** The *level* of
`gt_auroc` on retained pairs, with a 95% interval, reported whether or not the
primary test confirms. Pre-registration 5 needed this and only computed it post
hoc; declaring it now means it cannot be presented as a discovery. If the level
includes chance **on pairs the model demonstrably resolved**, that is a
substantive negative result about the attributors, and it will be reported as
one.

## Declared failure modes

1. **Selection bias from the conditioning rule.** Retaining only correctly
   ordered pairs selects a subset that may be systematically easier — larger
   gaps, commoner transformations. The retained pairs' gap distribution will be
   reported alongside the full set so a reader can judge this. It is a real
   limitation of the design and is not removable within it.
2. **Potency is one endpoint class.** Thirty protein targets are not all of
   chemistry, and binding is the endpoint most hostile to additive reasoning.
3. **A causal atom need not be a localisable one.** That the differing atoms
   explain the activity difference does not require a graph network's
   representation to concentrate there. The test can fail for this reason and
   the result would still be about attributions, not about the key.
4. **It may simply not be recoverable**, as Caco-2 Efflux was not and as the
   site-of-metabolism pairing was not.

## Analysis commitment

`scripts/cliff_test.py` computes the primary and secondary results and is
written before the key exists, as `som_test.py` was. The outcome word is a
macro. The manuscript section will carry both branches before the sweep
finishes. Any interim look will be disclosed in this file, as one was for
Pre-registration 5.

No threshold, target, backbone, attributor or exclusion above may be changed
after a single attribution is scored.

---

## Amendment 1, 2026-12-24 — I overstated what the selection rule proves

Written before the sweep runs, after a 3-epoch smoke test on one cell.

The pre-registration above says that on a retained pair "the model provably used
the differing atom". That is too strong, and the smoke test shows why: a
3-epoch model retained exactly 77 of 154 pairs, which is chance. A barely
trained regressor emits near-constant predictions, so its ordering of any pair
is arbitrary, and a pair it happens to order correctly tells us nothing.

The correct statement, which replaces it:

> The selection rule **enriches** the retained set for pairs where the model
> used the differing atom, in proportion to how far the model's ordering
> accuracy sits above chance. It does not establish per-pair use.

What follows, and is fixed here rather than decided later:

- **Ordering accuracy is reported per arm** as `pairs_retained / pairs_total`,
  and is a primary diagnostic, not a footnote. An arm at chance accuracy
  provides no enrichment, and its localisation figure must be read as carrying
  no evidence about attribution faithfulness.
- **The floor for "clearly above chance" is 0.55**, fixed here. It is a round
  margin over the chance value of 0.50, chosen before any arm's accuracy was
  known and not derived from the observed distribution. Arms below it are
  counted and reported; the count is part of the result, not a filter applied
  to it. No arm is dropped from the primary test on this ground -- the primary
  test keeps every arm with both splits, exactly as pre-registered -- because
  excluding arms by a criterion invented alongside the diagnostic would be a
  second degree of freedom dressed as rigour.
- The claim that **both outcomes are informative** survives, but conditionally:
  it holds for arms whose ordering accuracy is clearly above chance. For arms
  at chance the old Pre-registration 5 ambiguity returns, and will be reported
  as returning rather than glossed.
- The rule itself is **not changed**. Tightening it after a smoke test would be
  exactly the degree of freedom this document exists to remove. What changes is
  the strength of the inference claimed from it, which is a correction to my
  own overstatement, not to the design.

The smoke test also showed, encouragingly, that declared failure mode 1 did not
appear at 3 epochs: median gap across all pairs was 1.300 against 1.287 for
retained pairs, so conditioning did not select an easier subset. Whether that
holds for a trained model is the thing to watch, and it is reported per arm.

No number from the smoke cell enters any result. It was run at 3 epochs on one
cell to check the code path and is deleted.

---

## Interim look, 2026-12-24 03:05 UTC — disclosed, changed nothing

At 30 of 250 cell-runs (one target, three backbones, both splits) the run was
inspected. Disclosing it because an undisclosed look is the thing that makes a
pre-registration worthless.

What the 30 cells show:

- **Ordering accuracy is 0.558 to 0.662 on every cell**, mean 0.610. Every cell
  clears the 0.55 floor declared in Amendment 1. The trained models order these
  matched pairs better than chance, so the selection rule is enriching the
  scored set rather than retaining an arbitrary half of it. This is the first
  of the four real-molecule routes where that condition is met and measured.
- **`gt_auroc` is systematically below chance**: mean 0.299, with 5 of 30 cells
  above 0.5. On the metabolism key the same quantity sat at chance (0.490). An
  inversion this consistent is not noise.
- Declared failure mode 1 is still absent: median gap over retained pairs
  tracks the median over all pairs.

What changed as a result: **nothing**. The design, the primary signal and
target, the one-tailed direction, alpha, the 12-arm floor and the 0.55 ordering
floor all stand as written above. The remaining 220 cell-runs are queued and
will be analysed by `scripts/cliff_test.py` exactly as specified.

What was added, outside the pre-registration and labelled as such: a post hoc
probe, `scripts/key_geometry.py`, asking whether a below-chance `gt_auroc` is a
property of the key's geometry rather than of the attributors. It needs no
model and no attributions. Its result is in `results/KEY_GEOMETRY.md` and it is
reported here because it partly **refutes** the explanation it was built to
test: geometry alone is not sufficient to depress a localisation score, so
whatever this sweep returns cannot be excused by it. Running the probe does not
touch the sweep, the key, or the analysis.

---

## Second interim look, 2026-12-24 07:37 UTC — disclosed, changed nothing

At 85 of 250 cell-runs (target 1 complete at 50, target 2 at 35) the run was
inspected again. Disclosed for the same reason as the first look. Two things
have appeared that the first 30 cells could not show, because the first 30
cells were one target and three backbones.

**1. The 0.55 ordering floor fires, and it fires per target and per backbone.**

| target | backbone | n | mean ordering acc. | cells below floor |
| --- | --- | ---: | ---: | ---: |
| CHEMBL234_Ki | GINE | 10 | 0.627 | 0 |
| CHEMBL234_Ki | GCN | 10 | 0.594 | 0 |
| CHEMBL234_Ki | GAT | 10 | 0.610 | 0 |
| CHEMBL234_Ki | MPNN | 10 | 0.649 | 0 |
| CHEMBL234_Ki | AttentiveFP | 10 | 0.614 | 0 |
| CHEMBL214_Ki | GINE | 10 | 0.573 | 5 |
| CHEMBL214_Ki | GCN | 10 | 0.515 | 10 |
| CHEMBL214_Ki | GAT | 10 | 0.509 | 10 |
| CHEMBL214_Ki | MPNN | 5 | 0.605 | 0 |

On CHEMBL214_Ki, GAT and GCN order these matched pairs at chance (0.509 and
0.515). Every one of those 20 cells is below the floor. Per Amendment 1 they
are **counted, not filtered** — they stay in the analysis exactly as written.
What the floor buys is that their contribution is now legible: on those arms
the selection rule retained an arbitrary half of the pairs, so whatever
`gt_auroc` they report is scored against a key that carries no per-pair
guarantee. That is the condition Amendment 1 was written to expose, and it is
a property of the model on that target, not of the key.

**2. One backbone reads the key, on the same molecules, with the same
attributors.** AttentiveFP on CHEMBL234_Ki, all ten cells:

| attributor | random split | scaffold split |
| --- | ---: | ---: |
| IntegratedGradients | 0.667 | 0.778 |
| InputXGradient | 0.663 | 0.753 |
| GuidedBackprop | 0.639 | 0.751 |
| Saliency | 0.639 | 0.751 |
| GNNExplainer | 0.214 | 0.213 |

Its ordering accuracy is 0.614, in line with the other four backbones on that
target (0.594 to 0.649), so this is not a model that orders the pairs better.
It is a model whose gradients land on the atoms the pair differs at. Three
cautions, stated before the conclusion anyone would want to draw from it:
n=10, one target; the gain is on the scaffold split rather than the random
one, which is the opposite of what a shift-degradation account predicts and is
unexplained; and GNNExplainer does not share it, sitting at 0.214 — within
reach of the 0.128 ring baseline measured on this key in
`results/KEY_GEOMETRY.md`, as it does on every key tried so far.

Across all 85 cells: `gt_auroc` mean 0.343, above chance in 15. Zero failures.

What changed as a result: **nothing**. Design, primary signal, target, direction,
alpha, the 12-arm floor and the 0.55 ordering floor all stand. The remaining
165 cell-runs are queued and will be analysed by `scripts/cliff_test.py`
exactly as specified. Nothing above is a result; it is a disclosed look.

A correction to a cost figure quoted earlier in this build, now that a group
has completed: the MPNN group on target 1 measured **3.73 h** end to end, not
the 2.27 h quoted from a partial group. Remaining time is therefore 13 to 16 h,
not the 28 to 30 h projected from the partial figure. MPNN is 76% of a target's
wall time.

---

## Third interim look, 2026-12-24 09:40 UTC — disclosed, changed nothing

At 119 of 250 cell-runs (targets 1 and 2 complete, target 3 at 19) the run was
inspected. Target 2 settles the question the second look left open, and it
brings an internal control that one target could not.

**AttentiveFP replicated, and ordering accuracy does not explain it.** Mean
`gt_auroc` over the four gradient attributors, GNNExplainer excluded because it
tracks the structural baseline on every key:

| target | AttentiveFP | GAT | GCN | GINE | MPNN |
| --- | ---: | ---: | ---: | ---: | ---: |
| CHEMBL234_Ki | **0.705** | 0.256 | 0.364 | 0.382 | 0.373 |
| CHEMBL214_Ki | **0.797** | 0.319 | 0.382 | 0.341 | 0.335 |

Two targets, no overlap between AttentiveFP and the other four backbones.

The control: on CHEMBL214_Ki, **MPNN orders the matched pairs better than
AttentiveFP** — ordering accuracy 0.680 against 0.605, the highest on that
target — and still localises at 0.335. So the retained set on the MPNN arms is
at least as enriched as on the AttentiveFP arms, and the localisation gap
remains. Localisation is not a function of how well a model orders the pairs.
Whatever AttentiveFP is doing differently, it is not understanding the pairs
better.

What is **not** excluded, stated plainly: AttentiveFP is the only backbone here
with an attention mechanism, and the gain could be an artefact of how its node
gradients are extracted rather than a property of the model. The check that
would exclude it is a shuffled-key control on a trained AttentiveFP arm — score
the same attributions against a permuted answer key and confirm the result
collapses to chance. That check cannot run now, because this sweep does not
checkpoint models (recorded in `TASKS.md`). It is owed before this is reported
as a finding anywhere outside this file.

Also on target 2: GAT (0.509) and GCN (0.515) order at chance and all 20 of
their cells sit below the 0.55 floor, as recorded in the second look. MPNN on
the same target orders at 0.680. The floor is discriminating between backbones
on one target, which is what it was declared to do.

What changed as a result: **nothing**. Design, primary signal, target,
direction, alpha, the 12-arm floor and the 0.55 ordering floor stand as
written. 131 cell-runs remain. Nothing above is a result; it is a disclosed
look.

---

## Fourth interim look, 2026-12-24 14:00 UTC — disclosed, and it corrects the
## third look

At 150 of 250 cell-runs, target 3 (CHEMBL233_Ki) is complete. It is the third
independent read on the AttentiveFP result, and it both replicates the
direction and weakens it. Mean `gt_auroc` over the four gradient attributors,
GNNExplainer excluded:

| target | AttentiveFP | GAT | GCN | GINE | MPNN |
| --- | ---: | ---: | ---: | ---: | ---: |
| CHEMBL214_Ki | **0.797** | 0.319 | 0.382 | 0.341 | 0.335 |
| CHEMBL233_Ki | **0.645** | 0.520 | 0.509 | 0.422 | 0.448 |
| CHEMBL234_Ki | **0.705** | 0.256 | 0.364 | 0.382 | 0.373 |

AttentiveFP is highest on all three targets. On target 3 the margin falls from
roughly 0.4 to 0.13, because the other backbones rose rather than because
AttentiveFP fell.

**A correction to the third look.** It said "two targets, no overlap between
AttentiveFP and the other four backbones." That was true of the **means** and I
wrote it as though it were true of the cells. At cell level the distributions
overlap on two of the three targets:

| target | AttentiveFP min | highest other cell | |
| --- | ---: | ---: | --- |
| CHEMBL214_Ki | 0.710 | 0.520 | separated |
| CHEMBL233_Ki | 0.613 | 0.716 (GAT, IntegratedGradients, scaffold) | overlap |
| CHEMBL234_Ki | 0.639 | 0.805 (GCN, IntegratedGradients, random) | overlap |

A single GCN cell reaches 0.805, above every AttentiveFP cell on that target.
So the correct statement is that AttentiveFP's *mean* separates on all three
targets and its *distribution* does not. The earlier wording overstated it.

**A second thing target 3 shows, which cuts both ways.** AttentiveFP has the
**lowest** ordering accuracy of any backbone on that target — 0.515 on the
random split, below the 0.55 floor, and 0.560 on the scaffold split — while
MPNN reaches 0.715 and 0.674. It still returns the highest `gt_auroc`. That
strengthens the dissociation recorded in the third look: localisation does not
follow ordering accuracy, and now it has been seen in both directions, with
AttentiveFP above and below the field on that quantity.

It also weakens the arm itself. On the random-split cell the retained pair set
is not enriched — ordering is at chance — so that cell's 0.613 to 0.668 is
scored against a key carrying no per-pair guarantee. Per Amendment 1 it is
counted, not filtered, and this is what counting it honestly looks like.

What changed as a result: **nothing** in the design, signal, direction, alpha or
either floor. 100 cell-runs remain. The shuffled-key control recorded in
`TASKS.md` is still owed, and target 3 raises its priority rather than lowering
it: an effect that survives its own model ordering at chance is exactly the
shape an extraction artefact would take.

---

## Fifth interim look, 2026-12-24 18:40 UTC — disclosed, changed nothing

At 200 of 250 cell-runs, target 4 (CHEMBL244_Ki) is complete. Four of five
targets are in. Two disclosures first.

**A partial look happened at 18:27 UTC and is disclosed here.** A watcher script
reported target 4's AttentiveFP group complete when only its 5 random-split
cells existed; its timeout branch exited 0, so a timeout was indistinguishable
from success. The half-group was inspected before the error was caught. The
watcher now exits 3 on timeout. No number from the partial look is used below;
the table is the complete group.

**Per-target means, both splits, gradient attributors only:**

| target | AttentiveFP | GAT | GCN | GINE | MPNN |
| --- | ---: | ---: | ---: | ---: | ---: |
| CHEMBL214_Ki | **0.797** | 0.319 | 0.382 | 0.341 | 0.335 |
| CHEMBL233_Ki | **0.645** | 0.520 | 0.509 | 0.422 | 0.448 |
| CHEMBL234_Ki | **0.705** | 0.256 | 0.364 | 0.382 | 0.373 |
| CHEMBL244_Ki | **0.611** | 0.517 | 0.361 | 0.475 | 0.382 |

AttentiveFP is highest on all four. The margin varies widely: 0.42 on target 1,
0.09 on target 4.

**The pooled consistency statistic, which the per-target means hide:**

| | n cells | mean | min | max | above 0.5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| AttentiveFP | 32 | 0.689 | 0.543 | 0.849 | **32/32** |
| all others | 128 | 0.399 | 0.133 | 0.805 | **29/128** |

Every AttentiveFP cell clears chance. Fewer than a quarter of the others do,
and AttentiveFP's weakest cell (0.543) sits above the others' pooled mean
(0.399). The per-target overlap recorded in the fourth look is produced by a
minority of high cells from other backbones, not by the distributions being
alike.

**Dependence caveat, stated because 32/32 invites over-reading.** The ten cells
within one target-and-backbone share a single trained model and differ only by
attributor and split, so they are strongly correlated. The effective number of
independent units is four — one per target — not 32. The honest statement is
*four of four targets, every cell above chance*, not *32 independent successes*.

**I have now erred in both directions on this result and both are on the
record.** The third look called it "no overlap" when that was true only of
means. The fourth look said the claim "AttentiveFP reads this key and the
others do not" does not survive, which was too pessimistic: it rested on the
per-target means and the overlap, and did not weigh the consistency above.
What four targets support is that the *level* varies a great deal by target
(0.611 to 0.797) while the *consistency* does not vary at all.

What changed as a result: **nothing** in the design, signal, direction, alpha or
either floor. 50 cell-runs remain, all of target 5. The shuffled-key control in
`TASKS.md` is still owed and is now the single thing standing between this and
a reportable finding.
