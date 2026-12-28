#!/usr/bin/env bash
# Trace2Skill on all six tasks for one model. The model learns a skill from its own no-skill games. No Luna calls.
#   bash trace2skill.sh g12            # add --check to validate the setup offline
# Model IDs, schedule and concurrency settings are those of baselines.sh. Rerun the same command to resume: saved games
# and replies are reused, failed generations are retried and finished tasks are left as they are.
# If the server goes down, the task stops with an error instead of falling back to no skill.
# Results go to outputs/trace2skill/<model>, with a table in RESULTS.md, events to trace2skill_history.log.
METHOD=trace2skill exec bash "$(dirname "$0")/baselines.sh" "$@"
