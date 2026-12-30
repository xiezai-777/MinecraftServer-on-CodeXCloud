import hashlib
from pathlib import Path
import shutil
import socketserver
import subprocess
import tempfile
import threading
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
BUILD = SCRIPTS / "auth/build.sh"
CHECK = SCRIPTS / "auth/check.sh"


class RejectProxy(socketserver.StreamRequestHandler):
    def handle(self):
        self.server.requests.add(self.rfile.readline().split()[1])
        self.wfile.write(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")


class AuthTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def command(self, *args):
        return subprocess.run(args, cwd=self.root, text=True, capture_output=True, timeout=30)

    def test_invalid_address_and_existing_config(self):
        for host, port in [("user:pass@host", "80"), ("proxy\n-Dx=y", "80"),
                           ("proxy", "65536"), ("proxy", "0")]:
            self.assertEqual(self.command(BUILD, host, port).returncode, 2)
        (self.root / "cloud-auth").mkdir()
        self.assertNotEqual(self.command(BUILD, "proxy", "80").returncode, 0)
        self.assertEqual(list((self.root / "cloud-auth").iterdir()), [])

    def test_start_opt_in(self):
        java = self.root / "runtime/bin/java"
        java.parent.mkdir(parents=True)
        java.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
        java.chmod(0o700)
        start = shutil.copy(SCRIPTS / "start.sh.example", self.root)
        (self.root / "eula.txt").write_text("eula=true\n")
        auth = self.root / "cloud-auth"
        auth.mkdir()
        self.assertIn("-jar\nserver.jar", self.command(start).stdout)
        (auth / "enabled").touch()
        self.assertIn("@cloud-auth/opts", self.command(start).stdout)

    def use_jdk(self):
        if not shutil.which("java"):
            self.skipTest("JDK required")
        modules = self.command("java", "--list-modules").stdout
        if "jdk.compiler@" not in modules or "jdk.jartool@" not in modules:
            self.skipTest("full JDK required")
        (self.root / "runtime").symlink_to(Path(shutil.which("java")).resolve().parents[1])

    def test_proxy_and_ca(self):
        self.use_jdk()
        self.command("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                     "-keyout", "test.key", "-out", "test.crt", "-subj", "/CN=Test")
        der = subprocess.check_output(["openssl", "x509", "-in", "test.crt", "-outform", "DER"],
                                      cwd=self.root)
        with socketserver.TCPServer(("127.0.0.1", 0), RejectProxy) as proxy:
            proxy.requests = set()
            args = [BUILD, "127.0.0.1", str(proxy.server_address[1]), "test.crt"]
            bad = self.command(*args, "00" * 32)
            self.assertIn("指纹不匹配", bad.stderr)
            self.assertFalse((self.root / "cloud-auth").exists())
            result = self.command(*args, hashlib.sha256(der).hexdigest())
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((self.root / "cloud-auth/trust").is_file())
            threading.Thread(target=proxy.serve_forever, daemon=True).start()
            try:
                result = self.command(CHECK, "proxy")
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertEqual(proxy.requests, {b"discovery.minecraftservices.com:443",
                                                  b"api.minecraftservices.com:443"})
            finally:
                proxy.shutdown()
