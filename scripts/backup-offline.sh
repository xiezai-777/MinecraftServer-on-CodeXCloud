#!/bin/bash
# Run in the stopped server directory. Never removes existing backups.
set -euo pipefail
umask 077
[[ -s world/level.dat && ! -L world && -f server.properties ]] || { echo "请在服务器根目录运行" >&2; exit 1; }
grep -qx 'level-name=world' server.properties || { echo "仅适用 level-name=world" >&2; exit 1; }
exec 8>>watchdog.lock
flock -n 8 || { echo "守护还在运行" >&2; exit 1; }
[[ ! -e console.fifo && ! -L console.fifo ]] || { echo "请先核对控制台和 Java 状态" >&2; exit 1; }
python3 - <<'PY'
import fcntl, os
from pathlib import Path
for proc in Path('/proc').glob('[0-9]*'):
    try:
        if proc.stat().st_uid == os.getuid() and (proc/'comm').read_text().strip() == 'java' and (proc/'cwd').samefile('.'):
            raise SystemExit(f'仍有 Java 在本目录运行：{proc.name}')
    except (FileNotFoundError, ProcessLookupError):
        pass
lock = Path('world/session.lock')
if lock.exists():
    with lock.open('rb') as f:
        fcntl.lockf(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
if any(p.is_symlink() for p in Path('world').rglob('*')):
    raise SystemExit('世界目录含符号链接，请手动备份真实目标')
PY
base="$HOME/mc-backups"
if (( $# )); then base=$1; fi
base=$(realpath -m -- "$base")
case "$base/" in "$(pwd -P)/world/"*) echo "备份放到世界目录外" >&2; exit 1;; esac
mkdir -p -- "$base"
dest=$(mktemp -d "$base/$(date -u +%Y%m%dT%H%M%SZ)-XXXXXXXX")
echo "输出目录 $dest"
tar --exclude='session.lock' -czf "$dest/world.tar.gz" -- world
cd "$dest"
gzip -t world.tar.gz
tar -tzf world.tar.gz > contents.txt
grep -Fxq 'world/level.dat' contents.txt
sha256sum world.tar.gz > SHA256SUMS
sha256sum -c SHA256SUMS
touch READY
echo '世界已打包。记得复制到别的机器并试恢复。'
