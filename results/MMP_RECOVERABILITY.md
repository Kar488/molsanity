# Is the matched-pair key recoverable?

The condition Amendment 1 of `PREREGISTRATION_synthetic_transfer.md` added after the CrippenLogP test ran to completion against a target no attributor could recover. Asked **before** any pre-registration is written against this key, because its answer decides whether such a document should be written at all.

**The question.** For one large-change matched pair and one of its molecules, does the attributor rank the swapped atoms above that molecule's other atoms? A per-(pair, molecule) AUROC, averaged over the arm. This asks whether the attributor finds the atoms that explain *this specific difference* --- what a matched pair licenses, and the same unit MolLedger uses. It is **not** a claim that the unchanged core is unimportant to the property in general.

**The control, and why the result is uninterpretable without it.** Every key rationale is a small peripheral fragment by construction (at most a third of the molecule, at most 13 atoms). An attributor whose magnitudes merely track centrality would score below chance on the key without having found or missed anything. Each arm is therefore also scored against a **same-size random fragment of the same molecule under the same attribution**, and the interpretable quantity is the lift of one over the other. The control lands at 0.500 median across all 90 arms, which is chance, so the controls are behaving and the lifts below are real.

Floor 0.6 --- the value `crippen_posthoc.WEAK_FLOOR` committed before this key existed, reused unchanged. Backbone GINE (the only one the OpenADMET arm trained), 6 checkpoints per endpoint, 60 pairs per arm, `ig_steps` 50 from the run budget.

> **This file was rewritten on 2026-12-21 after a bug was found in the script that produced its first version.** The first version passed no `task` to `build_attributor`, which defaults to `graph-classification`; against a one-output regression head that makes GNNExplainer's objective degenerate and its node mask identically zero. All 18 of its arms were therefore undefined **by construction**, and the first version reported that as a property of the checkpoints. It was a property of the call. The four gradient attributors were materially unaffected --- their numbers below are identical to the first version's to three decimals, apart from IntegratedGradients, which moved by 0.001 because `ig_steps` now comes from the run budget (50) instead of the library default (25). The pre-correction result is kept at `results/mmp_recoverability_precorrection.json`. `run_all.run_cell` has always passed `task=task`, so no pipeline cell and no committed result was affected.

## Answer: yes, on three endpoints of four

> **A fourth endpoint, HLM CLint, was probed on 2026-12-22 and is included in the endpoint tables below.** It was added by the coverage rule recorded in `molsanity/data/manifest.py` (70.6%, the next column down after the original three) and probed under identical parameters --- GINE, 6 checkpoints, 60 pairs per arm, `ig_steps` 50, same floor --- so its rows are read against the others directly. It is a **separate run** with its own artifact, `results/mmp_recoverability_hlm.json`, so the pooled counts in the bullets immediately below still describe the original three endpoints only and have not been recomputed. The decision to probe it was taken, and the endpoint registered, **before** `scripts/mmp_shift_test.py` had computed any coefficient, so the admission cannot have been chosen to rescue that test. See `results/PREREGISTRATION_4_DRAFT_endpoint_expansion.md`.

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
| HLM CLint | 30 | 0.538 | 0.502 | +0.027 | 16/30 |
| Caco-2 Papp A>B | 30 | 0.738 | 0.503 | +0.175 | 23/30 |
| Caco-2 Efflux | 30 | 0.449 | 0.506 | -0.053 | 13/30 |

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
| HLM CLint | 24 | 0.607 | 0.505 | +0.069 | 16/24 |
| Caco-2 Papp A>B | 24 | 0.767 | 0.502 | +0.222 | 22/24 |
| Caco-2 Efflux | 24 | 0.523 | 0.502 | +0.008 | 13/24 |

**GuidedBackprop scored 97 of 120 molecules per arm, not 120.** On the rest its attribution is constant across the molecule's atoms, which ranks nothing and is recorded as undefined rather than as 0.5. It is the only attributor here that does that, and it does it on roughly one molecule in five.

## What this licenses

