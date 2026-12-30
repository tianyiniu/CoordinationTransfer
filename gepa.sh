#!/usr/bin/env bash
# GEPA on all six tasks for one model. The model writes its own skills. No Luna calls.
#   bash gepa.sh g12             # add --check to validate the setup offline
#   bash gepa.sh g12 --export    # copy the finished skills into final_skills/
# Model IDs, schedule and concurrency settings are those of baselines.sh. Rerun the same command to resume.
# Results go to outputs/gepa/<model>, with a table in RESULTS.md, events to gepa_history.log.
if [[ $# == 2 && $2 == --export ]]; then
    cd "$(dirname "$0")" || exit 1
    unset SEARCH_OUT
    COORD_DEFAULT="$1" exec python3 -B scripts/gepa.py export
fi
METHOD=gepa exec bash "$(dirname "$0")/baselines.sh" "$@"
