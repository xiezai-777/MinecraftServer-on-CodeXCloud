#!/bin/bash
# Minecraft Java 26.3 | Linux | 在已有存档的服务端根目录运行。
set -eu
cd -- "$(dirname -- "$0")"
umask 077
exec /usr/bin/python3 -I -u - "$@" <<'PY'
import fcntl
import json
import os
import signal
import socket
import stat
import struct
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HOST, PORT = "127.0.0.1", 25565
DELAYS, WINDOW = (10, 30, 60, 300), 600
FIRST_CHECK, INTERVAL = 30, 60
LOG_SIZE, ARCHIVES = 4 * 1024**2, 3
LOG, STATUS = Path("watchdog.log"), Path("watchdog-status.json")
FIFO, FLAG = Path("console.fifo"), Path("stop.flag")
log_lock = threading.Lock()
shutdown = False


def utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def append(data):
    # Only this process writes the log. Reopen after rotation, even during a long JVM run.
    with log_lock:
        try:
            if LOG.exists() and LOG.stat().st_size + len(data) > LOG_SIZE:
                for n in range(ARCHIVES, 0, -1):
                    old = LOG if n == 1 else Path(f"{LOG}.{n-1}")
                    if old.exists():
                        old.replace(f"{LOG}.{n}")
            fd = os.open(LOG, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "ab") as out:
                out.write(data)
        except OSError as exc:
            # Continue draining stdout if disk I/O fails. Never stop Java over a log error.
            try:
                print("watchdog log error:", exc, file=sys.stderr)
            except OSError:
                pass


def event(message):
    append(f"[{utc()}] [watchdog] {message}\n".encode())


def status(state, **details):
    report = dict(state=state, updated_utc=utc(), watchdog_pid=os.getpid(), **details)
    try:
        with tempfile.NamedTemporaryFile("w", dir=".", prefix=".watchdog-", delete=False) as f:
            try:
                json.dump(report, f, ensure_ascii=False, indent=2)
                f.write("\n")
                f.flush()
                os.replace(f.name, STATUS)
            finally:
                Path(f.name).unlink(missing_ok=True)
    except OSError as exc:
        event(f"WARN cannot write status: {exc}")


def preflight():
    # This service must never initialize a fresh world in place of a missing save.
    for name in ("world/level.dat", "server.jar", "start.sh", "runtime/bin/java"):
        p = Path(name)
        if not p.is_file() or not p.stat().st_size:
            raise ValueError(f"missing or empty {name}")
    if not all(os.access(p, os.X_OK) for p in ("start.sh", "runtime/bin/java")):
        raise ValueError("start.sh or Java is not executable")
    if "eula=true" not in Path("eula.txt").read_text().splitlines():
        raise ValueError("EULA not confirmed")
    lines = Path("server.properties").read_text(encoding="latin1").splitlines()
    for expected in ("level-name=world", f"server-ip={HOST}", f"server-port={PORT}"):
        key = expected.partition("=")[0]
        if [x.strip() for x in lines if x.strip().startswith(key+"=")] != [expected]:
            raise ValueError(f"unexpected config, expected {expected}")
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            if proc.stat().st_uid == os.getuid() and (proc/"comm").read_text().strip() == "java":
                if (proc/"cwd").samefile("."):
                    raise ValueError(f"Java PID {proc.name} still running here")
        except (FileNotFoundError, ProcessLookupError):
            continue
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((HOST, PORT))


def read_varint(f):
    value = 0
    for shift in range(0, 35, 7):
        b = f.read(1)
        if not b:
            raise EOFError("short Minecraft reply")
        value |= (b[0] & 127) << shift
        if b[0] < 128:
            return value
    raise ValueError("invalid Minecraft VarInt")


def query():
    # Java edition Server List Ping, handshake protocol 777 (26.3). No login or command.
    host = HOST.encode("ascii")
    hello = b"\x00\x89\x06" + bytes([len(host)]) + host + struct.pack(">H", PORT) + b"\x01"
    with socket.create_connection((HOST, PORT), timeout=2) as s:
        s.sendall(bytes([len(hello)]) + hello + b"\x01\x00")
        with s.makefile("rb") as f:
            length = read_varint(f)
            if not 1 <= length <= 2097152 or read_varint(f) != 0:
                raise ValueError("invalid status packet")
            size = read_varint(f)
            if not 1 <= size <= min(length, 1048576):
                raise ValueError("invalid status size")
            reply = json.loads(f.read(size))
            return dict(version=reply["version"]["name"], online=reply["players"]["online"],
                        capacity=reply["players"]["max"])


def health():
    info, warnings = {}, []
    try:
        disk = os.statvfs(".")
        info["free_disk_mib"] = disk.f_bavail * disk.f_frsize // 1024**2
        if info["free_disk_mib"] < 1024:
            warnings.append("free disk below 1 GiB")
    except OSError as exc:
        warnings.append(f"disk check: {exc}")
    try:
        cg = Path("/sys/fs/cgroup")
        used = int((cg/"memory.current").read_text())
        cap = (cg/"memory.max").read_text().strip()
        info["cgroup_memory_mib"] = used // 1024**2
        if cap != "max":
            info["cgroup_limit_mib"] = int(cap) // 1024**2
            if used * 10 >= int(cap) * 9:
                warnings.append("cgroup memory at least 90%")
    except (OSError, ValueError) as exc:
        warnings.append(f"memory check: {exc}")
    try:
        info["minecraft"] = query()
    except Exception as exc:
        warnings.append(f"server list ping: {exc}")
    return info, warnings

