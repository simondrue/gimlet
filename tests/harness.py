"""Runs the real gimlet script in a temporary HOME, with every outside command faked on PATH."""

import base64
import os
from pathlib import Path
import subprocess
import tempfile
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent.parent

SETTINGS = """USERNAME=test-user
ACCOUNT=test-account
PARTITION=
LOGIN_HOST=login.example
IDENTITY_FILE=~/.ssh/id_ed25519
TIME=12:00:00
IDLE_MINUTES=60
PRESETS="single:2:8G shot:4:32G:1"
"""

# $FAKE/connected exists while the shared login is up. Commands for the login node run
# locally with $FAKE/remote as their home, so squeue and the others are faked too.
FAKES = {
    "ssh": r'''
echo "ssh $*" >> "$FAKE/calls"
check="" forward="" batch=no
while [ $# -gt 0 ]; do
    case $1 in
        -n) exec < /dev/null; shift ;;
        -O) check=yes; shift 2 ;;
        -W) forward=yes; shift 2 ;;
        -o) [ "$2" = BatchMode=yes ] && batch=yes; shift 2 ;;
        -F) shift 2 ;;
        *) break ;;
    esac
done
shift
[ -z "$check" ] || { [ -f "$FAKE/connected" ]; exit; }
if [ -n "$forward" ]; then
    # The silent login must not leak its askpass settings into the proxied connection.
    [ "$SSH_ASKPASS $SSH_ASKPASS_REQUIRE" = "/usr/bin/true never" ] || exit 99
    exec cat
fi
if [ "$*" != true ]; then
    [ -f "$FAKE/connected" ] || { echo 'not connected' >&2; exit 255; }
    HOME="$FAKE/remote" exec bash -c "$*"
fi
# The server requires keyboard-interactive even when it has no prompts.
[ "$batch" = no ] || { echo 'Permission denied (keyboard-interactive).' >&2; exit 255; }
case $FAKE_AUTH in
    silent) ;;
    slow) touch "$FAKE/connected"; sleep 2 ;;
    prompt)
        for prompt in 'Key passphrase:' 'Verification code:'; do
            # OpenSSH can send an empty answer even when askpass fails.
            answer=$("$SSH_ASKPASS" "$prompt")
            [ "$answer" = ' 012345 ' ] || { echo 'unsafe: SSH continued after an authentication prompt'; exit 98; }
        done ;;
    *) echo "$FAKE_AUTH" >&2; exit 255 ;;
esac
cat > /dev/null
touch "$FAKE/connected"
echo 'login banner'
''',
    # The queue file has fetch's columns; this applies -n, -t and -o like the real one.
    "squeue": r'''[ "$FAKE_SQUEUE" = yes ] || exit 1
name="" states="" format=""
while [ $# -gt 0 ]; do
    case $1 in
        -n) name=$2; shift 2 ;;
        -t) states=$2; shift 2 ;;
        -o) format=$2; shift 2 ;;
        -u) shift 2 ;;
        *) shift ;;
    esac
done
awk -F'|' -v name="$name" -v states="$states" -v format="$format" '
    (name == "" || $2 == name) && (states == "" || index("," states ",", "," $3 ",")) {
        n = split(format, want, "|"); out = ""
        for (i = 1; i <= n; i++) out = out (i > 1 ? "|" : "") $index("ijTNLkruCm", substr(want[i], 2))
        print out
    }' "$FAKE/queue"
''',
    # The job runs at once, so gimlet's wait for its first note ends.
    "sbatch": r'''echo "sbatch $*" >> "$FAKE/calls"
cat > /dev/null
echo 'idle 0' > ~/.gimlet/500
echo 500
''',
    "scancel": 'echo "scancel $*" >> "$FAKE/calls"\n',
    "mount": r'''[ -f "$FAKE/mounted" ] || exit 0
printf 'test-user@login.example:/home/test-user on %s (macfuse, local)\n' "$HOME/GenomeDK"
''',
    "ls": r'''echo probe >> "$FAKE/calls"
case $FAKE_HEALTH in
    healthy) exec /bin/ls "$@" ;;
    recovers) [ -f "$FAKE/connected" ] && exec /bin/ls "$@"; exit 1 ;;
    error) echo 'Input/output error' >&2; exit 1 ;;
    hung) exec sleep 30 ;;
esac
''',
    "sshfs": r'''echo sshfs >> "$FAKE/calls"
case $FAKE_SSHFS in
    ok) touch "$FAKE/mounted"; exit 0 ;;
    retry) [ ! -f "$FAKE/attempted" ] || { touch "$FAKE/mounted"; exit 0; } ;;
    drops) rm "$FAKE/connected" ;;
esac
touch "$FAKE/attempted"
echo 'mount failed' >&2
exit 1
''',
    "diskutil": r'''echo "diskutil $*" >> "$FAKE/calls"
[ "$FAKE_UNMOUNT" = yes ] || { echo 'Device busy' >&2; exit 1; }
rm -f "$FAKE/mounted"
''',
    "open": 'echo "open $*" >> "$FAKE/calls"\n',
    # Pill images hold their counts and colour as text. Anything else is a dialog.
    "osascript": r'''case "$*" in
    *gimlet-pill.js*) printf '%s %s %s' "$4" "$5" "$6" > "$8"; exit ;;
esac
echo "dialog $(tr '\n' ' ' <<< "$*")" >> "$FAKE/calls"
[ "$FAKE_DIALOG" != 0 ] || printf ' 012345 \n'
exit "$FAKE_DIALOG"
''',
    "git": 'echo "git $*" >> "$FAKE/calls"\n',
}


