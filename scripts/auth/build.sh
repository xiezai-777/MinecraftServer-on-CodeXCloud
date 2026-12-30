#!/usr/bin/env bash
# Run in the server directory. Build locally, never replace existing files.
set -euo pipefail
umask 077
src=$(cd -- "$(dirname -- "$0")" && pwd)
if (( $# != 2 && $# != 4 )); then
    echo "用法: build.sh HOST PORT [CA.crt SHA256指纹]" >&2
    exit 2
fi
host=$1 port=$2
[[ $host =~ ^[a-zA-Z0-9][a-zA-Z0-9.-]*$ && $port =~ ^[1-9][0-9]{0,4}$ && $port -le 65535 ]] ||
    { echo "请分别提供代理主机名或 IPv4 和端口，勿带协议或凭据" >&2; exit 2; }
[[ ! -e cloud-auth && ! -L cloud-auth ]] || { echo "已有 cloud-auth，拒绝覆盖" >&2; exit 1; }
jdk=${MC_JDK:-"$PWD/runtime"}
java="$jdk/bin/java"
"$java" -version
tmp=$(mktemp -d ./.auth-build.XXXXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
mkdir "$tmp/classes"
"$java" -m jdk.compiler/com.sun.tools.javac.Main \
    --add-exports=java.base/sun.net.www.protocol.https=ALL-UNNAMED \
    -d "$tmp/classes" "$src/Handler.java" "$src/Verify.java"
"$java" -m jdk.jartool/sun.tools.jar.Main cf "$tmp/cloud-auth.jar" -C "$tmp/classes" .
cat > "$tmp/opts" <<OPTS
--add-exports=java.base/sun.net.www.protocol.https=ALL-UNNAMED
-Djava.protocol.handler.pkgs=cloud
-Dmc.auth.proxyHost=$host
-Dmc.auth.proxyPort=$port
OPTS
if (( $# == 4 )); then
    # Import exactly the certificate we fingerprinted, into a private copy.
    openssl x509 -in "$3" -outform DER -out "$tmp/ca.der"
    fingerprint=${4//:/}
    actual=$(sha256sum "$tmp/ca.der")
    [[ ${fingerprint,,} == "${actual%% *}" ]] || { echo "CA 指纹不匹配" >&2; exit 1; }
    openssl x509 -inform DER -in "$tmp/ca.der" -checkend 0 -noout
    cp runtime/lib/security/cacerts "$tmp/trust"
    chmod 600 "$tmp/trust"
    runtime/bin/keytool -importcert -noprompt -alias mc-auth-proxy -file "$tmp/ca.der" \
        -keystore "$tmp/trust" -storepass changeit
    echo '-Djavax.net.ssl.trustStore=cloud-auth/trust' >> "$tmp/opts"
    rm "$tmp/ca.der"
fi
# Verify the target JVM can load the compiled classes before publishing.
./runtime/bin/java "@$tmp/opts" -cp "$tmp/cloud-auth.jar" Verify --load-only
rm -r "$tmp/classes"
mv -Tn "$tmp" cloud-auth
[[ ! -d $tmp ]] || exit 1
echo '已生成 cloud-auth。先运行 check.sh proxy，通过后再启用。'
