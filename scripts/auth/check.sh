#!/usr/bin/env bash
# Run from the server directory, with the same JVM as the server.
set -euo pipefail
src=$(cd -- "$(dirname -- "$0")" && pwd)
case ${1:-} in
  direct)
    if [[ -f cloud-auth/cloud-auth.jar ]]; then
        exec ./runtime/bin/java -cp cloud-auth/cloud-auth.jar Verify
    fi
    exec ./runtime/bin/java "$src/Verify.java" ;;
  proxy)
    exec ./runtime/bin/java @cloud-auth/opts -cp cloud-auth/cloud-auth.jar Verify ;;
  *)
    echo '用法: check.sh direct | proxy' >&2
    exit 2 ;;
esac
