"""Run with python3 tests/test_mount.py; no real mounts or cluster connections are used."""

import time

from harness import Gimlet, pill


with Gimlet() as gimlet:
    unmount = f"diskutil umount force {gimlet.mountpoint}"

    def menu(**options):
        result = gimlet.run("menu", **options)
        assert result.returncode == 0 and not result.stderr, result
        return result.stdout

    def offers(output):
        return [action for action in ("mount", "unmount") if f"param1={action} " in output]

    # The status icon, the offered action and the recovery steps, for each mount health.
    for options, status, action, steps in (
        (dict(mounted=False, health="error"), "unmounted", "mount", []),
        (dict(mounted=True), "mounted", "unmount", ["probe"]),
        (dict(mounted=True, health="error"), "unmounted", "mount", ["probe", "probe", unmount]),
        (dict(mounted=True, health="error", unmount="no"), "offline", "unmount", ["probe", "probe", unmount]),
    ):
        output = menu(**options)
        assert pill(output) == "0 0 " + status, (options, pill(output))
        assert offers(output) == [action], output
        assert ("not responding" in output) == (status == "offline"), output
        assert gimlet.calls("probe", "diskutil") == steps, gimlet.calls()
        assert not gimlet.calls("sshfs", "open")
        notes = gimlet.calls("notify")
        assert len(notes) == (unmount in steps), notes
        if status == "offline":
            assert "Could not reset" in notes[0] and "Device busy" in notes[0], notes
        elif notes:
            assert "was unmounted" in notes[0], notes

    # Logged out: Unmount stays, Mount is not offered, and a dead mount is still reset.
    for options, action in ((dict(mounted=True), ["unmount"]), (dict(mounted=True, health="error"), []),
                            (dict(mounted=False), [])):
        output = menu(connected=False, **options)
        assert pill(output) == "0 0 login" and offers(output) == action, output
        assert len(gimlet.calls("notify")) == (options.get("health") == "error")

    started = time.monotonic()
    output = menu(mounted=True, health="hung")
    assert 9 <= time.monotonic() - started < 13
    assert offers(output) == ["mount"] and len(gimlet.calls("notify")) == 1

    result = gimlet.run("mount", mounted=True, health="error")
    assert result.returncode == 1 and not result.stderr, result
    assert gimlet.calls("diskutil") == [unmount] and len(gimlet.calls("notify")) == 1
    assert gimlet.calls()[-1] == "refresh" and not gimlet.calls("open")

    # The mount comes back once the login is restored.
    result = gimlet.run("mount", mounted=True, health="recovers", connected=False, auth="silent")
    assert result.returncode == 0 and not result.stderr, result
    assert [call.split()[0] for call in gimlet.calls()] == ["probe", "ssh", "ssh", "probe", "refresh"]

    result = gimlet.run("mount", mounted=True)
    assert result.returncode == 0 and not result.stderr, result
    assert gimlet.calls() == ["probe", "refresh"]

    result = gimlet.run("mount")
    assert result.returncode == 0 and not result.stderr, result
    assert [call.split()[0] for call in gimlet.calls()] == ["ssh", "sshfs", "probe", "refresh"]

    # Mounting needs an existing login and retries once.
    for connected, sshfs, expected_calls, error in (
        (False, "ok", ["ssh"], "not logged in"),
        (True, "ok", ["ssh", "sshfs"], ""),
        (True, "retry", ["ssh", "sshfs", "ssh", "sshfs"], ""),
        (True, "fail", ["ssh", "sshfs", "ssh", "sshfs"], "could not mount GenomeDK: mount failed"),
        (True, "drops", ["ssh", "sshfs", "ssh"], "not logged in"),
    ):
        # A silent login would work, but mounting must not try one.
        result = gimlet.run("mount", connected=connected, auth="silent", sshfs=sshfs)
        assert result.returncode == (1 if error else 0), result
        assert error in result.stderr if error else not result.stderr, result
        calls = gimlet.calls("ssh", "sshfs")
        assert [call.split()[0] for call in calls] == expected_calls, calls
        assert all("-O check" in call for call in calls if call != "sshfs"), calls

    result = gimlet.run("unmount", mounted=True, health="hung", connected=False)
    assert result.returncode == 0 and not result.stderr, result
    assert gimlet.calls() == [unmount, "refresh"]

print("Mount checks passed: recovery, one retry, reset/notification, timeouts, no Finder, and offline unmount.")
