#!/usr/bin/env bash
# Append one event to the launcher's history file, $CT_HISTORY. Usage: history.sh TITLE MESSAGE
exec 9>>"${CT_HISTORY:?}"
flock 9  # tasks run at the same time
printf '[%s] %s: %s\n' "$(date '+%F %T')" "$1" "$(tr '\n' ' ' <<< "$2" | sed 's/ *$//')" >&9
