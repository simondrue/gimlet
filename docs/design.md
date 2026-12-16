# gimlet — design

Status: agreed 2026-09-30. Background research: [research/01-problem-and-landscape.md](research/01-problem-and-landscape.md).

## Problem

On GenomeDK, VS Code Remote-SSH sessions must run on a compute node, not the login node. Today this means hand-run scripts to start a Slurm job and point ssh at its node, and jobs that are forgotten keep running.

gimlet is a macOS menu bar tool that starts, shows and stops these jobs, and lets any VS Code window attach to any of them.

## Form

- A **SwiftBar plugin** written in shell, so users can read and change it.
- Launches at login: `install.sh` adds SwiftBar to macOS Login Items (SwiftBar's own setting can't be set from a script).
- Installed with `install.sh` (installs SwiftBar via brew, writes a small plugin file that runs `gimlet menu`, asks for username and account). A README documents the manual steps.
- Not chosen: a native Swift app (it could wrap the same scripts later), Python/rumps, xbar (both unmaintained).

## Menu bar icon

A pill with a mount/connection status icon and filled grey play/hourglass symbols for running/waiting job counts (drawn by `gimlet-pill.js`). Zero counts and their symbols are hidden. Subtle separators divide the status icon and each visible job group. With no counts, the outline is circular. Light/dark variants keep the same grey symbols and use dark/light numbers.

| Icon | Meaning |
|---|---|
| grey dot | GenomeDK mounted and responding |
| open amber ring | GenomeDK unmounted |
| three grey dots | just logged in, loading jobs |
| amber padlock | logged out (needs a 2FA login) |
| red triangle | something is wrong: GenomeDK not answering, or dead mount could not be reset |

Grey means nothing to do, amber means log in or mount, red means something is wrong.

Mount recovery runs before the normal pill is drawn; the pill and menu reuse that checked state. Logged out and GenomeDK not answering show no counts; details remain in the menu. Job counts do not affect the status icon.

## Menu

```
gimlet-1 · 🍸 Sipping…
   ├ Open VS Code
   ├ Stop job
   ├ ───
   └ Preset: single       (small grey details: Cores, Mem, Node, Time left, Job ID)
gimlet-2 · ⏳ Waiting
   ├ Cancel
   ├ ───
   └ Preset: pitcher      (small grey details: Cores, Mem, Waiting: <reason>, Job ID)
───
Stop all jobs? ▸  Yes, stop N jobs   (whenever there are jobs; the submenu is the confirmation)
───
Start new job ▸  single / double / pitcher / shot / Custom order…   (greyed out while a job is waiting)
───
Mount GenomeDK            (logged in and not mounted; greyed "(needs sshfs)" without sshfs)
Unmount GenomeDK          (when mounted, even logged out)
───
Settings…
Refresh
Update gimlet             (when the git remote has new commits; else "gimlet is up to date", click to check now)
Log in to GenomeDK        (only when the connection is down)
```

- Job lines, by Slurm state:

  | Line | Slurm states | Actions |
  |---|---|---|
  | ⏳ Waiting | PENDING, REQUEUED, REQUEUE_HOLD, REQUEUE_FED, RESV_DEL_HOLD, SPECIAL_EXIT, CONFIGURING, RUNNING before the job's first status note; also gimlet's start in progress, which has no job to cancel yet | Cancel |
  | 🍸 Sipping… | RUNNING or RESIZING, VS Code connected | Open VS Code, Stop job |
  | 💤 Unused tab (Nm) | RUNNING or RESIZING, nothing connected | Open VS Code, Stop job |
  | ⏸ Paused | SUSPENDED, STOPPED | Cancel |
  | 🧾 Closing tab… (grey) | any other state (COMPLETING, ...), or gimlet's stop in progress | none |

  Waiting counts beside the hourglass in the icon; Closing tab is not counted.
