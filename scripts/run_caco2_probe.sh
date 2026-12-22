#!/usr/bin/env bash
# Train GINE on both Caco-2 endpoints, then score the matched-pair key.
#
# Prepares its own run directory, for the reason the HLM probe learned the hard
# way: run_all executes FROM the run directory and the loaders' paths are
# relative to the working directory, so a missing `data` symlink skips every
# cell; and mmp_recoverability.py reads its model config from
# `args.run / f"{args.run.name}.yaml"`, so a run directory that does not carry
# its own config cannot be scored at all. Neither is visible from the config
# file. A preflight asserts all three paths before any training starts.
#
# Idempotent: run_all skips completed cells by .done marker and the scoring
# step is a pure recomputation over the checkpoints.
set -u

REPO=/home/user/molsanity
RUN=/home/user/msruns/caco2_probe
LOG="$RUN/probe.log"

mkdir -p "$RUN"
exec >> "$LOG" 2>&1
echo "=== run_caco2_probe started $(date -u +'%F %T') UTC ==="

ln -sfn "$REPO/configs" "$RUN/configs"
ln -sfn "$REPO/data"    "$RUN/data"
cp -f "$REPO/configs/caco2_probe.yaml" "$RUN/caco2_probe.yaml"
for required in "$RUN/configs/caco2_probe.yaml" "$RUN/caco2_probe.yaml" \
                "$RUN/data/OpenADMET/expansion_data_train.csv"; do
  if [ ! -e "$required" ]; then
    echo "FATAL: $required is missing; not starting."
    exit 1
  fi
done
echo "run directory prepared"

cd "$RUN" || exit 1
echo "--- run_all caco2_probe.yaml at $(date -u +'%F %T') ---"
nice -n 10 python -m molsanity.run_all --config configs/caco2_probe.yaml
echo "--- run_all exited $? at $(date -u +'%F %T') ---"
echo "probe cells: $(find "$RUN/artifacts/audit" -name aggregate.json 2>/dev/null | wc -l) of 48"

# Parameters matched to the published check in results/MMP_RECOVERABILITY.md so
# the new rows sit alongside the four already there: GINE, 60 pairs per arm,
# ig_steps 50 from the run budget.
cd "$REPO" || exit 1
echo "--- mmp_recoverability both Caco-2 endpoints at $(date -u +'%F %T') ---"
nice -n 10 python scripts/mmp_recoverability.py \
  --run "$RUN" \
  --key "$REPO/results/mmp_key.json.gz" \
  --endpoint "Caco-2 Permeability Papp A>B" \
  --endpoint "Caco-2 Permeability Efflux" \
  --backbone GINE \
  --max-pairs 60 \
  --json "$REPO/results/mmp_recoverability_caco2.json"
echo "--- recoverability exited $? at $(date -u +'%F %T') ---"
echo "=== run_caco2_probe finished $(date -u +'%F %T') UTC ==="
