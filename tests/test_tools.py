import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(TOOLS))
import status
import console


class ToolsTest(unittest.TestCase):
    def test_synthetic_server_list(self):
        reply = json.dumps(dict(version={"name":"26.3"}, players={"online":2, "max":4},
                                description="Test world " * 30)).encode()
        packet = b"\0" + status.varint(len(reply)) + reply
        with patch.object(socket, "create_connection") as connect:
            sock = connect.return_value.__enter__.return_value
            sock.makefile.return_value = io.BytesIO(status.varint(len(packet)) + packet)
            info = status.query("localhost", 25565)
        self.assertEqual((info["online"], info["capacity"]), (2, 4))

    def test_invalid_packet(self):
        with self.assertRaises(EOFError):
            status.readvar(io.BytesIO(b"\x80"))
        with self.assertRaises(ValueError):
            status.readvar(io.BytesIO(b"\xff"*5))

    def test_console_rejects_multiple_commands(self):
        for s in ["list\nstop", "/stop", "", "x"*512]:
            with self.assertRaises(ValueError):
                console.send(s)

    def test_offline_backup(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            world = root / "world"
            world.mkdir()
            (world/"level.dat").write_bytes(b"fixture")
            (world/"session.lock").touch()
            (root/"server.properties").write_text("level-name=world\n")
            dest = root/"out"
            cmd = ["bash", str(TOOLS/"backup-offline.sh"), str(dest)]
            pipe = root/"console.fifo"
            os.mkfifo(pipe)
            self.assertNotEqual(subprocess.run(cmd, cwd=root, capture_output=True).returncode, 0)
            pipe.unlink()
            subprocess.run(cmd, cwd=root, check=True, capture_output=True)
            folder, = dest.iterdir()
            self.assertTrue((folder/"READY").is_file())
            subprocess.run(["sha256sum","-c","SHA256SUMS"], cwd=folder, check=True, capture_output=True)
            with tarfile.open(folder/"world.tar.gz") as archive:
                self.assertNotIn("world/session.lock", archive.getnames())
                self.assertEqual(archive.extractfile("world/level.dat").read(), b"fixture")


if __name__ == "__main__":
    unittest.main()
