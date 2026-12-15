"""Run with python3 test_mount_retry.py; no SSH connections or mounts are opened."""

from harness import Gimlet


with Gimlet() as gimlet:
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

print("Mount retry checks passed: existing login required, one retry, and login loss.")
