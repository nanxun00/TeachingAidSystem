#!/usr/bin/env bash
# Disposable fixture. Only public trust anchors are imported into the candidate JRE.
set -euo pipefail
umask 077
image=${1:?candidate image}
dir=${2:?empty fixture directory}
mkdir -m 700 "$dir"
cd "$dir"
for name in trusted unrelated; do
  openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj "/CN=$name" \
    -addext 'basicConstraints=critical,CA:TRUE' -addext 'keyUsage=critical,keyCertSign,cRLSign' \
    -keyout "$name.key" -out "$name.pem" 2>/dev/null
  docker run --rm --pull never --network none -i --entrypoint /bin/bash "$image" -ec '
    keytool -importcert -noprompt -alias mysql-ca -storetype PKCS12 -keystore /tmp/public.p12 \
      -J-Dkeystore.pkcs12.certProtectionAlgorithm=NONE -J-Dkeystore.pkcs12.macAlgorithm=NONE \
      -storepass changeit >/dev/null
    cat /tmp/public.p12' < "$name.pem" > "$name.p12"
done
openssl req -newkey rsa:2048 -nodes -subj /CN=mysql -keyout server.key -out server.csr 2>/dev/null
openssl x509 -req -in server.csr -CA trusted.pem -CAkey trusted.key -CAcreateserial -days 2 \
  -extfile <(printf 'subjectAltName=DNS:mysql\nextendedKeyUsage=serverAuth\nbasicConstraints=CA:FALSE\n') \
  -out server.pem
rm -f trusted.key unrelated.key server.csr trusted.srl
# The parent is 0700. Only these disposable files are bind-mounted for non-root containers.
chmod 0444 trusted.pem server.key server.pem trusted.p12 unrelated.p12