def copy_output(pipe):
    with pipe:
        while chunk := pipe.read1(32768):
            append(chunk)


def oom_kills():
    try:
        counts = Path("/sys/fs/cgroup/memory.events").read_text().splitlines()
        return int(dict(row.split() for row in counts)["oom_kill"])
    except (OSError, KeyError, ValueError):
        return None


def request_shutdown(signum, frame):
    global shutdown
    shutdown = True


def supervise_child(fd, failures):
    child = subprocess.Popen(["./start.sh"], stdin=fd, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, close_fds=True)
    reader = threading.Thread(target=copy_output, args=(child.stdout,), daemon=True)
    reader.start()
    event(f"Starting Minecraft pid={child.pid}, recent failures={failures}")
    status("starting", java_pid=child.pid, failures=failures)
    next_check = time.monotonic() + FIRST_CHECK
    last_warnings = None
    stop_sent = False
    while child.poll() is None:
        if shutdown and not stop_sent:
            event("Received shutdown signal, requesting console stop")
            try:
                writer = os.open(FIFO, os.O_WRONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
                try:
                    if os.path.samestat(os.fstat(writer), os.fstat(fd)):
                        os.write(writer, b"stop\n")
                        stop_sent = True
                finally:
                    os.close(writer)
            except OSError as exc:
                event(f"WARN cannot deliver stop: {exc}")
        if not stop_sent and time.monotonic() >= next_check:
            info, warnings = health()
            if warnings != last_warnings:
                event("WARN " + " | ".join(warnings) if warnings else "Health check OK")
                last_warnings = warnings
            status("warning" if warnings else "running", java_pid=child.pid,
                   warnings=warnings, **info)
            next_check = time.monotonic() + INTERVAL
        try:
            child.wait(timeout=1)
        except subprocess.TimeoutExpired:
            pass
    reader.join(timeout=3)
    return child.returncode


def reason(code, previous_oom):
    if code in (-signal.SIGKILL, 137) and previous_oom is not None:
        current_oom = oom_kills()
        if current_oom is not None and current_oom > previous_oom:
            return "SIGKILL, cgroup also recorded an OOM kill"
    if code < 0:
        return signal.strsignal(-code) or f"signal {-code}"
    return "normal" if code == 0 else "nonzero exit, check logs/latest.log or crash-reports/"


def supervise(fd):
    failures = []
    while not shutdown and not FLAG.exists():
        if failures:
            preflight()
        if shutdown or FLAG.exists():
            break
        previous_oom = oom_kills()
        code = supervise_child(fd, len(failures))
        now = time.monotonic()
        why = reason(code, previous_oom)
        event(f"Minecraft exited: {code} ({why})")
        if code == 0 or shutdown or FLAG.exists():
            break
        # A rolling window also resets the counter after ten minutes of stable uptime.
        failures = [t for t in failures if now-t < WINDOW] + [now]
        crash = dict(exit_code=code, reason=why, failures=len(failures), failed_utc=utc())
        if len(failures) > len(DELAYS):
            event(f"HALT {len(failures)} failures within {WINDOW}s. Inspect logs before manual restart.")
            status("halted", **crash)
            return 1
        delay = DELAYS[len(failures)-1]
        event(f"Restart in {delay}s after failure {len(failures)}")
        status("backoff", delay_seconds=delay, **crash)
        deadline = now + delay
        while not shutdown and not FLAG.exists():
            left = deadline - time.monotonic()
            if left <= 0:
                break
            time.sleep(min(1, left))
    event("Planned or clean stop. No restart.")
    status("stopped")
    if FLAG.is_file() and not FLAG.is_symlink():
        FLAG.unlink(missing_ok=True)
    return 0


def main():
    if sys.argv[1:] == ["status"]:
        if not STATUS.is_file():
            print("还没有状态快照。", file=sys.stderr)
            return 1
        print(STATUS.read_text().rstrip())
        return 0
    if sys.argv[1:]:
        print("Usage: ./watchdog.sh [status]", file=sys.stderr)
        return 2
    # Keep the existing ps -C watchdog.sh operational check compatible on Linux.
    try:
        Path("/proc/self/comm").write_text("watchdog.sh")
    except OSError:
        pass
    signal.signal(signal.SIGTERM, request_shutdown)
    signal.signal(signal.SIGINT, request_shutdown)
    lock = os.open("watchdog.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("Another watchdog holds watchdog.lock", file=sys.stderr)
        return 2
    try:
        if os.path.lexists(FLAG):
            raise ValueError("stop.flag present, verify maintenance status")
        if os.path.lexists(FIFO):
            raise ValueError("console.fifo already exists, inspect before removing")
        preflight()
        os.mkfifo(FIFO, 0o600)
        fd = os.open(FIFO, os.O_RDWR | os.O_NOFOLLOW)
        try:
            if not stat.S_ISFIFO(os.fstat(fd).st_mode):
                raise ValueError("console.fifo changed during startup")
            return supervise(fd)
        finally:
            if FIFO.is_fifo() and not FIFO.is_symlink() and os.path.samestat(FIFO.stat(), os.fstat(fd)):
                FIFO.unlink()
            os.close(fd)
    except (OSError, ValueError) as exc:
        event(f"HALT {exc}")
        status("blocked", reason=str(exc))
        print(f"Watchdog blocked: {exc}", file=sys.stderr)
        return 1
    finally:
        os.close(lock)


if __name__ == "__main__":
    sys.exit(main())
PY