- **Stop job** asks for confirmation only if a VS Code window is connected.
- **Open VS Code** runs `code --new-window --remote ssh-remote+gimlet-N`: an empty window on the node, where File → Open Folder browses GenomeDK. (Favourite and recent folder lists were dropped: browsing is easier than remembering paths, and VS Code's own recent list covers reopening.)

## Settings

| Setting | Default |
|---|---|
| GenomeDK username | — (asked at install) |
| Slurm account | — (asked at install; e.g. `MomaDiagnosticsHg38`) |
| Partition | none |
| Presets | single 2 CPU / 8G, double 4 / 16G, pitcher 8 / 32G, shot 4 / 32G / 1 GPU (`gpu-short`, 2h) |
| Time limit | `12:00:00` (all presets) |
| Idle minutes before auto-stop | 60 |

Settings live in a plain config file (`~/.config/gimlet/settings`). **Settings…** opens a form for everything except presets and partition, which are edited in the file (the form has a button that opens it).

## Jobs

- Submitted with `sbatch`. The job name is its slot, `gimlet-1`, `gimlet-2`, … (the lowest free one), and the preset goes in the job comment. The app lists and manages **only** jobs named `gimlet-N`. Old `tunnel` jobs are ignored.
- Slot names are reused, so VS Code's recent list keeps working.
- New jobs pass `--exclude=<nodes of existing gimlet jobs>`. Two jobs on one node would make idle detection unreliable. A waiting job has no node yet, so no new job starts while one is waiting.
- **A job ends when**:
  1. it is stopped from the menu,
  2. it hits its time limit, or
  3. **idle**: no ssh connection from the user to its node for *idle minutes*. A watchdog loop inside the job script checks this and exits. Losing the connection (e.g. the Mac sleeping) counts as idle.
- Work left running on the node (including tmux) dies with the job. Long runs belong in `sbatch`.
- GenomeDK allows ssh to a node only while the user has a job there, so the VS Code server is cleaned up when the job ends.

## Notifications

- When a job is running and has written its first status note, the same moment the pill counts it as running.
- About 15 min before a job's time limit.

## SSH

- gimlet owns one file (`~/.config/gimlet/ssh_config`), pulled in by an `Include` line in `~/.ssh/config`. The user's own config is otherwise untouched.
- That file holds a `Host gimlet-*` entry. A small helper (a ProxyCommand) looks up the slot's node through `squeue` when you connect and **refuses** if that slot has no running job.
- VS Code's host list skips wildcard entries, so each menu refresh also writes an empty `Host gimlet-N` line per running job. The file is only rewritten when that list or the settings change.
- One shared login connection (ControlMaster/ControlPersist) through the login node is used by the plugin's status checks and by all VS Code windows.
- If the shared connection dies, the next connection check tries one silent login (5-second connection timeout). If it fails, the icon turns red, and **Log in to GenomeDK** uses a native AppKit askpass dialog for 2FA or key passphrases. Cancel stops SSH without submitting an empty answer. Explicit menu logins are serialized; `gimlet login` keeps terminal prompts. Status checks never prompt. Recovery successes and failures, including SSH errors, are timestamped in `~/.config/gimlet/connection.log`.

## Mount

- A new mount requires an existing shared SSH login. If sshfs fails, gimlet checks that login again and retries once; it does not attempt a login to start or retry the mount.
- **Mount GenomeDK** runs sshfs for `/home/<username>` at `~/GenomeDK` through the shared login connection (no 2FA; `BatchMode` so `reconnect` fails instead of prompting), without opening Finder. Options: `idmap=none`, own uid/gid, `local`, `volname=GenomeDK`, `umask=002`, `follow_symlinks`, `reconnect`, `cache=no`.
- **Unmount GenomeDK** runs `diskutil umount force`. Shown whenever mounted, since a mount left from a dead connection hangs.
- Mount state is read from `mount` on each refresh, then a directory read checks responsiveness with a 5-second timeout. If unresponsive, gimlet tries a silent login to let SSHFS reconnect, then repeats the timed check. Failed recovery force-unmounts the mount and sends a notification; no further recovery runs until the user mounts again. If unmounting fails, the notification includes the error, and the menu keeps a warning and **Unmount GenomeDK** available. **Mount GenomeDK** uses the same recovery/reset check. sshfs/macFUSE are not installed by `install.sh` (macFUSE needs approval in System Settings).

## Ruled out

- `code tunnel`: routes traffic through Microsoft servers, needs a GitHub/Microsoft login and internet on the node.
- Reading VS Code's internal recent-folders store: internal format, may break.
- Tracking VS Code windows on the Mac: idle is detected on the node instead.

## Implementation choices

- Watchdog: counts user-owned `sshd: user@…` / `sshd-session: user@…` processes on the node once a minute, and writes `connected` / `idle N` to `~/.gimlet/<jobid>` on GenomeDK (only when it changes; the file is removed when the job ends). The menu reads these files in the same ssh call as `squeue` and removes any left by jobs that are gone. Status needs no Slurm calls. Job output goes to `/dev/null`.
- The menu refreshes every 2 minutes (plugin file `gimlet.2m.sh`). Waiting for a new job to start asks Slurm nothing: `gimlet start` creates the job's status file empty right after `sbatch`, and a background ssh command reads it every 5 s (for up to an hour) until the job's first write, then redraws the menu. The file must exist beforehand: the login node sees a new file on the shared home up to ~45 s late, but a write into an existing file within a second when it is reopened (measured). No refresh on open (`swiftbar.refreshOnOpen`): SwiftBar waits for the plugin before showing the menu.
- Starting a job shows `gimlet-N · ⏳ Waiting` (the slot it will get: the lowest free one in the last job list) within a second: `gimlet start` writes a local note and redraws, and that redraw reuses the last job list instead of asking GenomeDK. The line stays until the job runs (wait_start redraws) or the next refresh; only a failed start redraws at once. Menu items that run start or stop don't also carry `refresh=true`, since those commands redraw by themselves.
- Notifications go through SwiftBar's `swiftbar://notify` URL, so they show SwiftBar's icon (`osascript display notification` shows Script Editor's). SwiftBar needs notification permission in System Settings.
- Connection checks first test the shared connection (`ssh -O check`), then try one noninteractive login if it is missing. The menu's normal 2-minute refresh provides later attempts; VS Code's proxy uses the same check. Reconnect uses `ssh -n` so it cannot consume proxied SSH traffic, and writes no output to that traffic.