**A pre-registered test on this key may be written, for KSOL and LogD.** The key is recoverable there: 22 of 24 and 20 of 24 arms beat a same-size random fragment of the same molecule, with median lifts of +0.254 and +0.088 and a control sitting on chance. That is the condition CrippenLogP failed, and it is the only reason a null on this key would mean anything.

**It may not be written for MLM CLint.** Median AUROC 0.437 against a control of 0.501, a median lift of **-0.063** over the four gradient attributors, and only 8 of 24 arms above zero lift. The attributors there rank the experimentally implicated atoms *below* the molecule's other atoms, consistently and across every checkpoint. Including that endpoint would repeat the CrippenLogP mistake with the sign reversed: correlating a signal against a target the attributors do not recover.

**HLM CLint, probed later, is recoverable --- and lands between LogD and KSOL.** Median AUROC 0.607 against a control of 0.505, median lift +0.069, 16 of 24 arms above zero lift and 13 of 24 clearing the 0.6 floor. On AUROC it is the second-best of the four; on how many arms beat the control it is third. Either way it is unambiguously on the recoverable side of the line MLM CLint falls the wrong side of, and a pre-registered test on this key may be written for it. The caveat is in the next section, and it is not a small one.

The right reading of the MLM result is not that the key is wrong there. The key is the same construction on all three endpoints, built from the same fragmentation and the same large-change rule. What differs is the model and what the attributors do with it, and a negative lift is a statement about those, not about the laboratory measurements.

## Caco-2: one endpoint in, one out

Probed 2026-12-22 after Pre-registration 3 came back void, to find out whether
a replacement real-molecule test could be bought at all. Same parameters as
every row above: GINE, 6 checkpoints per endpoint, 60 pairs per arm,
`ig_steps` 50, floor 0.60. The log10 transform on both was fixed in
`results/CACO2_TRANSFORM_DECISION.md` and committed before the dataset specs
existed. Artifact: `results/mmp_recoverability_caco2.json`.

**Caco-2 Papp A>B clears, and clears well.** Over the four gradient
attributors: median AUROC **0.767** against a control of 0.502, median lift
**+0.222**, **22 of 24** arms above zero lift and **21 of 24** above the floor.
That is the strongest endpoint of the five measured --- above KSOL's 0.748 ---
and it is the only one where all four gradient attributors clear the floor on
five or six checkpoints each (Saliency 0.790, GuidedBackprop 0.811,
InputXGradient 0.741, IntegratedGradients 0.695).

**Caco-2 Efflux does not clear.** Median AUROC 0.523 against a control of
0.502, median lift **+0.008** --- indistinguishable from the control --- with
10 of 24 arms above the floor. It is not an inversion like MLM CLint's; it is
an absence. The key is simply not recoverable there by most of what was tried.

| endpoint | 4-gradient AUROC | lift | ≥ 0.60 | verdict |
| --- | ---: | ---: | ---: | --- |
| Caco-2 Papp A>B | 0.767 | +0.222 | 21/24 | **admissible** |
| Caco-2 Efflux | 0.523 | +0.008 | 10/24 | **not admissible** |

Efflux carries the same caveat HLM CLint does and it cannot be argued away
here: its models are weak (test rmse 0.333–0.422 on a log10 target of standard
deviation 0.445, scaffold r2 0.240–0.243). A weak fit and a failed attributor
are not separable from a null recoverability score. What the probe can say is
that the endpoint has not earned a place in a paid-for arm, which is the
decision it was run to make.

One detail inside Efflux is worth keeping, because it is the pattern this file
documents elsewhere: **GuidedBackprop clears the floor on 6 of 6 Efflux
checkpoints at 0.678 while IntegratedGradients inverts at 0.261.** On the same
six checkpoints. That is now the third endpoint on which the gradient
attributor ranking reorders, after HLM CLint and the original three.

## Two candidate attributors, measured and both rejected

