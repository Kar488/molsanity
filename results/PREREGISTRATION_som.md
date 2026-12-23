# Pre-registration 5: the reliability signal against an experimental per-atom key

**Written and committed before any model was trained on this data, any
attribution computed on these molecules, or any score produced.** The git
history of this file is the evidence. If its first commit is not earlier than
the commit adding the `som_validation` artifacts, this document is worthless
and the test it describes must be treated as exploratory.

This is a **new** pre-registration, not a re-run of Pre-registration 1
(`PREREGISTRATION_shapeggen.md`) or 2 (`PREREGISTRATION_synthetic_transfer.md`).
Both stand unchanged. One degree of freedom differs from them and is stated in
full below.

## Why this test exists

Pre-registration 2 confirmed, at power 0.86 over 120 arms, that
`fidelity_ratio` predicts the loss of ground-truth localisation — **on
generated graphs, not molecules**, as that document says in bold. The
molecular replication has never been possible: the pre-registered matched-pair
test is void (`PREREGISTRATION_mmp_shift.md`, gate failed on LogD), and
`results/CONGENERIC_SEARCH.md` established that the obstacle is structural.
A matched-pair key is *difference-based* and so needs each atom's effect to
carry a consistent sign across molecules, which holds only for near-additive
properties.

A key derived from a **direct experiment** has no such requirement. No
comparison is made, so no sign has to be portable, and the failure mode that
voided the matched-pair test cannot arise. This test uses such a key.

## The data, fixed here

**AstraZeneca site-of-metabolism annotations for 120 compounds.** Zenodo
`10.5281/zenodo.15458631`, CC-BY-4.0,
`sha256 18a563674711e4b2e2f0be9dc149261fed2e6e17fda4f1af0cc9901ac7b9f536`.
Labels come from incubation in pooled human hepatocytes (1 million cells/mL,
4 µM, 120 min). Measured before this document was written, and quoted here so
the realised numbers can be checked against it:

- 120 rows, 120 parseable SMILES, 116 distinct after canonicalisation
- **95 molecules carry at least one `exact` per-atom site**; those are the
  evaluation set and the other 25 are discarded
- 227 labelled atoms, median 2 per molecule, about 6.1% of all atoms
- molecule size median 31 heavy atoms, range 19–62
- zero atom indices out of range against RDKit's ordering of the given SMILES

**Only groups flagged `1` (exact) are used.** Groups flagged `0` mark a region
rather than an atom; including them would inflate the positive class with atoms
the experiment does not actually implicate. This is fixed now, before any
score, because "exact only" and "exact plus extended" are two different tests
and choosing between them afterwards would be a degree of freedom spent twice.

Overlap with the clearance sets used for training, measured before writing
this: 2 molecules with the AstraZeneca HLM assay, 0 with OpenADMET. The
evaluation set is therefore essentially disjoint from every training set, and
no leakage correction is required.

## The one degree of freedom that differs from Pre-registration 1

Pre-registration 1 defines the candidate as the drop in cell-mean
`fidelity_ratio` **from the random split to the scaffold split**, and the
target as the drop in cell-mean `gt_auroc` over the same two splits. That form
cannot be used unchanged here: ground truth exists *only* on the 95 annotated
molecules, which are not in any clearance set's test split, so there is no
second evaluation set on which a `gt_auroc` drop could be measured.

**The adaptation, fixed here:** the shift is applied to the *model* rather
than to the evaluation set. Each arm is trained twice — once on a random
split of its clearance dataset, once on a scaffold split — and both resulting
models are evaluated on the same fixed 95 molecules. The candidate is the drop
in `fidelity_ratio` between those two models; the target is the drop in
`gt_auroc` between them. Everything else — the signal, the direction, the
test, the threshold — is as Pre-registration 1 fixes it.

This is a real difference and it is not hidden: a reader may hold that it makes
this a test of a neighbouring claim rather than the same one. The claim tested
is that *the signal tracks ground-truth localisation loss when a model is
degraded by scaffold-split training*, measured on real molecules against an
experimental key.

## Everything else, as fixed in Pre-registration 1

| | |
| --- | --- |
| signal | `fidelity_ratio`, and only `fidelity_ratio` |
| candidate | drop in cell-mean `fidelity_ratio`, random-trained → scaffold-trained |
| target | drop in cell-mean `gt_auroc` over the same two models |
| unit | one arm = one (training dataset, backbone, attributor), seeds pooled first |
| direction | positive |
| test | Spearman ρ, one-tailed in the positive direction |
| threshold | p < 0.05, uncorrected |
| minimum | 12 arms, below which the result is inconclusive, not negative |

## Arms and power, fixed before running

Training datasets: **OpenADMET HLM CLint, OpenADMET MLM CLint, AstraZeneca HLM
CLint** — three sets, all hepatic metabolic clearance, which is the property
the key is about. No solubility or permeability set is used; a model that
never saw a metabolic endpoint has no reason to point at a site of metabolism,
and including one would manufacture low-scoring arms.

Backbones: the five already in the battery (GINE, GCN, GAT, MPNN,
AttentiveFP). Attributors: the seven in the run ledger.

**3 × 5 × 7 = 105 arms**, giving **power 0.803** against the pre-registered
ρ = 0.247 at α = 0.05, one-tailed. That clears the 0.80 bar the project set
itself and which no molecular test has previously reached. Arm counts and the
realised power are to be computed from the data and reported, not assumed: if
cells fail and the count drops, the achieved power is reported with the
result.

## Outcomes this test can return

As Amendment 2 of Pre-registration 1 establishes, `refuted` is not available
even at this power. The outcomes are **`confirmed`** and **`not_confirmed`**,
and the achieved power is reported alongside either.

## Declared in advance: three ways this can fail, and what each would mean

1. **System mismatch.** The key is hepatocyte-derived; the clearance endpoints
   are microsomal. Both report hepatic metabolism and the causal link is real,
   but they are not the same system. No public hepatocyte clearance set of
   usable size was found. This is a limitation of the test and is to be
   reported as one whatever the outcome — it is not to be mentioned only if
   the result is null.
2. **Where metabolism happens is not how fast it happens.** A clearance model
   may legitimately rely on global lipophilicity rather than on the labile
   atom. A faithful attribution would then correctly fail to point at the site
   of metabolism, and `gt_auroc` would be low for reasons that have nothing to
   do with reliability. This is this paper's own central confound turned on
   its own test, and it means a null here is genuinely ambiguous.
3. **It may not be recoverable at all**, as Caco-2 Efflux was not. This is the
   honest prior and it is recorded as such before the first arm.

## What will be reported either way

The outcome, the realised arm count, the achieved power, and all three
limitations above. A `not_confirmed` result will be reported as plainly as a
`confirmed` one, in `RESULTS.md` and in the manuscript, per the project's
standing rule that negative results are results.
