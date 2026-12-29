"""Local-only tests. Never run the real start.sh, even when run from a server directory."""
import fcntl
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time
import types
import unittest
from unittest.mock import patch

SOURCE = (Path(__file__).resolve().parents[1] / "scripts/watchdog.sh").read_text()
BODY = SOURCE.split("<<'PY'\n", 1)[1].rsplit("\nPY", 1)[0]
MOCK = """#!/bin/bash
echo started >>attempts
case $(cat mode) in
    crash) exit 42;;
    clean) exit 0;;
    flood) /usr/bin/python3 -c 'print("x"*360000)'; echo last-line; exit 0;;
    listen)
        while read -r command; do
            echo "$command" >>commands
            if [[ $command = stop ]]; then exit 0; fi
            if [[ $command = crash ]]; then exit 13; fi
        done;;
esac
"""


class WatchdogTest(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(td.cleanup)
        self.path = Path(td.name)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.path)
        for name in ("world/level.dat", "server.jar", "start.sh", "runtime/bin/java"):
            p = Path(name)
            p.parent.mkdir(exist_ok=True, parents=True)
            p.write_text("fixture")
        Path("start.sh").write_text(MOCK)
        for file in ("start.sh", "runtime/bin/java"):
            Path(file).chmod(0o700)
        Path("eula.txt").write_text("eula=true\n")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        Path("server.properties").write_text(
            f"level-name=world\nserver-ip=127.0.0.1\nserver-port={self.port}\n")
        self.script = SOURCE.replace(", 25565\n", f", {self.port}\n").replace(
            "FIRST_CHECK, INTERVAL = 30, 60", "FIRST_CHECK, INTERVAL = 0, 2")
        self.w = types.ModuleType("testwatchdog")
        exec(compile(BODY, "watchdog.sh", "exec"), self.w.__dict__)

    def launch(self, mode):
        Path("mode").write_text(mode)
        Path("watchdog.sh").write_text(self.script)
        Path("watchdog.sh").chmod(0o700)
        p = subprocess.Popen(["./watchdog.sh"], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(self.shutdown_mock, p)
        return p

    @staticmethod
    def shutdown_mock(p):
        if p.poll() is None:
            p.terminate()
            p.wait(timeout=5)

    def state(self):
        return json.loads(Path("watchdog-status.json").read_text())

    def wait_until(self, state):
        for _ in range(250):
            if Path("watchdog-status.json").exists() and self.state()["state"] == state:
                return self.state()
            time.sleep(.02)
        self.fail(f"timed out waiting for {state}")

    def test_backoff_times_and_stability_reset(self):
        w = self.w
        delays, now = [], [0]
        exits = iter([(42, 0)]*4 + [(42, 601), (0, 1)])
        def child(fd, failures):
            code, runtime = next(exits)
            now[0] += runtime
            return code
        def report(state, **info):
            if state == "backoff":
                delays.append(info["delay_seconds"])
        w.preflight = lambda: None
        w.utc = lambda: "test-clock"
        w.supervise_child, w.status = child, report
        w.time = types.SimpleNamespace(monotonic=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0]+s))
        w.event = lambda *a: None
        self.assertEqual(w.supervise(-1), 0)
        self.assertEqual(delays, [10,30,60,300,10])

    def test_repeated_crashes_halt(self):
        self.script = self.script.replace("(10, 30, 60, 300)", "(.05, .1, .12, .2)")
        self.assertEqual(self.launch("crash").wait(timeout=6), 1)
        self.assertEqual(Path("attempts").read_text().count("started"), 5)
        self.assertEqual(self.state()["state"], "halted")
        self.assertEqual(self.state()["exit_code"], 42)
        self.assertFalse(Path("console.fifo").exists())

    def test_deliberate_crash_then_clean_exit(self):
        self.script = self.script.replace("(10, 30, 60, 300)", "(.5, 1, 2, 4)")
        p = self.launch("crash")
        self.assertEqual(self.wait_until("backoff")["exit_code"], 42)
        Path("mode").write_text("clean")
        self.assertEqual(p.wait(timeout=4), 0)
        self.assertEqual(Path("attempts").read_text(), "started\nstarted\n")
        self.assertEqual(self.state()["state"], "stopped")

    def test_no_restart_on_clean_exit(self):
        self.assertEqual(self.launch("clean").wait(timeout=5), 0)
        self.assertEqual(self.state()["state"], "stopped")
        self.assertEqual(Path("attempts").read_text(), "started\n")

    def test_existing_lock_and_flag_and_unrelated_fifo(self):
        with open("watchdog.lock","a") as f:
            fcntl.flock(f,fcntl.LOCK_EX)
            self.assertEqual(self.launch("clean").wait(timeout=3), 2)
        for f in ("stop.flag", "console.fifo"):
            Path(f).write_text("untouched")
            self.assertEqual(self.launch("clean").wait(timeout=3), 1)
            self.assertEqual(Path(f).read_text(), "untouched")
            Path(f).unlink()
        self.assertFalse(Path("attempts").exists())

    def test_warning_fifo_and_planned_stop(self):
        p = self.launch("listen")
        self.assertIn("server list ping",self.wait_until("warning")["warnings"][0])
        self.assertEqual(Path(f"/proc/{p.pid}/comm").read_text().strip(), "watchdog.sh")
        inode = Path("console.fifo").stat().st_ino
        self.assertEqual(subprocess.run(["./watchdog.sh"],capture_output=True).returncode, 2)
        self.assertEqual(Path("console.fifo").stat().st_ino, inode)
        self.assertIsNone(p.poll())
        self.assertEqual(json.loads(subprocess.check_output(["./watchdog.sh","status"]))["state"],"warning")
        Path("stop.flag").touch()
        with open("console.fifo","w") as f:
            f.write("list\ncrash\n")
        self.assertEqual(p.wait(timeout=5), 0)
        self.assertEqual(Path("commands").read_text(), "list\ncrash\n")
        self.assertFalse(Path("console.fifo").exists())
        self.assertFalse(Path("stop.flag").exists())
        self.assertEqual(Path("attempts").read_text(), "started\n")

    def test_flag_during_backoff(self):
        p = self.launch("crash")
        self.wait_until("backoff")
        Path("stop.flag").touch()
        self.assertEqual(p.wait(timeout=4), 0)
        self.assertEqual(self.state()["state"], "stopped")
        self.assertFalse(Path("stop.flag").exists())

    def test_sigterm_requests_console_stop(self):
        p = self.launch("listen")
        self.wait_until("warning")
        p.terminate()
        self.assertEqual(p.wait(timeout=5), 0)
        self.assertEqual(Path("commands").read_text(), "stop\n")
        self.assertFalse(Path("console.fifo").exists())

    def test_log_rotation(self):
        self.script = self.script.replace("4 * 1024**2", "40 * 1024")
        self.assertEqual(self.launch("flood").wait(timeout=5), 0)
        logs = list(Path(".").glob("watchdog.log*"))
        self.assertEqual(len(logs), 4)
        self.assertTrue(all(p.stat().st_size <= 40*1024 for p in logs))
        self.assertIn("last-line", "".join(p.read_text() for p in logs))

    def test_missing_world(self):
        Path("world/level.dat").unlink()
        self.assertEqual(self.launch("clean").wait(timeout=4), 1)
        self.assertIn("world/level.dat",self.state()["reason"])
        self.assertFalse(Path("attempts").exists())

    def test_existing_port(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1",self.port))
            s.listen(1)
            self.assertEqual(self.launch("clean").wait(timeout=4), 1)
        self.assertEqual(self.state()["state"],"blocked")
        self.assertFalse(Path("attempts").exists())

    def test_same_directory_java_without_port(self):
        shutil.copy("/usr/bin/sleep","runtime/bin/java")
        p = subprocess.Popen(["./runtime/bin/java","4"])
        self.addCleanup(self.shutdown_mock,p)
        self.assertEqual(self.launch("clean").wait(timeout=3), 1)
        self.assertIn(f"Java PID {p.pid}", self.state()["reason"])
        self.assertFalse(Path("attempts").exists())

    def test_probe_warnings(self):
        w = self.w
        with patch.object(w, "query", side_effect=TimeoutError("test")), \
                patch.object(Path,"read_text",side_effect=["94","100"]), \
                patch.object(os,"statvfs",return_value=types.SimpleNamespace(f_bavail=1,f_frsize=1024)):
            data, alerts = w.health()
        self.assertEqual(len(alerts), 3)
        self.assertEqual(data["free_disk_mib"],0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
