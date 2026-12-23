# The ChEMBL route was taken, and it fails at the key-construction gate

**2026-12-23.** One commit earlier this project named three AstraZeneca ChEMBL
depositions as the concrete next step toward a real-molecule test. This is
what happened when they were run. The answer is negative, and the reason is
more useful than the result.

## What was done

`scripts/fetch_chembl_az.py` fetched three single-protocol assays; the scale
decision was committed beforehand in `results/CHEMBL_AZ_TRANSFORM_DECISION.md`;
`scripts/chembl_az_key.py` then built a matched-pair key from them using
`scripts/mmp_key.py`'s own `build`, so the new data faced exactly the pairing
rules every reported endpoint faced — same single acyclic cut, same
variable-fraction cap, same large-change quantile, same `min_atom_pairs` of 4.

## The result

| endpoint | compounds | pairs | pair\_key | **molecules with labelled atoms** |
| --- | ---: | ---: | ---: | ---: |
| AZ LogD7.4 | 4195 | 5589 | 1403 | **2** |
| AZ Solubility | 1763 | 2538 | 635 | **0** |
| AZ HLM CLint | 744 | 671 | 171 | **0** |

Against the key every reported result in this paper used:

| endpoint | pairs | pair\_key | molecules |
| --- | ---: | ---: | ---: |
| LogD | 62280 | 15653 | 24 |
| KSOL | 62891 | 15728 | 19 |
| Caco-2 Papp A>B | 31882 | 7978 | 17 |
| Caco-2 Efflux | 31954 | 7989 | 4 |
| HLM CLint | 37575 | 9396 | 3 |
| MGMB | 3249 | 816 | 0 |

Two of the three new endpoints land where MGMB does: no labelled atoms, so no
key, so nothing to score. The third labels two molecules, which is below the
three that HLM CLint had and is far too thin to carry a per-molecule AUROC.

## Why, and this is the part worth keeping

Not volume. AZ LogD7.4 has 4195 compounds, comparable to the endpoints that
worked here. What differs is how those compounds relate to each other:

- OpenADMET yields about **twelve** matched pairs per compound.
- The AstraZeneca release yields about **one**.

Roughly nine times denser. OpenADMET is built around congeneric series — one
core, many substituents — which is exactly the structure a matched pair needs.
A corporate compound-collection release is structurally diverse by design: it
spans chemistry rather than walking around one scaffold. Most of its atoms
never appear in four large-change pairs (`n_atoms_too_few_pairs` dominates on
every endpoint), so the key cannot resolve them.

**So more data of this kind would not fix it.** Doubling a diverse collection
doubles the diversity too. What the test needs is data that is simultaneously
single-protocol, congeneric-series-rich, and large — and those three pull
against each other. A single lead-optimisation series is congeneric but small;
a corporate release is single-protocol and large but diverse; a pooled
literature set is large and series-rich but spans hundreds of protocols, which
destroys the controlled comparison a matched pair depends on.

OpenADMET is close to unique in satisfying all three. That is a finding about
how scarce this kind of validation data is, and it is a better account of why
the real-molecule question stays open than "we ran out of endpoints".

## Also checked, and not pursued

- **ChEMBL in bulk.** A 5000-activity sample of `standard_type=LogD` spreads
  over 590 assays whose largest holds 153 compounds. Volume without
  single-protocol concentration is unusable: pairs must come from one assay.
- **`yhqu/matched_molecular_pair` (HuggingFace).** A matched-pair
  transformation set with no assay or protocol provenance in its description.
  A key needs measured values on one protocol, so this cannot support one. Not
  downloaded.
- **Polaris.** Its API returned nothing to the anonymous dataset listing used
  here. Not pursued further; this is a gap in what was checked, not a finding
  that it holds nothing.

## What this does not say

It does not say no public corpus can support the test. It says these three
assays cannot, that the bulk of ChEMBL's LogD cannot for a structural reason,
and that the property to search on is **pair density**, not record count — a
cheap thing to measure on any candidate before spending a day training on it.
Anyone repeating this should compute pairs per compound first; below roughly
ten, the key will not label enough molecules to score.
