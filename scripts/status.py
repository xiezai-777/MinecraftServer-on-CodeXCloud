#!/usr/bin/env python3
"""Query one Minecraft Java server's status. Defaults to localhost, no SRV lookup."""
import argparse
import json
import socket
import struct
import time


def varint(n):
    return bytes([n]) if n < 128 else bytes([128 | (n & 127)]) + varint(n >> 7)


def readvar(stream):
    n = 0
    for shift in range(0, 35, 7):
        b = stream.read(1)
        if not b:
            raise EOFError("对方提前关闭连接")
        n |= (b[0] & 127) << shift
        if b[0] < 128:
            return n
    raise ValueError("VarInt 过长")


def query(host, port):
    name = host.encode("idna")
    if not 0 < len(name) <= 255 or not 1 <= port <= 65535:
        raise ValueError("主机名或端口无效")
    pkt = b"\0" + varint(777) + varint(len(name)) + name + struct.pack(">HB", port, 1)
    start = time.monotonic()
    with socket.create_connection((host, port), timeout=5) as sock:
        sock.sendall(varint(len(pkt)) + pkt + b"\1\0")
        with sock.makefile("rb") as f:
            length = readvar(f)
            if not 1 <= length <= 2097152 or readvar(f) != 0:
                raise ValueError("收到的不是状态包")
            size = readvar(f)
            if not 0 < size < length or size > 1048576:
                raise ValueError("响应长度无效")
            data = f.read(size)
            if len(data) != size:
                raise EOFError("响应不完整")
            reply = json.loads(data)
    players = reply.get("players") or {}
    return dict(version=reply["version"]["name"], online=players.get("online"),
                capacity=players.get("max"), description=reply.get("description"),
                request_ms=round((time.monotonic() - start)*1000, 1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", nargs="?", default="127.0.0.1")
    parser.add_argument("port", nargs="?", type=int, default=25565)
    args = parser.parse_args()
    try:
        print(json.dumps(query(args.host, args.port), ensure_ascii=False, indent=2))
    except (OSError, ValueError, EOFError, KeyError, TypeError, AttributeError) as exc:
        parser.exit(1, f"查询失败：{exc}\n")
