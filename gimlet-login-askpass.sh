#!/bin/sh
# Only explicit menu login uses this helper; recovery must never open a dialog.
HERE="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)"
answer=$(osascript -l JavaScript "$HERE/gimlet-login.js" "${GIMLET_LOGIN_ACCOUNT:-GenomeDK}" "${1:-}" "${SSH_ASKPASS_PROMPT:-}")
rc=$?
if [ "$rc" = 0 ]; then
    printf '%s\n' "$answer"
    exit 0
fi
# A failed askpass alone can send an empty answer. Stop SSH instead.
if [ "$rc" = 2 ]; then
    kill -TERM "$PPID"
else
    echo 'gimlet: could not display the authentication dialog.' >&2
    kill -HUP "$PPID"
fi
exit 1
