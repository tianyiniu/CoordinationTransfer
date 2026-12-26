#!/usr/bin/env bash
# SkillOpt-Scaled on all six tasks, with one local model as agent, reflector and test model.
#   bash skillopt.sh                      # Qwen3.5-9B on 7474
#   COORD_DEFAULT=g2 bash skillopt.sh     # Gemma 4 E2B on 7476
# Each task trains (with its dev gate), then tests the best skill and no skill on the same model.
# No Luna calls by default. FINAL_PASS=1 adds a paid Luna test on HiddenBench and matching, which needs OPENAI_API_KEY in
# .env, and MATCHING_FINAL=0 then leaves out the one for matching. Use the same settings with --report.
# Schedule: HiddenBench and the three AgentsNet tasks start together. CalBench starts when HiddenBench has ended (luna
# test included), Hanabi when two AgentsNet tasks have ended. A failed task counts as ended. With a SKILLOPT_TASKS subset,
# a task waits only for the selected ones.
# Writes to outputs/skillopt_scaled_<model>, with a table in RESULTS.md after each task. Rerun to resume.
# --check validates the setup offline. --report rebuilds the table. SKILLOPT_TASKS="calbench hanabi" picks a subset.
# COORD_DEFAULT picks any local registry model. *_MODEL and *_PORT override AGENT, REFLECTOR, SELECTION, TRANSFER and FINAL.
# HB_MAX_WORKERS (32), AN_WORKERS (8 per AgentsNet task), CALBENCH_WORKERS (32) and HANABI_WORKERS (48) set the concurrency.
# Events are appended to CT_HISTORY, by default <name of this script>_history.log in this directory.
# CT_PART=1 leaves out the completion line, for launchers that run more afterwards.
set -euo pipefail
cd "$(dirname "$0")"
export CT_HISTORY="${CT_HISTORY:-$PWD/$(basename "$0" .sh)_history.log}"
export PYTHONDONTWRITEBYTECODE=1
dir=scripts/skillopt_coord
export SKILLOPT_SCALED=1 COORD_DEFAULT="${COORD_DEFAULT:-q9}" HB_THINK=0
export HB_MAX_WORKERS="${HB_MAX_WORKERS:-32}" AN_WORKERS="${AN_WORKERS:-8}"
export CALBENCH_WORKERS="${CALBENCH_WORKERS:-32}" HANABI_WORKERS="${HANABI_WORKERS:-48}" MATCHING_FINAL="${MATCHING_FINAL:-1}"
export FINAL_PASS="${FINAL_PASS:-0}"
export SKILLOPT_OUT="${SKILLOPT_OUT:-outputs/skillopt_scaled_${COORD_DEFAULT}}"
export SKILLOPT_TASKS="${SKILLOPT_TASKS:-hiddenbench matching coloring vertex_cover calbench hanabi}"
unset OPENAI_API_BASE OPENAI_BASE_URL
# Preserve the paper configuration's sampling and reasoning.
unset OPTIMIZER_DEPLOYMENT TARGET_DEPLOYMENT
for var in ${!QWEN_CHAT_@} ${!OPTIMIZER_QWEN_CHAT_@} ${!TARGET_QWEN_CHAT_@}; do
    unset "$var"
done
export NO_PROXY="localhost,127.0.0.1" no_proxy="localhost,127.0.0.1"

for n in "$HB_MAX_WORKERS" "$AN_WORKERS" "$CALBENCH_WORKERS" "$HANABI_WORKERS"; do
    [[ $n =~ ^[1-9][0-9]*$ ]] || { echo "Worker counts must be positive integers" >&2; exit 2; }
done
[[ $MATCHING_FINAL == [01] && $FINAL_PASS == [01] ]] || { echo "MATCHING_FINAL and FINAL_PASS must be 0 or 1" >&2; exit 2; }
uses_luna() { [[ $FINAL_PASS == 1 && ( $1 == hiddenbench || ( $1 == matching && $MATCHING_FINAL == 1 ) ) ]]; }
read -r -a tasks <<< "$SKILLOPT_TASKS"
declare -A seen=()
final_args=()
for task in "${tasks[@]}"; do
    case $task in
        hiddenbench|matching|coloring|vertex_cover|calbench|hanabi) ;;
        *) echo "Unknown task: $task" >&2; exit 2 ;;
    esac
    [[ ! ${seen[$task]+set} ]] || { echo "Repeated task: $task" >&2; exit 2; }
    seen[$task]=1
    if uses_luna "$task"; then final_args=(--with-final); fi
