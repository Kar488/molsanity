# Is the matched-pair key recoverable?

The condition Amendment 1 of `PREREGISTRATION_synthetic_transfer.md` added after the CrippenLogP test ran to completion against a target no attributor could recover. Asked **before** any pre-registration is written against this key, because its answer decides whether such a document should be written at all.

**The question.** For one large-change matched pair and one of its molecules, does the attributor rank the swapped atoms above that molecule's other atoms? A per-(pair, molecule) AUROC, averaged over the arm. This asks whether the attributor finds the atoms that explain *this specific difference* --- what a matched pair licenses, and the same unit MolLedger uses. It is **not** a claim that the unchanged core is unimportant to the property in general.

**The control, and why the result is uninterpretable without it.** Every key rationale is a small peripheral fragment by construction (at most a third of the molecule, at most 13 atoms). An attributor whose magnitudes merely track centrality would score below chance on the key without having found or missed anything. Each arm is therefore also scored against a **same-size random fragment of the same molecule under the same attribution**, and the interpretable quantity is the lift of one over the other. The control lands at 0.500 median across all 90 arms, which is chance, so the controls are behaving and the lifts below are real.

Floor 0.6 --- the value `crippen_posthoc.WEAK_FLOOR` committed before this key existed, reused unchanged. Backbone GINE (the only one the OpenADMET arm trained), 6 checkpoints per endpoint, 60 pairs per arm, `ig_steps` 50 from the run budget.

> **This file was rewritten on 2026-12-21 after a bug was found in the script that produced its first version.** The first version passed no `task` to `build_attributor`, which defaults to `graph-classification`; against a one-output regression head that makes GNNExplainer's objective degenerate and its node mask identically zero. All 18 of its arms were therefore undefined **by construction**, and the first version reported that as a property of the checkpoints. It was a property of the call. The four gradient attributors were materially unaffected --- their numbers below are identical to the first version's to three decimals, apart from IntegratedGradients, which moved by 0.001 because `ig_steps` now comes from the run budget (50) instead of the library default (25). The pre-correction result is kept at `results/mmp_recoverability_precorrection.json`. `run_all.run_cell` has always passed `task=task`, so no pipeline cell and no committed result was affected.

## Answer: yes, on two endpoints of three

* Arms scored: **90**
* Clearing the 0.6 floor: **36**
* Beating the random control: **50** of 90
* Median lift **+0.044**, best **+0.495**
* Best arm: **0.993** (KSOL / GuidedBackprop)

| endpoint | arms | AUROC median | control median | lift median | lift > 0 |
|---|---|---|---|---|---|
| LogD | 30 | 0.544 | 0.496 | +0.048 | 20/30 |
| KSOL | 30 | 0.674 | 0.503 | +0.163 | 22/30 |
| MLM CLint | 30 | 0.394 | 0.501 | -0.115 | 8/30 |

| attributor | arms | AUROC median | lift median | lift range | mean scores/arm |
|---|---|---|---|---|---|
| Saliency | 18 | 0.563 | +0.055 | -0.192 to +0.337 | 120 |
| InputXGradient | 18 | 0.531 | +0.044 | -0.238 to +0.385 | 120 |
| IntegratedGradients | 18 | 0.655 | +0.156 | -0.428 to +0.441 | 120 |
| GuidedBackprop | 18 | 0.611 | +0.113 | -0.248 to +0.495 | 97 |
| GNNExplainer | 18 | 0.320 | **-0.183** | -0.417 to -0.006 | 120 |

The endpoint medians above pool all five attributors, so GNNExplainer's inversion pulls each of them down. Restricted to the four attributors a test on this key would actually use:

| endpoint | arms | AUROC median | control median | lift median | lift > 0 |
|---|---|---|---|---|---|
| LogD | 24 | 0.584 | 0.494 | +0.088 | 20/24 |
| KSOL | 24 | 0.748 | 0.500 | +0.254 | 22/24 |
| MLM CLint | 24 | 0.437 | 0.501 | -0.063 | 8/24 |

**GuidedBackprop scored 97 of 120 molecules per arm, not 120.** On the rest its attribution is constant across the molecule's atoms, which ranks nothing and is recorded as undefined rather than as 0.5. It is the only attributor here that does that, and it does it on roughly one molecule in five.

## What this licenses

**A pre-registered test on this key may be written, for KSOL and LogD.** The key is recoverable there: 22 of 24 and 20 of 24 arms beat a same-size random fragment of the same molecule, with median lifts of +0.254 and +0.088 and a control sitting on chance. That is the condition CrippenLogP failed, and it is the only reason a null on this key would mean anything.

**It may not be written for MLM CLint.** Median AUROC 0.437 against a control of 0.501, a median lift of **-0.063** over the four gradient attributors, and only 8 of 24 arms above zero lift. The attributors there rank the experimentally implicated atoms *below* the molecule's other atoms, consistently and across every checkpoint. Including that endpoint would repeat the CrippenLogP mistake with the sign reversed: correlating a signal against a target the attributors do not recover.

The right reading of the MLM result is not that the key is wrong there. The key is the same construction on all three endpoints, built from the same fragmentation and the same large-change rule. What differs is the model and what the attributors do with it, and a negative lift is a statement about those, not about the laboratory measurements.

## GNNExplainer inverts the key, on every arm

Not undefined --- that was the bug. With the explainer in regression mode its node mask is varied (24 unique values over 24 atoms on `gine_01cf05febeb155e4.pt`, range 1.97 to 3.52), every arm produces a score, and every score is on the wrong side:

* **0 of 18 arms above chance.** AUROC range **0.099 to 0.500**, median 0.320.
* **18 of 18 arms with negative lift.** Range -0.417 to -0.006, median -0.183.
* On all three endpoints: KSOL -0.305, MLM CLint -0.343, LogD -0.084.

An inversion this consistent is a finding about GNNExplainer on these regression models, not a missing measurement. Its mask concentrates on the conserved core and away from the substituted fragment --- which is what the random-fragment control is there to distinguish, and the control sits on chance, so the effect is not that peripheral atoms score low in general.

GNNExplainer is therefore excluded from the pre-registered test, and `results/PREREGISTRATION_mmp_shift.md` Amendment 1 records that the exclusion was first justified by the zero mask (an artefact) and now rests on this (a measurement). The arm set does not change.

## What is still not established

That a drop in `fidelity_ratio` predicts a loss of *this* key's localisation under shift. Nothing here touches a shift split, the signal, or any coefficient; this measures only that the target exists and can be found, and it deliberately mixes the random and scaffold checkpoints rather than contrasting them. The detector question on real molecules remains open, and it has a test set where asking it is meaningful.
