# Matched-molecular-pair scope on the OpenADMET expansion set

Counts only. Nothing here is a result about attribution quality; it is the yield a matched-pair answer key could be built from, measured before any compute was committed to building one.

* Molecules: **7608** (7608 with at least one measured endpoint)
* Pairs sharing a core after 1 cut: **309855**
* After bounding the variable part at 33% of its own molecule and 13 heavy atoms, with a core of at least 8: **72527** over **5971** distinct molecules (median core 21 heavy atoms)
* Of those, usable on at least one endpoint (both molecules measured): **72507**

## Pairs per endpoint

| endpoint | usable pairs | median abs delta | 90th pct | endpoint SD | pairs > 1 SD |
|---|---|---|---|---|---|
| LogD | 69355 | 0.7 | 1.9 | 1.15 | 20414 |
| KSOL | 70050 | 38 | 246 | 116 | 22112 |
| HLM CLint | 42102 | 16.2 | 105 | 116 | 3729 |
| MLM CLint | 53587 | 129 | 1.06e+03 | 895 | 6461 |
| Caco-2 Permeability Papp A>B | 35401 | 2.91 | 13 | 9.72 | 6169 |
| Caco-2 Permeability Efflux | 35467 | 3.22 | 44 | 28.7 | 6336 |
| MPPB | 10900 | 6.7 | 27.7 | 15.8 | 2518 |
| MBPB | 9077 | 2.73 | 12.4 | 10.4 | 1259 |
| MGMB | 3452 | 5.72 | 17.7 | 9.06 | 1167 |

## What this does and does not settle

**Settled: yield is not the bottleneck.** All 9 endpoints carry more than
1,000 pairs whose measured change exceeds one standard deviation of the
endpoint's own spread, 70,165 such pairs in total. The arm structure a
pre-registered test needs --- 9 endpoints x 5 backbones x 6 attributors = 270
arms --- is far above the 101 arms that gave 80% power in the synthetic test.
Neither data volume nor statistical power is a reason not to build this.

**Settled: no new dependency and no new data.** The fragmentation is RDKit's
own `rdMMPA`, already installed; the measurements are the OpenADMET expansion
set already cached and already audited by the `openadmet` arm. Nothing here
needs a GPU, a licence or a download.

**Not settled, and the reason this is a programme rather than a dataset swap:
what an MMP delta licenses as an atom label.** In a pair, the changed atoms
*caused* the measured difference. That is a strong causal claim and it is the
whole attraction. But it does **not** follow that the unchanged core atoms are
irrelevant to the property --- the core may be essential and simply constant.
An answer key built by labelling the variable fragment positive and the core
negative is therefore labelling *"atoms that caused this difference"*, not
*"atoms that matter"*, and those are different questions. The defence of that
choice is the contribution, not a detail to be assumed.

This is precisely the failure mode that voided the CrippenLogP test: a key
asserted to be ground truth, never checked for recoverability, correlated
against until it produced a coefficient. Amendment 1 of
`PREREGISTRATION_synthetic_transfer.md` exists because of it, and any
pre-registration built on this scope must carry the same condition --- that
some attributor recovers the key above a floor on unshifted data --- fixed
before a coefficient is computed.

**Blocked on a deferred task.** The cheap version of that recoverability check
--- score existing attributions against a provisional key, before training
anything new --- cannot be run, because `node_attr` is not persisted
(`TASKS.md`) and the `openadmet` arm computed no ground-truth axis. That
deferred task is now on the critical path rather than a convenience.

**Precedent.** MolLedger (Ji, arXiv:2608.30636) evaluates attributions against
matched molecular pairs and reports that its additive architecture aligns with
MMP changes where other methods do not, so the chemical argument for MMPs as an
attribution reference is already made in the literature. Its metric is not ours:
MolLedger checks whether attribution *magnitudes* on the changed atoms track the
measured delta, which suits an architecture whose atom scores sum to the
prediction. This framework's ground-truth axis is a ranking metric over atoms,
for which an MMP gives a binary mask directly. The two are complementary, and
the preprint supports the premise without supplying the key.
