#!/usr/bin/env bash
# Measure two CANDIDATE attributors against the matched-pair key, on the two
# endpoints that are clean for a replacement test.
#
# Why. Pre-registration 3 is void. KSOL and LogD cannot be reused -- their
# pooled coefficient has been seen. The clean endpoint pool is HLM CLint and
# Caco-2 Papp A>B, which at 5 backbones x 4 attributors is 40 arms, power
# 0.456: no better than the test that just came back void. Adding attributors
# is the only way to raise the arm count without a third endpoint.
#
# The rule, and it is not negotiable: an attributor is admitted if and only if
# it clears the 0.60 floor with positive median lift, and the measurement is
# published whatever it says. Picking attributors by whether they help the
# power calculation is exactly the degree of freedom the pre-registrations
# exist to close. results/PREREGISTRATION_4_DRAFT_endpoint_expansion.md says
# in terms that admitting GraphMask without first measuring it violates that
# document; this is the measurement it demands.
#
# The two candidates:
#   Deconvolution -- the fifth Captum method, already in _CAPTUM_METHODS, with
#     a measured single-sign defect on 44 of 80 molecules disclosed in
#     results/AUDIT_ANALYSES.md. Cheap.
#   GraphMask     -- implemented at molsanity/attributors/graph_mask.py and
#     regression-capable, but it appears in no config and no published result,
#     so nothing is known about it on this key. Slower: it trains a mask.
#
# No training happens here. Both read the checkpoints the HLM and Caco-2
# probes already produced. Default ATTRIBUTORS is untouched, so every
# published row keeps reproducing from its original command; these land in
# their own artifacts.
set -u

REPO=/home/user/molsanity
LOG=/home/user/msruns/candidate_attributors.log
exec >> "$LOG" 2>&1
echo "=== run_candidate_attributors started $(date -u +'%F %T') UTC ==="

cd "$REPO" || exit 1

echo "--- HLM CLint at $(date -u +'%F %T') ---"
nice -n 10 python scripts/mmp_recoverability.py \
  --run /home/user/msruns/hlm_probe \
  --key "$REPO/results/mmp_key.json.gz" \
  --endpoint "HLM CLint" \
  --attributor Deconvolution --attributor GraphMask \
  --backbone GINE --max-pairs 60 \
  --json "$REPO/results/mmp_recoverability_candidates_hlm.json"
echo "--- HLM exited $? at $(date -u +'%F %T') ---"

echo "--- Caco-2 Papp at $(date -u +'%F %T') ---"
nice -n 10 python scripts/mmp_recoverability.py \
  --run /home/user/msruns/caco2_probe \
  --key "$REPO/results/mmp_key.json.gz" \
  --endpoint "Caco-2 Permeability Papp A>B" \
  --attributor Deconvolution --attributor GraphMask \
  --backbone GINE --max-pairs 60 \
  --json "$REPO/results/mmp_recoverability_candidates_papp.json"
echo "--- Papp exited $? at $(date -u +'%F %T') ---"
echo "=== run_candidate_attributors finished $(date -u +'%F %T') UTC ==="
