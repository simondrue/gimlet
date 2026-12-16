#!/bin/sh
# Answers ssh's authentication prompts: with a dialog for a menu login (which sets
# GIMLET_LOGIN_ACCOUNT), by refusing for a silent login. A failed askpass alone can send an
# empty answer, so both stop ssh instead.
[ "${SSH_ASKPASS_REQUIRE:-}" = force ] || exit 1
if [ -z "${GIMLET_LOGIN_ACCOUNT:-}" ]; then
    echo 'gimlet: authentication needs input; use Log in to GenomeDK.' >&2
    kill -TERM "$PPID"
    exit 1
fi

text="$GIMLET_LOGIN_ACCOUNT

${1:-}"
# ssh asks for a yes/no or shows a message (e.g. to touch a security key) without wanting text.
case ${SSH_ASKPASS_PROMPT:-} in
    confirm) set -- Yes "" "$text" ;;
    none) set -- OK "" "$text" ;;
    *) set -- Submit "" "$text" Answer "" hidden ;;
esac
answer=$(osascript -l JavaScript "$(dirname "$0")/gimlet-form.js" "Log in to GenomeDK" 🔐 "$@")
case $? in
    0) printf '%s\n' "$answer"; exit 0 ;;
    2) kill -TERM "$PPID" ;;
    *) echo 'gimlet: could not display the authentication dialog.' >&2
       kill -HUP "$PPID" ;;
esac
exit 1
