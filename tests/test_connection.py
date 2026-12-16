"""Run with python3 tests/test_connection.py; SSH is mocked, no cluster login is opened."""

import os

from harness import Gimlet, pill


job = (123, "gimlet-1", "RUNNING", "cn-test", "None", "connected")

with Gimlet() as gimlet:
    log = gimlet.conf / "connection.log"

    # Reuse: the shared login is checked, then used.
    result = gimlet.run("list", jobs=[job])
    assert result.returncode == 0 and "cn-test" in result.stdout and not result.stderr, result
    assert len(gimlet.calls("ssh")) == 2 and not log.exists()

    # Silent recovery. Its banner stays out of the output.
    result = gimlet.run("list", connected=False, auth="silent", jobs=[job])
    assert result.returncode == 0 and "banner" not in result.stdout and not result.stderr, result
    assert len(gimlet.calls("ssh")) == 3
    assert "reconnected" in log.read_text()
    attempt = gimlet.calls("ssh")[1]
    for option in ("-n", "BatchMode=no", "ConnectTimeout=5", "ConnectionAttempts=1"):
        assert option in attempt, attempt

    for auth, reason in (("prompt", "gimlet: authentication needs input"),
                         ("Permission denied", "Permission denied"),
                         ("Connection timed out", "Connection timed out")):
        result = gimlet.run("list", connected=False, auth=auth)
        assert result.returncode == 1 and not result.stdout, result
        assert "not logged in to GenomeDK" in result.stderr
        assert len(gimlet.calls("ssh")) == 2 and not gimlet.calls("dialog")
        assert "reconnect failed: " + reason in log.read_text().splitlines()[-1]

    # A refused login is not tried again until a real login or new settings; a network error is.
    for auth, tries in (("prompt", 1), ("Permission denied", 1), ("Connection timed out", 2)):
        gimlet.run("menu", connected=False, auth=auth)
        assert len(gimlet.calls("ssh")) == 2
        lines = len(log.read_text().splitlines())
        result = gimlet.run("menu", connected=False, auth=auth, keep_refusal=True)
        assert len(gimlet.calls("ssh")) == tries and "param1=login" in result.stdout, (auth, gimlet.calls())
        assert len(log.read_text().splitlines()) == lines  # Repeats are not logged.
    refused = gimlet.conf / "login-needed"
    gimlet.run("menu", connected=False)
    assert refused.exists()
    gimlet.run("menu", keep_refusal=True)
    assert not refused.exists()
    gimlet.run("menu", connected=False)
    (gimlet.conf / "settings").touch()
    os.utime(refused, (1e9, 1e9))
    gimlet.run("menu", connected=False, keep_refusal=True)
    assert len(gimlet.calls("ssh")) == 2
    os.utime(gimlet.conf / "settings", (1e9, 1e9))

    # The lookup and the silent login leave the proxied connection's stdin alone.
    result = gimlet.run("proxy", "gimlet-1", connected=False, auth="silent", jobs=[job], stdin="SSH payload\n")
    assert result.returncode == 0 and result.stdout == "SSH payload\n", result
    assert len(gimlet.calls("ssh")) == 4
    assert "-W cn-test:22" in gimlet.calls("ssh")[-1]
    assert log.read_text().splitlines()[-1].endswith("reconnected")

    result = gimlet.run("proxy", "gimlet-1", connected=False, stdin="SSH payload\n")
    assert result.returncode == 1 and not result.stdout
    assert "not logged in to GenomeDK" in result.stderr
    assert len(gimlet.calls("ssh")) == 2

    for host, jobs in (("gimlet-2", [job]), ("gimlet-1", [(123, "gimlet-1", "PENDING", "", "Resources", "")]),
                       ("gimlet-1; true", [job])):
        result = gimlet.run("proxy", host, jobs=jobs, stdin="SSH payload\n")
        assert result.returncode == 1 and not result.stdout, result

    result = gimlet.run("menu", connected=False)
    assert result.returncode == 0 and not result.stderr, result
    assert "param1=login param2=gui terminal=false" in result.stdout
    assert len(gimlet.calls("ssh")) == 2

    result = gimlet.run("login", "gui", connected=False, auth="prompt")
    assert result.returncode == 0 and not result.stdout and not result.stderr, result
    dialogs = "\n".join(gimlet.calls("dialog"))
    assert len(gimlet.calls("dialog")) == 2 and "test-user@login.example" in dialogs, dialogs
    assert "Key passphrase:" in dialogs and "Verification code:" in dialogs
    assert gimlet.calls()[-1] == "refresh"
    for option in ("-n", "BatchMode=no", "ConnectTimeout=10", "ConnectionAttempts=1"):
        assert any(option in call for call in gimlet.calls("ssh") if call.endswith(" true")), gimlet.calls("ssh")

    result = gimlet.run("login", "gui", connected=False, auth="silent")
    assert result.returncode == 0 and gimlet.calls()[-1] == "refresh", result
    assert not gimlet.calls("dialog")  # No dialog if SSH does not need input.

    # The menu is redrawn once connected, and again when the login is done.
    result = gimlet.run("login", "gui", connected=False, auth="slow")
    assert result.returncode == 0 and not result.stderr, result
    assert len(gimlet.calls("refresh")) == 2 and gimlet.calls()[-1] == "refresh", gimlet.calls()
    loading = gimlet.conf / "loading"
    assert not loading.exists()

    # In between, the padlock is gone without waiting for the job list.
    loading.touch()
    result = gimlet.run("menu", jobs=[job])
    assert pill(result.stdout) == "0 0 loading" and "loading jobs" in result.stdout, result
    assert len(gimlet.calls("ssh")) == 1, gimlet.calls()
    loading.unlink()
    result = gimlet.run("menu", jobs=[job])
    assert pill(result.stdout) == "1 0 unmounted" and "loading jobs" not in result.stdout, result

    result = gimlet.run("login", "gui", connected=False, auth="prompt", dialog=2)
    assert result.returncode == 0 and not gimlet.calls("refresh", "notify"), result
    assert len(gimlet.calls("dialog")) == 1  # Cancel aborts before the second prompt.

    result = gimlet.run("login", "gui", connected=False, auth="prompt", dialog=1)
    assert result.returncode == 1 and not gimlet.calls("refresh"), result
    assert "could not display the authentication dialog" in result.stderr

    for error in ("Permission denied", "Connection timed out", "Host key verification failed"):
        result = gimlet.run("login", "gui", connected=False, auth=error)
        assert result.returncode == 1 and not gimlet.calls("refresh"), result
        assert "could not log in to GenomeDK: " + error in result.stderr

    result = gimlet.run("login", connected=False, auth="silent")
    assert result.returncode == 0 and "Enter your 2FA code" in result.stdout, result
    assert "Logged in." in result.stdout and not gimlet.calls("dialog")

print("Connection checks passed: reuse, silent recovery, proxy traffic, and GUI/CLI login.")
