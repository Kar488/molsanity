#!/usr/bin/env bash
# Wait for the matched-pair run to finish, then run the HLM CLint probe.
#
# Why chained rather than launched now: this box has four cores, and two heavy
# jobs measurably stall each other (the cause of an earlier 6-12x slowdown).
# The probe therefore waits rather than competing.
#
# Why the probe runs BEFORE scripts/mmp_shift_test.py and not after: the probe
# decides whether HLM CLint may enter a future arm, and that decision is only
# demonstrably blind to the matched-pair coefficient if it is taken before the
# coefficient exists. mmp_shift_test.py is what computes that coefficient.
#
# Idempotent and safe to re-launch after a container restart: run_all skips
# completed cells by .done marker, and the recoverability step is a pure
# recomputation over committed checkpoints.
#
# The run directory is prepared HERE rather than by hand. The first launch of
# this script failed in five seconds because the directory had been set up
# interactively with only a `configs` symlink, and two dependencies that the
# matched-pair directory happened to have were simply absent:
#
#   * `data` -> the repository's data/, without which every dataset resolves
#     against the run directory and all 24 cells SKIP on a missing CSV. The
#     loader's paths are relative to the working directory, and run_all runs
#     from the run directory, not the repository.
#   * `<dirname>.yaml` inside the run directory, because mmp_recoverability.py
#     reads its model config from `args.run / f"{args.run.name}.yaml"` -- the
#     run directory is self-describing by design, so a run directory without
#     its own config cannot be scored at all.
#
# Neither is discoverable from the config file or from a dry run; both are
# conventions of the run-directory layout. Encoding them in the script is the
# difference between a procedure and a thing that worked once on one machine.
set -u

REPO=/home/user/molsanity
PROBE=/home/user/msruns/hlm_probe
LOG="$PROBE/chain.log"

mkdir -p "$PROBE"
exec >> "$LOG" 2>&1
echo "=== chain_hlm_probe started $(date -u +'%F %T') UTC ==="

# 1. Wait for the matched-pair run, however it ends. pgrep by config name so a
#    restarted run under a new PID is still waited for.
while pgrep -f "molsanity.run_all --config configs/mmp_shift.yaml" > /dev/null; do
  sleep 120
done
echo "matched-pair run no longer present at $(date -u +'%F %T')"

CELLS=$(find /home/user/msruns/mmp_shift/artifacts/audit -name aggregate.json 2>/dev/null | wc -l)
echo "matched-pair cells on disk: $CELLS of 240"
if [ "$CELLS" -lt 240 ]; then
  echo "WARNING: the matched-pair run did not reach 240 cells. Proceeding with"
  echo "the probe anyway -- it is independent of that run -- but the matched-pair"
  echo "arm needs relaunching. Hard Rule: one blocker must not halt the rest."
fi

# 2. Prepare the run directory. Both links are idempotent; `ln -sfn` replaces a
#    stale link rather than nesting one inside the directory it points at.
ln -sfn "$REPO/configs" "$PROBE/configs"
ln -sfn "$REPO/data"    "$PROBE/data"
cp -f "$REPO/configs/hlm_probe.yaml" "$PROBE/hlm_probe.yaml"

#    Fail loudly rather than burning an hour of training to discover at the
#    scoring step that the config is not where the scorer looks for it.
for required in "$PROBE/configs/hlm_probe.yaml" "$PROBE/hlm_probe.yaml" \
                "$PROBE/data/OpenADMET/expansion_data_train.csv"; do
  if [ ! -e "$required" ]; then
    echo "FATAL: $required is missing; the probe cannot run. Not starting."
    exit 1
  fi
done
echo "run directory prepared: configs, data, hlm_probe.yaml all present"

# 3. Train GINE on HLM CLint, both splits, three seeds.
cd "$PROBE" || exit 1
echo "--- run_all hlm_probe.yaml at $(date -u +'%F %T') ---"
nice -n 10 python -m molsanity.run_all --config configs/hlm_probe.yaml
echo "--- run_all exited $? at $(date -u +'%F %T') ---"

PROBE_CELLS=$(find "$PROBE/artifacts/audit" -name aggregate.json 2>/dev/null | wc -l)
echo "probe cells: $PROBE_CELLS of 24"

# 4. Score the matched-pair key against those checkpoints. Parameters matched
#    to the published check in results/MMP_RECOVERABILITY.md so the new row is
#    comparable to the three already there: GINE, 60 pairs per arm, ig_steps 50
#    from the run budget.
echo "--- mmp_recoverability HLM CLint at $(date -u +'%F %T') ---"
cd "$REPO" || exit 1
nice -n 10 python scripts/mmp_recoverability.py \
  --run "$PROBE" \
  --key "$REPO/results/mmp_key.json.gz" \
  --endpoint "HLM CLint" \
  --backbone GINE \
  --max-pairs 60 \
  --json "$REPO/results/mmp_recoverability_hlm.json"
echo "--- recoverability exited $? at $(date -u +'%F %T') ---"
echo "=== chain_hlm_probe finished $(date -u +'%F %T') UTC ==="
