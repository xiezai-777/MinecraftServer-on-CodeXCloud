#!/usr/bin/env python3
"""Send exactly one line to the local server started by watchdog.sh."""
import argparse
import json
import os
from pathlib import Path
import stat


def send(line):
    payload = (line + "\n").encode()
    if not line or not line.isprintable() or line.startswith("/") or len(payload) > 512:
        raise ValueError("只收单行命令，不带斜杠，含换行最多 512 字节")
    report = json.loads(Path("watchdog-status.json").read_text())
    if report["state"] not in ("running", "warning"):
        raise ValueError("请先等服务端完成启动，检查 watchdog.log")
    proc = Path("/proc") / str(int(report["java_pid"]))
    if not ((proc / "cwd").samefile(".") and (proc / "exe").samefile("runtime/bin/java")):
        raise ValueError("Java 进程与当前目录不匹配")
    fd = os.open("console.fifo", os.O_NONBLOCK | os.O_WRONLY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if not (stat.S_ISFIFO(info.st_mode) and info.st_uid == os.getuid()
                and os.path.samestat(info, (proc / "fd/0").stat())):
            raise ValueError("控制台管道与 Java 标准输入不匹配")
        if os.write(fd, payload) != len(payload):
            raise OSError("写入不完整")
    finally:
        os.close(fd)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", help='例如 "tick query"')
    try:
        send(parser.parse_args().command.strip())
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"未确认发送成功：{exc}\n")
    print("已发送。请在 logs/latest.log 核对执行结果。")