class Gimlet:
    """One temporary HOME. Each run starts with a fresh cluster and mount, and clears the call log."""

    def __init__(self):
        self._directory = tempfile.TemporaryDirectory(prefix="gimlet-test-")
        root = Path(self._directory.name)
        self.home = root / "Home with spaces"
        self.conf = self.home / ".config" / "gimlet"
        self.mountpoint = self.home / "GenomeDK"
        self.fake = root / "fake"
        for path in (self.conf, self.mountpoint, self.fake / "bin", self.fake / "remote" / ".gimlet"):
            path.mkdir(parents=True)
        (self.conf / "settings").write_text(SETTINGS)
        os.utime(self.conf / "settings", (1e9, 1e9))  # older than any mark gimlet makes
        for name, script in FAKES.items():
            executable = self.fake / "bin" / name
            executable.write_text("#!/bin/bash\n" + script)
            executable.chmod(0o700)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self._directory.cleanup()

    def run(self, *args, connected=True, auth="Permission denied", jobs=(), squeue="yes", mounted=False,
            health="healthy", sshfs="ok", unmount="yes", dialog=0, stdin="", keep_refusal=False):
        """auth: silent, slow (connected before ssh returns), prompt, or the error ssh fails with.
        jobs: (id, name, state, node, reason, status note) each.
        keep_refusal: remember a login GenomeDK refused in an earlier run."""
        if not keep_refusal:
            (self.conf / "login-needed").unlink(missing_ok=True)
        (self.fake / "calls").write_text("")
        (self.fake / "attempted").unlink(missing_ok=True)
        for name, present in (("connected", connected), ("mounted", mounted)):
            if present:
                (self.fake / name).touch()
            else:
                (self.fake / name).unlink(missing_ok=True)
        notes = self.fake / "remote" / ".gimlet"
        for note in notes.iterdir():
            note.unlink()
        queue = ""
        for id, name, state, node, reason, status in jobs:
            queue += f"{id}|{name}|{state}|{node}|1:00:00|single|{reason}|test-user|2|8G\n"
            (notes / str(id)).write_text(status)
        (self.fake / "queue").write_text(queue)
        env = dict(os.environ, HOME=str(self.home), FAKE=str(self.fake),
                   PATH=str(self.fake / "bin") + os.pathsep + os.environ["PATH"],
                   SSH_ASKPASS="/usr/bin/true", SSH_ASKPASS_REQUIRE="never",
                   FAKE_AUTH=auth, FAKE_SQUEUE=squeue, FAKE_HEALTH=health, FAKE_SSHFS=sshfs,
                   FAKE_UNMOUNT=unmount, FAKE_DIALOG=str(dialog))
        env.pop("GIMLET_LOCKED", None)
        return subprocess.run([str(HERE / "gimlet"), *args], input=stdin, text=True,
                              capture_output=True, env=env, timeout=20)

    def calls(self, *kinds):
        """The last run's outside calls in order, optionally only some kinds (ssh, refresh, notify, ...)."""
        calls = []
        for line in (self.fake / "calls").read_text().splitlines():
            if "swiftbar://refreshplugin" in line:
                line = "refresh"
            elif "swiftbar://notify" in line:
                query = parse_qs(urlparse(line.split()[-1]).query)
                line = f"notify {query['subtitle'][0]}: {query['body'][0]}"
            if not kinds or line.split()[0] in kinds:
                calls.append(line)
        return calls


def pill(menu):
    """The pill on a menu's first line, as "running waiting status"."""
    image = menu.splitlines()[0].removeprefix("| image=").split(",")[0]
    return base64.b64decode(image).decode()
