#!/usr/bin/env bash
# All baselines on all six tasks for one model: no skill, generic advice, format note and zero-shot skill. No Luna calls.
#   bash baselines.sh g12            # add --check to validate the setup offline
# The model must be deployed (bash deploy.sh MODEL GPU_IDS). Its ID is a key in scripts/model_registry.py: q4, q9, q27,
# g2, g12, g31, oss20 or oss120. The staggered start is that of run.sh. Rerun the same command to resume.
# Results go to outputs/baselines/<model>, with a table in RESULTS.md, events to baselines_history.log.
# HB_MAX_WORKERS, AN_WORKERS, CALBENCH_WORKERS and HANABI_WORKERS replace the concurrency set below.
set -euo pipefail
cd "$(dirname "$0")"
method=${METHOD:-baselines}  # trace2skill.sh and gepa.sh set theirs, which use the same schedule
[[ $# -ge 1 && $# -le 2 && $1 != -* && ${2:---check} == --check ]] || { echo "Usage: bash $method.sh MODEL [--check]" >&2; exit 2; }
check=("${@:2}")
unset {AGENT,REFLECTOR,SELECTION,TRANSFER,FINAL}_{MODEL,PORT} SEARCH_TASKS SEARCH_OUT
COORD_DEFAULT=$(cd scripts && python3 -B -c '
from model_registry import resolve
import sys
try:
    model = resolve(sys.argv[1])
except ValueError as exc:
    sys.exit(str(exc))
if not model.local:
    sys.exit("This runs on local models only.")
print(model.key)' "$1")
case $COORD_DEFAULT in  # HiddenBench, graphs per AgentsNet task, CalBench, Hanabi
    q27) set -- 16 2 8 16 ;;
    g31) set -- 16 4 8 16 ;;
    q4) set -- 24 8 16 24 ;;
    g12) set -- 32 4 16 32 ;;
    oss20|oss120) set -- 32 8 16 24 ;;
    *) set -- 32 8 32 48 ;;
esac
export COORD_DEFAULT SEARCH_OUT="outputs/$method/$COORD_DEFAULT" CT_HISTORY="${CT_HISTORY:-$PWD/${method}_history.log}"
export HB_MAX_WORKERS="${HB_MAX_WORKERS:-$1}" AN_WORKERS="${AN_WORKERS:-$2}"
export CALBENCH_WORKERS="${CALBENCH_WORKERS:-$3}" HANABI_WORKERS="${HANABI_WORKERS:-$4}"
rc=0
bash run.sh "$method" "${check[@]}" || rc=$?
if [[ ${#check[@]} == 0 && -d $SEARCH_OUT ]]; then python3 -B "scripts/$method.py" report; fi
exit "$rc"
