"""Run with python3 test_pill.py; menu inputs are mocked, PNGs use the real macOS renderer."""

from pathlib import Path
import struct
import subprocess
import tempfile

from harness import HERE, Gimlet, pill


running = (123, "gimlet-1", "RUNNING", "cn-1", "None", "connected")
waiting = (124, "gimlet-2", "PENDING", "", "Resources", "")
# One job per menu group, plus the states that are easy to misplace.
every_group = [
    running, waiting,
    (125, "gimlet-3", "RUNNING", "cn-3", "None", "idle 7"),
    (126, "gimlet-4", "RUNNING", "cn-4", "None", ""),
    (127, "gimlet-5", "CONFIGURING", "cn-5", "None", ""),
    (128, "gimlet-6", "SUSPENDED", "cn-6", "None", "connected"),
    (129, "gimlet-7", "COMPLETING", "cn-7", "None", "connected"),
]

with Gimlet() as gimlet:
    starting = gimlet.conf / "starting"
    stopping = gimlet.conf / "stopping"
    stopping.mkdir()

    def menu(**options):
        result = gimlet.run("menu", **options)
        assert result.returncode == 0 and not result.stderr, result
        return result.stdout

    def job_lines(output):
        return [line.split(" | ")[0] for line in output.splitlines() if line.startswith("gimlet-")]

    for jobs, mounted, counts, status in (
        ([], False, "0 0", "unmounted"),
        ([], True, "0 0", "mounted"),
        ([running], False, "1 0", "unmounted"),
        ([waiting], False, "0 1", "unmounted"),
        ([waiting], True, "0 1", "mounted"),
        ([running, waiting], True, "1 1", "mounted"),
    ):
        output = menu(jobs=jobs, mounted=mounted)
        assert pill(output) == counts + " " + status, pill(output)
        assert gimlet.calls("probe") == ["probe"] * mounted  # The pill and menu share one mount check.

    output = menu(jobs=[running], mounted=True, health="error", unmount="no")
    assert pill(output) == "1 0 offline", pill(output)

    for options, status, message in ((dict(connected=False), "login", "param1=login param2=gui"),
                                    (dict(squeue="no"), "offline", "GenomeDK is not answering")):
        output = menu(jobs=[running], mounted=True, **options)
        assert pill(output) == "0 0 " + status and message in output, output

    output = menu(jobs=every_group)
    assert pill(output) == "3 3 unmounted", pill(output)
    assert job_lines(output) == [
        "gimlet-1 · 🍸 Sipping…", "gimlet-2 · ⏳ Waiting", "gimlet-3 · 💤 Unused tab (7m)", "gimlet-4 · ⏳ Waiting",
        "gimlet-5 · ⏳ Waiting", "gimlet-6 · ⏸ Paused", "gimlet-7 · 🧾 Closing tab…"], output
    assert "Yes, stop 6 jobs" in output and "Start new job (after" in output

    # A stop and a start in progress, drawn from the job list of the last refresh.
    menu(jobs=[running, (130, "gimlet-3", "RUNNING", "cn-3", "None", "idle 7")])
    (stopping / "123").touch()
    output = menu(squeue="no")
    assert pill(output) == "1 0 unmounted" and "Yes, stop 1 job " in output, output
    assert job_lines(output) == ["gimlet-1 · 🧾 Closing tab…", "gimlet-3 · 💤 Unused tab (7m)"], output

    starting.write_text("single")
    output = menu(squeue="no")
    assert pill(output) == "1 1 unmounted" and "Yes, stop 1 job " in output, output
    assert job_lines(output)[-1] == "gimlet-2 · ⏳ Waiting", output  # The lowest free slot.
    assert "Start new job (after" in output
    # Nothing to cancel yet, so the placeholder has no submenu.
    lines = output.splitlines()
    assert lines[lines.index("gimlet-2 · ⏳ Waiting | refresh=true") + 1] == "---", output
    starting.unlink()

    # Stop all leaves out the job already being stopped.
    result = gimlet.run("stop-all")
    assert result.returncode == 0 and gimlet.calls("scancel") == ["scancel -u test-user 130"], (result, gimlet.calls())
    (stopping / "123").unlink()

    # Also jobs that are ending; with none left it says so.
    menu(jobs=every_group)
    assert gimlet.run("stop-all").returncode == 0
    assert gimlet.calls("scancel") == ["scancel -u test-user 123 124 125 126 127 128"], gimlet.calls()
    menu(jobs=every_group[-1:])
    result = gimlet.run("stop-all")
    assert result.returncode == 1 and "you have no gimlet jobs" in result.stderr, result

# The start notification comes with the pill that counts the job as running, and only once.
with Gimlet() as gimlet:
    for state, status, counts, notified in (
        ("PENDING", "", "0 1", 0),
        ("RUNNING", "", "0 1", 0),
        ("RUNNING", "idle 0", "1 0", 1),
        ("RUNNING", "", "0 1", 0),  # The note can be empty while the job rewrites it.
        ("RUNNING", "connected", "1 0", 0),
    ):
        result = gimlet.run("menu", jobs=[(123, "gimlet-1", state, "cn-1", "None", status)])
        assert result.returncode == 0 and pill(result.stdout) == counts + " unmounted", result
        poured = [call for call in gimlet.calls("notify") if "poured" in call]
        assert len(poured) == notified, (state, status, poured)

with tempfile.TemporaryDirectory(prefix="gimlet-pill-") as directory:
    for fg in ("#1D1D1F", "#FFFFFF"):
        widths = {}
        for active, pending in ((0, 0), (2, 0), (0, 1), (2, 1), (12, 10)):
            png = Path(directory) / f"{active}-{pending}.png"
            subprocess.run(["osascript", "-l", "JavaScript", str(HERE / "gimlet-pill.js"),
                            str(active), str(pending), "mounted", fg, str(png)],
                           check=True, capture_output=True, timeout=10)
            width, height = struct.unpack(">II", png.read_bytes()[16:24])
            assert height == 32 and (width == 32 if active == pending == 0 else width > 32)
            widths[active, pending] = width
        assert widths[2, 1] > max(widths[2, 0], widths[0, 1])
        assert widths[12, 10] > widths[2, 1]

print("Pill checks passed: mount/connection status, counts, job groups, and light/dark rendering.")
