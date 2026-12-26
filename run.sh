#!/usr/bin/env bash
# One chain of stages per task. Rerun the same command to resume.
# HiddenBench and the AgentsNet tasks start together. CalBench starts when HiddenBench has ended (Luna test included),
# Hanabi when two AgentsNet tasks have ended. A failed task counts as ended. A task waits only for selected ones.
# Events are appended to CT_HISTORY, by default <name of this script>_history.log in this directory.
set -euo pipefail
cd "$(dirname "$0")"
export CT_HISTORY="${CT_HISTORY:-$PWD/$(basename "$0" .sh)_history.log}"
case ${1:-} in
    search|zero-shot) export CT_METHOD=$1; shift ;;
    *) echo "Usage: bash run.sh {search|zero-shot} [--check]" >&2; exit 2 ;;
esac
export COORD_DEFAULT="${COORD_DEFAULT:-q9}"
export SEARCH_OUT="${SEARCH_OUT:-outputs/$CT_METHOD/$COORD_DEFAULT}"
py=.venv/bin/python
[[ -x $py ]] || { echo "Run setup.sh first." >&2; exit 1; }
export HB_MAX_WORKERS="${HB_MAX_WORKERS:-48}" AN_WORKERS="${AN_WORKERS:-16}"
export HB_THINK=0
unset SKILLOPT_SCALED OPENAI_BASE_URL OPENAI_API_BASE
export NO_PROXY=localhost,127.0.0.1 no_proxy=localhost,127.0.0.1
for n in "$HB_MAX_WORKERS" "$AN_WORKERS"; do
    [[ $n =~ ^[1-9][0-9]*$ ]] || { echo 'Worker limits must be positive integers.' >&2; exit 2; }
done
case "${1:-}" in
    --check) mode=--check ;;
    "") mode=--preflight ;;
    *) echo "Usage: $0 [--check]" >&2; exit 2 ;;
esac
read -r -a tasks <<< "${SEARCH_TASKS:-hiddenbench matching coloring vertex_cover calbench hanabi}"
((${#tasks[@]})) || { echo 'SEARCH_TASKS is empty.' >&2; exit 2; }
final_args=()
declare -A seen=() with_final=()
for task in "${tasks[@]}"; do
    [[ ! ${seen[$task]+set} ]] || { echo "Repeated task: $task" >&2; exit 2; }
    seen[$task]=1
    case $task in
        hiddenbench|matching) with_final[$task]=1 ;;
        calbench|hanabi)
            case ${GAME_FINAL:-0} in
                1) with_final[$task]=1 ;;
                0) ;;
                *) echo 'GAME_FINAL must be 0 or 1.' >&2; exit 2 ;;
            esac ;;
        coloring|vertex_cover) ;;
        *) echo "Unknown task: $task" >&2; exit 2 ;;
    esac
    case ${FINAL_PASS:-default} in
        default) ;;
        0) unset 'with_final[$task]' ;;
        1) with_final[$task]=1 ;;
        *) echo 'FINAL_PASS must be 0 or 1.' >&2; exit 2 ;;
    esac
    if [[ ${with_final[$task]+set} ]]; then final_args=(--with-final); fi
done
driver() {
    "$py" -Bu scripts/coord_pipeline.py "$1" "$2"
}
"$py" -B scripts/model_registry.py "$mode" "${final_args[@]}"
for task in "${tasks[@]}"; do driver check "$task"; done
if [[ $mode == --check ]]; then exit 0; fi

mkdir -p "$SEARCH_OUT/logs"
for task in "${tasks[@]}"; do
    exec {fd}>"$SEARCH_OUT/$task.lock"
    flock -n "$fd" || { echo "A $task run is already active in $SEARCH_OUT" >&2; exit 1; }
done
stage() {
    local label="$CT_METHOD ${AGENT_MODEL:-$COORD_DEFAULT} $2 $1" log="$SEARCH_OUT/logs/$2_$1.log" rc=0
    if [[ $CT_METHOD == zero-shot && $1 == discover ]]; then label="zero-shot $2 write"; fi
    if [[ $1 == final ]]; then label+=" ${FINAL_MODEL:-luna} transfer"; fi
    echo "[$(date '+%F %T')] start $label (log: $log)"
    driver "$1" "$2" >>"$log" 2>&1 || rc=$?
    if ((rc)); then
        echo "[$(date '+%F %T')] FAILED $label (exit $rc)"
        bash scripts/history.sh "$label FAILED" "Exit $rc. See $log"
        return "$rc"
    fi
    echo "[$(date '+%F %T')] done $label: $(tail -n 1 "$log")"
    bash scripts/history.sh "$label done" "$(tail -n 1 "$log")"
}
chain() {
    local task=$1
    stage discover "$task" || return
    if [[ $CT_METHOD == search ]]; then stage select "$task" || return; fi
    stage transfer "$task" || return
    if [[ ${with_final[$task]+set} ]]; then stage final "$task" || return; fi
}
declare -A waiting=() task_of=()
failed=() hb_left=0 an_left=0 an_ended=0
start() {
    chain "$1" &
    task_of[$!]=$1
    unset "waiting[$1]"
}
for task in "${tasks[@]}"; do
    case $task in
        hiddenbench) hb_left=1; start "$task" ;;
        matching|coloring|vertex_cover) an_left=$((an_left + 1)); start "$task" ;;
        *) waiting[$task]=1 ;;
    esac
done
while :; do
    if [[ ${waiting[calbench]+set} ]] && ((hb_left == 0)); then start calbench; fi
    if [[ ${waiting[hanabi]+set} ]] && ((an_ended >= 2 || an_left == 0)); then start hanabi; fi
    ((${#task_of[@]})) || break
    rc=0
    wait -n -p pid "${!task_of[@]}" || rc=$?
    task=${task_of[$pid]}
    unset "task_of[$pid]"
    if ((rc)); then failed+=("$task"); fi
    echo "[$(date '+%F %T')] $task ended (exit $rc)"
    case $task in
        hiddenbench) hb_left=0 ;;
        matching|coloring|vertex_cover) an_left=$((an_left - 1)); an_ended=$((an_ended + 1)) ;;
    esac
done
if ((${#failed[@]})); then
    bash scripts/history.sh "${AGENT_MODEL:-$COORD_DEFAULT} $CT_METHOD finished with failures" "Failed: ${failed[*]}. Rerun the script to resume."
    echo "Failed chains: ${failed[*]}" >&2
    exit 1
fi
bash scripts/history.sh "${AGENT_MODEL:-$COORD_DEFAULT} $CT_METHOD complete (${tasks[*]})" "Done: ${tasks[*]}. Results in $SEARCH_OUT"
echo "Test scores saved in $SEARCH_OUT/<task>/test.json"
if ((${#final_args[@]})); then
    echo "Final transfer scores saved in $SEARCH_OUT/<task>/final/test.json"
fi
echo "——— ALL EXPERIMENTS COMPLETE ———" >> "$CT_HISTORY"
