# Asking a question the model can actually answer

Three real-molecule routes have failed, and the reasons are different each
time:

| route | key | why it failed |
| --- | --- | --- |
| Matched pairs on measured ADME | difference-based | void: needs a portable sign per atom |
| Congeneric potency (PI3K-alpha) | difference-based | no atom resolves at all |
| Site of metabolism | structural, readable | **the model does not use the labelled atoms** |

The third is the instructive one. The key was correct, aligned and
experimental. The test still could not resolve anything, because localisation
sat at chance (0.490, 95% CI [0.472, 0.508]): a clearance model predicts *how
fast* from global properties, while the key says *where*. The question and the
answer key were about different things.

So the fix is not a better key or a better model. It is to make the key and the
model's target the **same thing**.

## The construction

An activity cliff is a pair of near-identical molecules with a large potency
difference. Within a matched pair everything but one position is held constant,
so the differing atoms are causal *for that pair*, by construction.

This closes both earlier failures at once:

1. **No portable sign is required.** The void matched-pair key demanded that an
   atom's effect hold the same direction in every context -- a near-additivity
   assumption true of lipophilicity and false of potency. A single pair demands
   nothing of other contexts, so that failure mode cannot arise.

2. **The shortcut escape is closed, not assumed away.** Two compounds differing
   at one position by a large activity gap cannot both be predicted from global
   descriptors: a model ignoring the differing atom must get at least one
   wrong. So the test can be **conditioned on the model resolving the pair**,
   and on retained pairs the model demonstrably used the atom. The
   site-of-metabolism null cannot recur, because the thing that caused it is
   now a selection criterion rather than a hope.

## Measured feasibility, not asserted

Probed with `scripts/cliff_probe.py` against MoleculeACE (Tilborg et al.,
30 ChEMBL targets, 48,714 compounds, 18,831 flagged cliff compounds), reusing
this project's own fragmentation from `mmp_key.py`. Cliff pairs require a
shared core and a gap of at least 1.0 log unit.

Four largest targets:

| target | compounds | cliff pairs | compounds with a resolved atom |
| --- | --- | --- | --- |
| CHEMBL233_Ki | 3142 | 7556 | 1567 |
| CHEMBL234_Ki | 3657 | 4630 | 1584 |
| CHEMBL244_Ki | 3097 | 9369 | 1749 |
| CHEMBL214_Ki | 3317 | 2367 | 1171 |

**6071 compounds with a resolved atom over four of thirty targets**, against 95
for the site-of-metabolism key, 24 for the best matched-pair key, 2 for the
AstraZeneca key and 0 for PI3K-alpha.

### Two corrections to that headline, stated here rather than discovered later

- The figures above **union** the differing atoms across every pair a compound
  appears in, which inflates the key. A real test is per *pair*: molecule A
  scored against the atoms that distinguish it from partner B, for that pair.
- The default fragmentation is **coarse**. On CHEMBL233_Ki the differing-atom
  count has median 9 and mean 8.7, which is a substituent, not a point change.

Requiring a genuinely sharp difference costs most pairs and still clears every
previous route:

| threshold | pairs | share |
| --- | --- | --- |
| <= 1 differing atom | 31 | 0.4% |
| <= 2 | 139 | 1.8% |
| <= 3 | 297 | 3.9% |
| <= 5 | 889 | 11.8% |
| <= 8 | 3311 | 43.8% |

At <= 3 differing atoms, **one target yields 297 pairs over 349 distinct
compounds** -- already 3.7x the entire site-of-metabolism key, before the other
29 targets.

## What is not yet established

This is a feasibility probe. It shows a key can be resolved at useful scale and
that the design forecloses both known failure modes. It does not show the
reliability signal works: that requires a pre-registration written before the
key is built, and the key built before any attribution is scored. Nothing here
licenses a claim about the signal.

The endpoint is potency, which is the endpoint that voided the matched-pair
key. That is not a contradiction -- it voided it through the portable-sign
requirement, which this construction does not make -- but it does mean the
assumption deserves checking rather than restating.
