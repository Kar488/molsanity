# Is the matched-pair key recoverable?

The condition Amendment 1 of `PREREGISTRATION_synthetic_transfer.md` added after the CrippenLogP test ran to completion against a target no attributor could recover. Asked **before** any pre-registration is written against this key, because its answer decides whether such a document should be written at all.

**The question.** For one large-change matched pair and one of its molecules, does the attributor rank the swapped atoms above that molecule's other atoms? A per-(pair, molecule) AUROC, averaged over the arm. This asks whether the attributor finds the atoms that explain *this specific difference* --- what a matched pair licenses, and the same unit MolLedger uses. It is **not** a claim that the unchanged core is unimportant to the property in general.

**The control, and why the result is uninterpretable without it.** Every key rationale is a small peripheral fragment by construction (at most a third of the molecule, at most 13 atoms). An attributor whose magnitudes merely track centrality would score below chance on the key without having found or missed anything. Each arm is therefore also scored against a **same-size random fragment of the same molecule under the same attribution**, and the interpretable quantity is the lift of one over the other. The control lands at 0.497 median across all 72 arms, which is chance, so the controls are behaving and the lifts below are real.

Floor 0.6 --- the value `crippen_posthoc.WEAK_FLOOR` committed before this key existed, reused unchanged. Backbone GINE (the only one the OpenADMET arm trained), 6 checkpoints per endpoint, 60 pairs per arm.

## Answer: yes, on two endpoints of three

* Arms scored: **72**
* Clearing the 0.6 floor: **36**
* Beating the random control: **49** of 72
* Median lift **+0.105**, best **+0.495**
* Best arm: **0.993** (KSOL / GuidedBackprop)

| endpoint | arms | AUROC median | control median | lift median | lift > 0 |
|---|---|---|---|---|---|
| LogD | 24 | 0.584 | 0.493 | +0.088 | 20/24 |
| KSOL | 24 | 0.748 | 0.500 | +0.254 | 21/24 |
| MLM CLint | 24 | 0.451 | 0.501 | -0.050 | 8/24 |

| attributor | arms | lift median | lift range |
|---|---|---|---|
| Saliency | 18 | +0.055 | -0.192 to +0.337 |
| InputXGradient | 18 | +0.044 | -0.238 to +0.385 |
| IntegratedGradients | 18 | +0.155 | -0.427 to +0.441 |
| GuidedBackprop | 18 | +0.113 | -0.248 to +0.495 |

## What this licenses

**A pre-registered test on this key may now be written, for KSOL and LogD.**
The key is recoverable there: 21 of 24 and 20 of 24 arms beat a same-size
random fragment of the same molecule, with median lifts of +0.254 and +0.088
and a control sitting on chance. That is the condition CrippenLogP failed, and
it is the only reason a null on this key would mean anything.

**It may not be written for MLM CLint.** Median AUROC 0.451 against a control
of 0.501, a median lift of **-0.050**, and only 8 of 24 arms above zero lift.
The attributors there rank the experimentally implicated atoms *below* the
molecule's other atoms, consistently and across every checkpoint. Including
that endpoint would repeat the CrippenLogP mistake with the sign reversed:
correlating a signal against a target the attributors do not recover.

The right reading of the MLM result is not that the key is wrong there. The
key is the same construction on all three endpoints, built from the same
fragmentation and the same large-change rule. What differs is the model and
what the attributors do with it, and a negative lift is a statement about
those, not about the laboratory measurements.

## GNNExplainer produced nothing at all

18 of 18 arms undefined, 120 undefined scores each, on every endpoint and every
checkpoint. The cause was checked directly rather than inferred: on these
regression checkpoints the wrapper's node mask comes back **identically zero**
(min 0, max 0, one unique value over 25 atoms). An attributor that assigns
every atom the same score ranks nothing, so it is reported as undefined rather
than as 0.5 --- scoring it as chance would credit it with a measurement it did
not make.

This is reported here as observed on the three OpenADMET regression arms. It
raises a question about the existing `openadmet` arm, whose GNNExplainer cells
computed coherence and occlusion against that same node mask; whether those
cells are affected is **not** established by this check and is open in
`TASKS.md`.

## What is still not established

That a drop in `fidelity_ratio` predicts a loss of *this* key's localisation
under shift. Nothing here touches a shift split, the signal, or any
coefficient; this measures only that the target exists and can be found. The
detector question on real molecules remains open, and it now has a test set
where asking it is meaningful --- which it did not have this morning.
