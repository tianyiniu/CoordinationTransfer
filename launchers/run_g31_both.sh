#!/usr/bin/env bash
# Our skill search and then SkillOPT-Scaled, each on all six tasks with Gemma 4 31B (port 7478) in every role. No Luna calls.
# SkillOPT starts only after every search task has ended, and each uses its own staggered start. If a search task fails,
# the others still finish and SkillOPT still runs. Rerun to resume: finished work is skipped, failed tasks are retried.
# Results go to outputs/search/g31 and outputs/skillopt_scaled_g31, events to run_g31_both_history.log.
# --check validates both setups without a server. Concurrency settings are those of the two launchers called here.
set -euo pipefail
cd "$(dirname "$0")"
export CT_HISTORY="${PWD%/*}/run_g31_both_history.log" CT_PART=1
case "${1:-}" in
    ""|--check) ;;
    *) echo "Usage: $0 [--check]" >&2; exit 2 ;;
esac
bash run_g31_search.sh --check
bash run_g31_skillopt.sh --check  # so that a setup problem shows up now, not after the search
if [[ ${1:-} == --check ]]; then exit 0; fi

failed=()
for part in search skillopt; do
    echo "[$(date '+%F %T')] ===== g31 $part ====="
    bash ../scripts/history.sh "g31 $part" "started"
    rc=0
    bash "run_g31_$part.sh" || rc=$?
    if ((rc > 128)); then exit "$rc"; fi  # stopped by a signal
    if ((rc)); then failed+=("$part"); fi
done
if ((${#failed[@]})); then
    bash ../scripts/history.sh "g31 finished with failures" "Incomplete: ${failed[*]}. Rerun the script to resume."
    echo "Incomplete: ${failed[*]}. Rerun to resume." >&2
    exit 1
fi
echo "——— ALL EXPERIMENTS COMPLETE ———" >> "$CT_HISTORY"
