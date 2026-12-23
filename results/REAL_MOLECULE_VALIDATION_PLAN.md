# What real-molecule validation takes, costed

**2026-12-23.** The reliability signal is validated where ground truth is
certain: across 120 planted-motif arms it predicts loss of ground-truth
localisation at $\rho=+0.286$, $p=0.0008$, power 0.86. On real molecules it is
not validated, because the pre-registered matched-pair test is void and
`results/CONGENERIC_SEARCH.md` found the reason is structural rather than
circumstantial. This is what closing that gap actually requires.

## The insight that changes the answer

The matched-pair key is **difference-based**: it infers an atom's role by
comparing two molecules that differ by that atom. That construction demands
the atom's effect carry a consistent sign across contexts, which holds only
for near-additive properties and fails outright for potency.

**A structural key carries no such requirement.** If an experiment tells you
directly which atoms matter in a given molecule, no comparison is made, no
sign has to be portable, and the failure mode that voided the matched-pair
test cannot occur. That reframes the question from "where do we find a better
corpus for the same construction" to "which experiments label atoms
directly".

## The data exists, is public, and is licensed

**AstraZeneca site-of-metabolism annotations for 120 compounds.**
Zenodo `10.5281/zenodo.15458631`, CC-BY-4.0.
`sha256 18a563674711e4b2e2f0be9dc149261fed2e6e17fda4f1af0cc9901ac7b9f536`
(18 768 bytes). Labels derive from incubation in pooled human hepatocytes at
1 million cells/mL, 4 µM, 120 min — one protocol, and an **experiment**, not a
calculation.

Measured contents, not quoted from the record:

| | |
| --- | ---: |
| compounds | 120 |
| SMILES that parse | 120 |
| **with exact per-atom SoM labels** | **95** |
| extended (regional) annotation only | 14 |
| no parseable annotation | 11 |
| atom indices out of range | 0 |
| labelled atoms, median per molecule | 2 |
| labelled atoms, total | 227 (~6.1% of atoms) |
| molecule size, median (range) | 31 atoms (19–62) |

Atom indices validate against RDKit's ordering of the supplied SMILES with no
out-of-range entries, so the labels drop straight into
`ground_truth_mask`'s existing 0/1 array contract. The mask is sparse and
positive, the same shape as `Benzene` and `FluorideCarbonyl`, so the existing
AUROC scoring applies unchanged. The molecules are drug-sized — a median of 31
atoms against MUTAG's much smaller graphs — which makes this a harder and more
representative test than anything currently in the battery.

A companion record, `10.5281/zenodo.17312692` (metabolite identification
schemes for the same 120 compounds, CC-BY-4.0), carries the evidence behind
the annotations and is worth reading before relying on them.

## The design

Attribution explains a model's prediction; the key says which atoms the
experiment implicates. Neither step needs a measured value for the 95
annotated compounds, which is what makes the small annotation set sufficient:

1. Train clearance models on a large single-protocol clearance set. Both are
   already in the repository — OpenADMET `HLM CLint` and the AstraZeneca HLM
   assay fetched in `scripts/fetch_chembl_az.py` (744 usable compounds).
2. Predict and attribute on the 95 annotated molecules.
3. Score each arm's attributions against the SoM mask by AUROC, exactly as
   every ground-truth dataset in the battery is scored.
4. Correlate each arm's ground-truth AUROC against the label-free reliability
   signal — the same test as the planted-motif transfer arm, now on real
   molecules with experimental truth.

**Power.** At the pre-registered $\rho=0.247$, one-tailed: 50 arms gives 0.534,
75 gives 0.690, 101 gives 0.80. Arms are backbone × seed × split, so 5
backbones × 10 seeds × 2 splits = 100 arms reaches 0.80. At roughly the
throughput already logged (2643 cell-runs in 62 hours) that is one overnight
run, not a new budget.

## What could make it fail, stated before running

- **System mismatch.** The SoM labels come from hepatocytes; the clearance
  endpoints available here are microsomal. Both report hepatic metabolism and
  the causal link is real, but they are not the same system, and a referee is
  right to press on it. No public hepatocyte clearance set of usable size
  turned up in the search. This has to be declared as a limitation, not
  glossed; the alternative is to find a hepatocyte clearance assay first.
- **Where metabolism happens is not how fast it happens.** A clearance model
  may legitimately rely on global lipophilicity rather than on the labile
  atom, in which case a faithful attribution will not point at the SoM — the
  very confound this paper is about. That makes the result interpretable
  either way, but it means a null is a real possibility rather than a
  formality.
- **It may simply not be recoverable**, as Caco-2 Efflux was not. That is the
  honest prior.

## What this does not require

No laboratory, no purchase, no credentialed access. The annotations are
published, open-licensed and already downloaded. The compute is one overnight
run on hardware this project already uses.

## Status

Not run. Pre-registration should be written and committed before the first
arm, as it was for the matched-pair test — including the arm count, the
reliability signal chosen in advance, and the decision rule — so the result
cannot be read as having been selected after the fact.
