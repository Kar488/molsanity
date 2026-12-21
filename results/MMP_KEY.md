# Matched-pair atom key

Per-atom ground truth derived from laboratory measurements on matched molecular pairs. Atoms never varied on an endpoint are **unlabelled**, not negative: nothing was measured about them, and a key that converts untested into unimportant is how an answer key comes to look valid while being unrecoverable.

* Molecules read: **7608**
* Matched pairs: **65074**
* Large change: top **25%** of each endpoint's own |delta| distribution

* Labels: positive at a large-change rate >= **50%**, negative at <= **10%**, against a base rate of **25%**; atoms between the two are ambiguous and excluded, as are atoms varied in fewer than **4** pairs


## The key, at pair level

One entry per large-change pair: the two molecules and, for each, the atoms whose swap moved the endpoint. This is the unit the chemistry supports.

| endpoint | usable pairs | pair-level key entries | molecules aggregated | pos atoms | neg atoms | ambiguous atoms |
|---|---|---|---|---|---|---|
| LogD | 62280 | **15653** | 24 | 154 | 114 | 12865 |
| KSOL | 62891 | **15728** | 19 | 125 | 88 | 10495 |
| HLM CLint | 37575 | **9396** | 3 | 15 | 14 | 5137 |
| MLM CLint | 48177 | **12045** | 1 | 6 | 1 | 5563 |
| Caco-2 Permeability Papp A>B | 31882 | **7978** | 17 | 31 | 118 | 5052 |
| Caco-2 Permeability Efflux | 31954 | **7989** | 4 | 19 | 20 | 3150 |
| MPPB | 9844 | **2465** | 2 | 10 | 8 | 1993 |
| MBPB | 8236 | **2059** | 2 | 11 | 13 | 1492 |
| MGMB | 3249 | **816** | 0 | 0 | 0 | 685 |

**Pair-level key: 74129 entries across 9 endpoints.** Per-molecule aggregation yields only 72 molecule-endpoint keys and is reported as measured and rejected, not as the key.

## What was measured, and what was rejected

The key exists and is large. What took three attempts was the **labelling
rule**, and the two that failed are reported because each failed in a way that
says something about what a matched pair licenses.

**Attempt 1 — "implicated by any large-change pair wins". Degenerate.** An atom
varied across dozens of pairs will almost always sit in at least one
large-change pair, so nearly every tested atom became positive: on LogD that
produced roughly 18 conflicted atoms per keyed molecule, more atoms than most
of these molecules have. The negative class survived only where an atom
happened never to be conflicted. A key whose labels are decided by that much
conflict is not measuring what it claims to.

**Attempt 2 — a rate rule with an explicit ambiguous class.** An atom is
positive when its own large-change rate is clearly enriched above the 25% base
rate, negative when clearly depleted, and ambiguous otherwise. This is the
honest version and it **collapses the key**: 72 molecule-endpoint keys across
all nine endpoints, against 12,865 ambiguous atoms on LogD alone.

That collapse is not a threshold to be tuned until the yield looks acceptable.
It is a structural fact about the aggregation. The atoms of a swapped fragment
vary *together*, so within one pair they are indistinguishable; and the same
atom appears in many different fragments across different cuts, so its
large-change rate averages toward the base rate. Per-atom, per-molecule labels
are therefore close to uninformative however the thresholds are set.

**What was kept — the pair as the unit.** A matched pair states that swapping
*this* substituent moved the endpoint. That statement is well posed, and there
are 74,129 of them. It is only the aggregation into a per-molecule atom mask
that is not. The pair-level key is therefore the artifact, and the per-molecule
aggregation is reported here as measured and rejected rather than quietly
dropped.

## What this costs

The framework's ground-truth axis (`gt_auroc`) scores one molecule at a time
against one atom mask. A pair-level key does not fit that harness: scoring it
means asking whether an attributor ranks the changed atoms above the unchanged
ones *for a given pair*, which is a new scoring path rather than a new dataset
behind the existing one. That is a real cost and it is the honest answer to
"can the matched-pair key be dropped into the existing audit" --- it cannot.

It is also the same shape as MolLedger's evaluation (arXiv:2608.30636), which
compares attributions across matched pairs rather than against a per-molecule
mask. That the independent route arrives at the same unit is mild evidence the
unit is right.

## Still not established

Nothing here shows any attributor recovers this key. That is the
recoverability condition Amendment 1 added after CrippenLogP, it remains
unmeasured, and no pre-registered test should be written against this key until
it is. The key being large is not the key being recoverable --- CrippenLogP was
large too.

## Since measured (appended 2026-12-21)

The recoverability condition above has since been measured, in
`results/MMP_RECOVERABILITY.md`: over 90 arms on GINE, the key is recoverable
on **KSOL** (median AUROC 0.748, lift +0.254 over a same-size random fragment,
22 of 24 arms positive) and **LogD** (0.584, +0.088, 20 of 24), and **inverted
on MLM CLint** (0.437 against a 0.501 control, lift -0.063, 8 of 24). The
section above is left as written because the sequence matters: the condition
was stated before it was measured, not after the answer was known.