Measured 2026-12-22 on the two endpoints that are clean for a replacement test
(HLM CLint and Caco-2 Papp A>B), under the same parameters as every row above.
Artifacts: `results/mmp_recoverability_candidates_hlm.json` and
`..._candidates_papp.json`. The admission rule --- clears the 0.60 floor with
positive median lift, or it is out --- was committed at `e91e564`, before
either number existed, because the reason for looking was that a replacement
test is short of arms and that is a motivated reason.

| candidate | endpoint | AUROC | control | lift | ≥ 0.60 | undefined |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Deconvolution | HLM CLint | **0.778** | 0.504 | +0.253 | 4/6 | 0 |
| Deconvolution | Caco-2 Papp A>B | **0.596** | 0.498 | +0.036 | 3/6 | 0 |
| GraphMask | HLM CLint | 0.336 | 0.499 | −0.178 | 0/6 | 0 |
| GraphMask | Caco-2 Papp A>B | 0.391 | 0.490 | −0.128 | 1/6 | 0 |

**GraphMask inverts the key on both endpoints** and is rejected without
ambiguity. Its `n_undefined` is 0 on every arm, so it produced a real, varied
mask on every molecule and every time ranked the key's atoms below the
molecule's others. That distinguishes it from the degenerate-mask artefact
that cost this file's first version its GNNExplainer rows, which was a missing
`task` argument and is not present here. GraphMask and GNNExplainer are both
mask-learning methods and both invert this key while the gradient methods do
not; two instances is a pattern, not a mechanism, and no mechanism is claimed.

**Deconvolution is the harder case and is also rejected.** It is the best
single attributor measured on HLM CLint --- 0.778, above InputXGradient's
0.763 --- and on Caco-2 Papp A>B it returns **0.596 against a floor of
0.600**. Four thousandths.

The rule as committed says "clears the 0.60 floor with positive median lift"
and does not say whether that is per endpoint or pooled across them. That
ambiguity is ours and it was not noticed until the numbers made it matter.
Pooled over both endpoints Deconvolution returns 0.636 and 7 of 12 arms above
the floor, so **the pooled reading admits it and the per-endpoint reading
rejects it.** We take the per-endpoint reading, for two reasons:

1. It is the stricter one, and we are choosing between readings *after* seeing
   which one admits. Choosing the admitting reading at that point cannot be
   distinguished from choosing the reading that helps.
2. It is the only reading consistent with what this project already committed
   to. `results/PREREGISTRATION_4_DRAFT_endpoint_expansion.md` refuses
   per-endpoint attributor selection in terms --- dropping
   IntegratedGradients on HLM CLint while keeping it on KSOL would select
   attributors per endpoint on measured performance. An attributor admitted on
   one endpoint of the set and not the other produces exactly that non-uniform
   arm set.

So the arm set for any replacement test stays at the four gradient
attributors. Deconvolution is not excluded as a method --- 0.778 on HLM CLint
is a real result and is reported as one --- it is excluded from a *uniform*
arm set because it does not clear on both endpoints of that set.

Recording 0.596 as a rejection is the same act as declining to lower the floor
for LogD, and it has the same justification: a threshold that moves when it is
inconvenient was never a threshold.

## On HLM CLint the attributor ranking reverses

This was not anticipated and is not a convenient result. Per attributor, over the six HLM CLint checkpoints:

| attributor | arms | AUROC median | lift median | lift range | clears 0.6 | mean scores/arm |
|---|---|---|---|---|---|---|
| InputXGradient | 6 | 0.763 | +0.218 | +0.074 to +0.356 | 5/6 | 120 |
| Saliency | 6 | 0.742 | +0.174 | +0.031 to +0.341 | 5/6 | 120 |
| GuidedBackprop | 6 | 0.490 | -0.030 | -0.151 to +0.192 | 2/6 | 118 |
| IntegratedGradients | 6 | 0.410 | -0.028 | -0.249 to +0.110 | 1/6 | 120 |
| GNNExplainer | 6 | 0.191 | **-0.226** | -0.381 to -0.016 | 0/6 | 120 |

