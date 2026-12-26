# Looking for a congeneric corpus, and finding that congenericity was never the constraint

**2026-12-23.** `results/CHEMBL_AZ_PROBE.md` concluded that the matched-pair
test needs a corpus that is single-protocol, congeneric and large, and that
the combination is rare. The obvious next move was to go and find one. This
is what that search returned, and it overturns the conclusion that prompted
it.

## The screen

`scripts/pair_density.py` measures matched pairs per compound using the key
builder's own cut enumeration, and stops there -- no values, no training. Its
bands are calibrated on the two corpora whose outcome was already known,
rather than guessed; the first version of the script guessed a threshold of
ten and would have mislabelled OpenADMET itself as too thin.

| corpus | compounds | pairs/compound | labelled molecules |
| --- | ---: | ---: | ---: |
| OpenADMET (this paper's key, LogD) | 5326 | 7.05 | 24 |
| AstraZeneca ADME, ChEMBL (logD) | 4195 | 1.53 | 2 |
| Biogen public ADME | 3521 | **0.14** | not built |
| CHEMBL3706088, PI3Kα IC50 | 574 | **34.0** | **0** |

## What the search found

**Congeneric single-protocol corpora are abundant, not rare.** Medicinal
chemistry SAR assays are congeneric by construction -- one scaffold, many
substituents -- and ChEMBL holds hundreds. Sampling three targets gave 551
assays for EGFR, 481 for VEGFR2 and 413 for PI3Kα, the largest holding 225,
209 and 574 compounds. The largest, CHEMBL3706088, screens at **34.0 pairs per
compound: nearly five times denser than the corpus all of this paper's
matched-pair results were computed on.** Its 574 compounds also clear
trainability, being three times MUTAG's 188.

So the "rare combination" framing was wrong. The shape exists, and it is not
hard to find.

**And it labels nothing.** Zero molecules. The diagnostic says why, and it is
the opposite of the AstraZeneca failure:

| corpus | atoms resolved | ambiguous | too few pairs |
| --- | ---: | ---: | ---: |
| OpenADMET LogD | 268 | 12865 | 18549 |
| AstraZeneca logD | 22 | 2946 | 8073 |
| PI3Kα pIC50 | **0** | 2874 | 950 |

AstraZeneca fails because its atoms appear in too few pairs -- a sparsity
failure, which density would fix. PI3Kα fails because its atoms appear in
plenty of pairs that *disagree with each other*. Density does not fix that.
Density makes it worse: exploring one position with twenty substituents is
precisely how you discover that some raise potency and some lower it.

## What the constraint actually is

Not congenericity, and not corpus size. A matched-pair key can only label an
atom when that atom's effect on the measured property has a **consistent
sign** across the contexts it appears in. That is a property of the
*endpoint*, not of the corpus, and the endpoints this project has measured
fall in a readable order:

| endpoint | labelled molecules | how additive the property is |
| --- | ---: | --- |
| LogD | 24 | lipophilicity, close to fragment-additive |
| KSOL | 19 | solubility, largely tracks logP |
| Caco-2 Papp | 17 | passive permeability, tracks lipophilicity |
| Caco-2 Efflux | 4 | transporter recognition, context-dependent |
| HLM CLint | 3 | metabolism, depends on site and conformation |
| MLM CLint | 1 | as above |
| MGMB | 0 | as above |
| PI3Kα pIC50 | 0 | binding potency, maximally context-dependent |

Adding a chlorine almost always raises logD. Adding a chlorine raises or
lowers potency entirely depending on the pocket it lands in -- that
context-dependence is what medicinal chemistry *is*. A matched-pair key
presumes the per-atom effect is portable between molecules, and for binding
affinity that presumption is simply false.

This ordering is an observation across nine endpoints plus one, read after
the fact rather than predicted in advance. It should be treated as a
hypothesis worth testing, not a law. But it accounts for every result this
project has obtained, and it predicts that searching for more corpora is the
wrong move: a better corpus cannot rescue an endpoint whose per-atom effects
have no consistent sign.

## What this means for the paper

It sharpens the real-molecule limitation from "we could not find enough data"
to something considerably more interesting: **the matched-pair construction
has a restricted domain of validity, and that domain is roughly the additive
physicochemical properties.** Those are also the endpoints where the key
worked here. The failure is not an accident of which datasets happened to be
public.

It also means the honest statement of what would move the fourth beat is not
"more data". It is one of:

1. More *additive-endpoint* assays -- logD, solubility, passive permeability
   -- measured on single protocols. These are the ones the key can label, and
   they are scarcer in public data than potency assays because they are
   routine internal measurements rather than publishable results.
2. A key construction that does not presume sign-consistency, which is a
   different method rather than a different corpus, and is outside what this
   paper claims.

## A design question this raises, deliberately not acted on

The key requires an atom's direction to be unanimous across its large-change
pairs. A majority rule would label more atoms, and PI3Kα has 2874 ambiguous
atoms to draw from. That change might be defensible on its own terms, but
making it now -- after seeing that the strict rule yields nothing here -- would
be choosing a rule because of the result it produces. If it is worth doing it
is worth pre-registering first, on endpoints not yet looked at.

## Reproducing

```
python -I scripts/pair_density.py data/OpenADMET/expansion_data_train.csv
python -I scripts/fetch_chembl_az.py --out <dir>
python -I scripts/pair_density.py <dir>/CHEMBL3301363.csv
```

The PI3Kα key is committed as `results/chembl_sar_key.json.gz`. The pIC50
transform (`-log10` of IC50 in nM, the standard potency scale) was fixed on
the command line before the key was built, and is in the run log.

---

## Correction 2026-12-25

This file said the largest sampled assay held **596** compounds in one sentence
and **574** in the next, for the same assay (CHEMBL3706088). The manuscript
picked up 596 while the trainability claim beside it used 574.

Recomputed from the committed source, `/home/user/chembl_sar/CHEMBL3706088.csv`:
**574 rows, 574 distinct SMILES.** 574 is correct; 596 is not supported by the
data and is most likely a pre-deduplication activity count. Corrected above and
in `paper/body.tex`.

### Provenance gap this exposed

This file has **no machine-readable artifact**. Every number in it was written
into Markdown by hand, so nothing regenerates it and nothing checks it — which
is how two different values for one assay survived in adjacent sentences, and
how the wrong one reached the manuscript. CLAUDE.md requires every reported
number to be traceable to a logged artifact; these were not.

Two numbers here **cannot** be verified: the 225 and 209 compound counts for the
largest EGFR and VEGFR2 assays. Only CHEMBL3706088 was kept; those source files
are gone. They are left as written rather than silently dropped, and they should
be treated as unverified until refetched. The 551/481/413 assay counts and the
34.0 pairs-per-compound density have the same status.

## Correction 2: the search now has a script, and three of its five numbers were wrong 2026-12-26

The 2026-12-25 correction recorded that this file had no machine-readable
artifact behind it and that the assay counts therefore could not be verified.
`scripts/congeneric_search.py` now re-derives them from the public ChEMBL REST
API, writing `results/congeneric_search.json`, and the manuscript paragraph is
generated from that artifact through macros instead of typed.

Re-derivation scanned every binding activity record for all three targets
(56,021 for EGFR, 27,093 for VEGFR2, 21,419 for PI3K$\alpha$) with no request
cap reached, so the counts below are counts and not lower bounds.

| quantity | this file said | re-derived | verdict |
| --- | ---: | ---: | --- |
| EGFR binding assays | 551 | **5,654** | wrong, 10x low |
| VEGFR2 binding assays | 481 | **2,458** | wrong, 5x low |
| PI3K$\alpha$ binding assays | 413 | **1,745** | wrong, 4x low |
| EGFR largest assay, compounds | 225 | **916** | wrong, 4x low |
| VEGFR2 largest assay, compounds | 209 | **647** | wrong, 3x low |
| PI3K$\alpha$ largest assay, compounds | 574 | **574** | exact |
| CHEMBL3706088 compounds | 574 | **574** | exact |
| CHEMBL3706088 pairs/compound | 34.0 | **34.0** | exact (19,518 pairs) |

Two things to be clear about.

**The two load-bearing numbers held.** Every claim this section actually rests on
-- that CHEMBL3706088 holds 574 compounds and screens at 34.0 matched pairs per
compound, five times the density of the corpus the paper's matched-pair results
use -- reproduces exactly, by the key builder's own cut enumeration.

**The three that failed all failed in the same direction: they understated the
argument.** The claim being made is that congeneric single-protocol corpora are
abundant rather than rare. The true counts are four to ten times larger than the
ones published, and the largest assay on EGFR holds 916 compounds rather than
225. Being wrong in one's own disfavour is still being wrong, and the reason is
the same as before: a manual search with no recorded filter. The original
probably applied a narrower one (an activity type, or a minimum compound count)
that nobody wrote down, which is precisely why it could not be checked.

The manuscript now says "thousands" rather than "hundreds", names
CHEMBL3706088 as the densest rather than the largest -- it is not the largest,
EGFR's CHEMBL5736995 is -- and states that the scan was exhaustive.
