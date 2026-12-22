# Are the arms of each block comparable?

Every within-block comparison in this paper assumes that the attributor
arms of one (dataset, backbone, split, seed) family were scored on the
same molecules against the same model. Neither can depend on the
attributor, so a disagreement is a defect. This is that check, run over
every records root, by the code the manuscript's macros read.

| root | arms | families | families with <3 arms | flagged as stored | flagged as published |
| --- | ---: | ---: | ---: | ---: | ---: |
| `audit` | 116 | 18 | 66 | 2 | 2 |
| `crippen` | 20 | 4 | 0 | 0 | 0 |
| `crippen_gps` | 20 | 4 | 0 | 0 | 0 |
| `crippen_oos` | 150 | 30 | 0 | 0 | 0 |
| `crossed` | 48 | 8 | 0 | 4 | 0 |
| `crossed_hard` | 48 | 8 | 0 | 4 | 0 |
| `crossed_mm` | 48 | 8 | 0 | 0 | 0 |
| `crossed_repro` | 24 | 4 | 0 | 0 | 0 |
| `mmp_shift` | 240 | 60 | 0 | 0 | 0 |
| `openadmet` | 90 | 18 | 0 | 0 | 0 |
| `selection` | 210 | 30 | 0 | 0 | 0 |
| `selection_backbones` | 720 | 120 | 0 | 0 | 0 |
| `selection_delete` | 180 | 30 | 0 | 0 | 0 |
| `synthetic_transfer` | 720 | 120 | 0 | 0 | 0 |
| **total** | **2634** | **462** | 66 | 10 | **2** |

## Arms that are not comparable as published

- `audit` Benzene/GINE/random/flat **PGExplainer**: 55 of 200 molecules shared with its block; of those, 20 predicted classes and 55 confidences differ from its siblings (max gap 0.464).
- `audit` FluorideCarbonyl/GINE/random/flat **SubgraphX**: 55 of 200 molecules shared with its block; of those, 1 predicted class and 54 confidences differ from its siblings (max gap 0.436).

8 further arm(s) are flagged as stored and cleared once the published recomputation against the frozen predictor is applied, which checks that repair rather than asserting it.

## The families with fewer than three arms

A family needs three arms before the odd one out can be named, and
66 families here have fewer. They are not all the same case:

- **62 hold a single arm.** One attributor on one backbone:
  there is no within-block comparison to check, so nothing is at risk.
- **4 hold two arms**, compared against each other directly.
  2 record a predicted class or a confidence, and of those 0 disagree.
  The remaining 2 are regression cells, which record neither, so
  agreement about the model cannot be established for them either way.

## What this does not establish

A two-arm disagreement is symmetric: it shows one of the two arms was
scored wrongly without showing which. The check detects a
*disagreement* between siblings, so a defect that displaced every arm
of a family in the same way would be invisible to it. And a shared
molecule set and a shared predictor are preconditions of a comparison,
not evidence that the comparison is informative.
