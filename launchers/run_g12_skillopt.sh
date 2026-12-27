#!/usr/bin/env bash
# SkillOPT-Scaled on all six tasks with Gemma 4 12B (port 7477) in every role. No Luna calls.
# HiddenBench and the AgentsNet tasks start together, CalBench when HiddenBench has ended, Hanabi when two AgentsNet
# tasks have ended. Results go to outputs/skillopt_scaled_g12, events to run_g12_skillopt_history.log. Rerun to resume.
# The concurrency below suits one or more 80 GB cards. On two 48 GB cards use HB_MAX_WORKERS=32 AN_WORKERS=4
# CALBENCH_WORKERS=16 HANABI_WORKERS=32.
# --check validates the setup without a server.
set -euo pipefail
cd "$(dirname "$0")/.."
export COORD_DEFAULT=g12 FINAL_PASS=0 CT_HISTORY="${CT_HISTORY:-$PWD/run_g12_skillopt_history.log}"
export HB_MAX_WORKERS="${HB_MAX_WORKERS:-48}" AN_WORKERS="${AN_WORKERS:-8}"
export CALBENCH_WORKERS="${CALBENCH_WORKERS:-32}" HANABI_WORKERS="${HANABI_WORKERS:-48}"
# These would switch single stages or tasks away from the defaults above.
unset {AGENT,REFLECTOR,SELECTION,TRANSFER,FINAL}_MODEL SEARCH_TASKS SKILLOPT_TASKS SEARCH_OUT SKILLOPT_OUT
exec bash skillopt.sh "$@"