Set that against the same table for the original three endpoints, higher up this file. **The order of the four gradient attributors is almost exactly inverted.** IntegratedGradients was the strongest of them there (median 0.655, lift +0.156) and is the weakest of them here (0.410, -0.028). Saliency and InputXGradient were the two weakest there (0.563 and 0.531) and are the two strongest here, by a wide margin, and they are the *only* two that clear the floor on this endpoint at all.

What this does and does not mean:

* **It is not noise.** Saliency and InputXGradient are positive on 6 of 6 HLM checkpoints with a worst case of +0.031; IntegratedGradients is negative on 4 of 6 with a worst case of -0.249. Those are separated distributions, not overlapping ones, and every arm scores all 120 molecules.
* **It is not a difference in the key.** The HLM key is the same construction, the same fragmentation and the same large-change rule as the other three, and the control sits at 0.502 --- chance --- exactly as it does elsewhere.
* **It is not explained by model quality alone.** These checkpoints are weak in absolute terms (test r2 0.230 to 0.324, against 0.425 to 0.517 for KSOL GINE on the same backbone and budget), and that weakness is a real limit on how much any attribution here can mean. But it cannot explain a *reordering*: all five attributors read the same six checkpoints, so whatever the model does or does not know, it is held constant across the rows of the table above.

The consequence for the paper is direct and uncomfortable for a common practice. A reader --- or a referee --- who asks "which attributor should I use?" cannot be answered from this key. IntegratedGradients is the best of the gradient methods on three endpoints and the worst on the fourth, under one backbone, one split rule and one budget. Any ranking of attributors established on a single endpoint is an artifact of that endpoint. That is a claim this file can support, and it is a stronger claim than the one the probe was commissioned to test.

It also sharpens the cost of admitting HLM CLint to a wider arm. An endpoint whose recoverability rests on two of five attributors is recoverable, but it will contribute arms that are far from interchangeable with the others, and `results/PREREGISTRATION_4_DRAFT_endpoint_expansion.md` assumed interchangeable arms when it computed power. That assumption now has evidence against it and the draft must say so before any arm is paid for.

## GNNExplainer inverts the key, on every arm

Not undefined --- that was the bug. With the explainer in regression mode its node mask is varied (24 unique values over 24 atoms on `gine_01cf05febeb155e4.pt`, range 1.97 to 3.52), every arm produces a score, and every score is on the wrong side:

* **0 of 18 arms above chance.** AUROC range **0.099 to 0.500**, median 0.320.
* **18 of 18 arms with negative lift.** Range -0.417 to -0.006, median -0.183.
* On all three endpoints: KSOL -0.305, MLM CLint -0.343, LogD -0.084.

**A fourth endpoint has since made it four for four.** On HLM CLint, GNNExplainer is above the floor on **0 of 6** arms, AUROC median **0.191** (range 0.100 to 0.453), and negative on **6 of 6** with a median lift of **-0.226**. That is its worst showing of the four endpoints, and it was produced by a later, separate run against a dataset that did not exist in the manifest when the first three were measured. The inversion now holds across four endpoints, two runs, and a model that is appreciably worse at its task than the others --- so it is not conditional on any of those.

An inversion this consistent is a finding about GNNExplainer on these regression models, not a missing measurement. Its mask concentrates on the conserved core and away from the substituted fragment --- which is what the random-fragment control is there to distinguish, and the control sits on chance, so the effect is not that peripheral atoms score low in general.

GNNExplainer is therefore excluded from the pre-registered test, and `results/PREREGISTRATION_mmp_shift.md` Amendment 1 records that the exclusion was first justified by the zero mask (an artefact) and now rests on this (a measurement). The arm set does not change.

## What is still not established

That a drop in `fidelity_ratio` predicts a loss of *this* key's localisation under shift. Nothing here touches a shift split, the signal, or any coefficient; this measures only that the target exists and can be found, and it deliberately mixes the random and scaffold checkpoints rather than contrasting them. The detector question on real molecules remains open, and it has a test set where asking it is meaningful.