done
((${#tasks[@]})) || { echo "SKILLOPT_TASKS is empty" >&2; exit 2; }
case "${1:-}" in
    --report) exec python3 -B "$dir/scaled.py" report ;;
    --check) mode=check ;;
    "") mode=preflight ;;
    *) echo "Usage: $0 [--check|--report]" >&2; exit 2 ;;
esac
python3 -B scripts/model_registry.py "${final_args[@]}"
for task in "${tasks[@]}"; do
    case $task in
        hiddenbench) python3 -B -c 'import sys; sys.path.insert(0,"scripts/hiddenbench"); import hb, hb_pipeline' ;;
        calbench|hanabi) python3 -B -c 'import sys; sys.path.insert(0,"scripts"); import game_rollouts; game_rollouts.load(sys.argv[1])' "$task" ;;
        *) python3 -W ignore -B -c 'import sys; sys.path.insert(0,"scripts"); import agentsnet_iterative as an; an.validate_graphs(an.read(an.OUT / "graphs.json"))' ;;
    esac
done
if [[ $mode == check ]]; then exec python3 -B "$dir/scaled.py" check; fi

logs="$SKILLOPT_OUT/logs"
mkdir -p "$logs"
for task in "${tasks[@]}"; do
    exec {fd}>"$SKILLOPT_OUT/$task.lock"
    flock -n "$fd" || { echo "A SkillOpt $task run is already active in $SKILLOPT_OUT" >&2; exit 1; }
done
python3 -B "$dir/scaled.py" preflight

say() { echo "[$(date '+%F %T')] $*"; }
stage() {
    local label="SkillOpt $COORD_DEFAULT $1 $2" log="$logs/$2_$1.log" rc=0
    shift 2
    say "start $label (log: $log)"
    python3 -B -u "$@" >>"$log" 2>&1 || rc=$?
    if ((rc)); then
        say "FAILED $label (exit $rc)"
        bash scripts/history.sh "$label FAILED" "Exit $rc. See $log"
        return "$rc"
    fi
    say "done $label"
    bash scripts/history.sh "$label done" "$(tail -n 2 "$log")"
}
# SkillOpt gates edits on dev during training. The trainer then tests the dev winner and the blank control on the test split.
chain() {
    if [[ -s "$SKILLOPT_OUT/$1/train/summary.json" ]]; then
        say "$1 training already completed. Reusing the saved test results."
    else
        stage "$1" train "$dir/train_coord.py" "$1" || return
    fi
    if uses_luna "$1"; then
        stage "$1" final "$dir/scaled.py" final "$1" || return
    fi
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
    say "$task ended (exit $rc)"
    case $task in
        hiddenbench) hb_left=0 ;;
        matching|coloring|vertex_cover) an_left=$((an_left - 1)); an_ended=$((an_ended + 1)) ;;
    esac
    if (( ${#task_of[@]} || ${#failed[@]} )); then
        python3 -B "$dir/scaled.py" report >"$logs/report.log" 2>&1 || say "The interim report failed. See $logs/report.log"
    fi
done
if ((${#failed[@]})); then
    bash scripts/history.sh "SkillOpt $COORD_DEFAULT finished with failures" "Failed: ${failed[*]}. Rerun the script to resume."
    echo "Failed: ${failed[*]}. Rerun to resume." >&2
    exit 1
fi
if ! python3 -B "$dir/scaled.py" report --require-complete >"$logs/report.log" 2>&1; then
    bash scripts/history.sh "SkillOpt $COORD_DEFAULT final report FAILED" "See $logs/report.log"
    echo "Final report validation failed. See $logs/report.log" >&2
    exit 1
fi
bash scripts/history.sh "SkillOpt $COORD_DEFAULT complete" "Done: ${tasks[*]}. Results in $SKILLOPT_OUT/RESULTS.md"
echo "Results saved to $SKILLOPT_OUT/RESULTS.md"
[[ ${CT_PART:-0} == 1 ]] || echo "——— ALL EXPERIMENTS COMPLETE ———" >> "$CT_HISTORY"
