# Transform decision for the three AstraZeneca ChEMBL endpoints

**Written 2026-12-23, before any matched pair was built and before any
recoverability number existed.** The same discipline as
`results/CACO2_TRANSFORM_DECISION.md`: the scale a property is modelled on
changes which pairs count as a "large change", and therefore which atoms the
key labels. Choosing it after seeing a recoverability score would be choosing
the scale that flatters the result.

## What was measured

Fetched by `scripts/fetch_chembl_az.py` from ChEMBL, one CSV per assay.
Activities with a censored relation (`<`, `>`), a missing value or a duplicate
SMILES were dropped rather than averaged; averaging would invent a value no
instrument reported.

| assay | endpoint | activities | usable | dropped | min | median | max |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| CHEMBL3301363 | AZ LogD7.4 | 4200 | 4195 | 5 | −1.5 | 2.36 | 4.5 |
| CHEMBL3301364 | AZ Solubility | 1763 | 1763 | 0 | 100 | 36 300 | 1 514 000 |
| CHEMBL3301370 | AZ HLM CLint | 1102 | 744 | 358 | 3 | 19.02 | 146 |

HLM CLint loses a third of its rows, and that is expected rather than
alarming: microsomal clearance is routinely reported as `<` some lower limit
for stable compounds, and a censored value cannot take part in a difference.
A matched pair is entirely a difference, so those rows are unusable here even
though they are perfectly good measurements.

## The decisions

- **AZ LogD7.4 — no transform.** It is already a logarithm. Its raw range
  (−1.5 to 4.5) spans six units on a log scale and 237 of its values are
  negative, so a further log10 is not defined on it in any case.
- **AZ Solubility — log10.** Raw values span four orders of magnitude (100 to
  1.5 million) with a raw standard deviation of 327 000. On a raw scale a
  "large change" quantile is set almost entirely by the most soluble
  compounds, and a pair moving from 100 to 1000 — a tenfold change — would
  never register. All values are positive, so log10 is defined everywhere.
- **AZ HLM CLint — log10.** The same argument, more weakly: raw 3 to 146,
  about 1.7 orders of magnitude, all positive. This also matches the treatment
  this project already gave the OpenADMET `HLM CLint` endpoint, and using one
  scale for an endpoint measured in two laboratories is what makes the two
  comparable at all.

## What does not justify these choices

Not skewness as such. On log10, solubility has standard deviation 0.966 and
clearance 0.441 — both well-behaved, but so is LogD untransformed at 1.202.
The statistic does not separate the options and is not the reason for any of
the three decisions. The reason is the first one given in each case: whether
the quantity is already logarithmic, and whether a fixed-ratio change at the
bottom of the range should count as much as one at the top.

## What this decision is not

It is not a prediction that these endpoints will yield a usable key. That is
measured next, by the same instruments every endpoint already reported was put
through — `scripts/mmp_key.py` for the key and `scripts/mmp_recoverability.py`
for whether any attributor can recover it. Caco-2 Efflux cleared neither, and
these may not either.
