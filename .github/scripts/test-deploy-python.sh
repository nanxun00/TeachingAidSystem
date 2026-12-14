#!/usr/bin/env bash
set -euo pipefail

fixtures=$(mktemp -d)
trap 'rm -rf -- "$fixtures"' EXIT
export RUNNER_TEMP="$fixtures/runner"
export IMAGE_SHA=0123456789012345678901234567890123456789
export GITHUB_RUN_ID=101 GITHUB_RUN_ATTEMPT=2
export GITHUB_SERVER_URL=file:///nonexistent GITHUB_REPOSITORY=fixture/repo
export DEPLOY_HOST=127.0.0.1 DEPLOY_PORT=1 DEPLOY_USER=fixture
export DEPLOY_KNOWN_HOSTS='fixture host key' SSH_AUTH_SOCK="$fixtures/unused-agent"
export DEPLOY_TEST_DIR="$fixtures"
mkdir -p "$RUNNER_TEMP" "$fixtures/bin"

# No production credentials or endpoints are used. Test real signing and verification,
# and intercept the network commands so this can run without an SSH server.
cat > "$fixtures/bin/ssh" <<'MOCK'
#!/usr/bin/env bash
set -euo pipefail

[[ ! -v DEPLOY_SSH_PRIVATE_KEY && ! -v DEPLOY_KNOWN_HOSTS && ! -v SSH_AUTH_SOCK ]]
identity=
strict_host_key_checking=false
while [[ $1 == -* ]]; do
  case $1 in
    -i) identity=$2 ;;
    -o) [[ $2 != StrictHostKeyChecking=yes ]] || strict_host_key_checking=true ;;
    -F) [[ $2 == /dev/null ]] ;;
    --) shift; break ;;
    *) exit 1 ;;
  esac
  shift 2
done
[[ $strict_host_key_checking == true && $identity == "$RUNNER_TEMP"/python-deploy.*/id_deploy ]]
[[ $(stat -c '%a' "$(dirname -- "$identity")") == 700 && $(stat -c '%a' "$identity") == 600 ]]
ssh-keygen -y -P '' -f "$identity" | cmp -s -- "$identity.pub" -

cd_dir=/opt/teaching-aid/python-service/cd
upload="gha-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
remote="$cd_dir/incoming/$upload"
archive="image-$IMAGE_SHA.tar.gz"
if [[ $0 == */scp ]]; then
  [[ $# == 7 && $1 == "$archive" && $2 == SHA256SUMS && $3 == SHA256SUMS.sig &&
     $4 == compose.yaml && $5 == deploy.sh && $6 == allowed-versions && $7 == "python-deploy:$remote/" ]]
  printf 'scp\n' >> "$DEPLOY_TEST_DIR/calls"
  ssh-keygen -Y verify -f "$DEPLOY_TEST_DIR/allowed_signers" -I python-deploy \
    -n teaching-aid-python-deploy -s SHA256SUMS.sig < SHA256SUMS >/dev/null
  sha256sum -- "$archive" compose.yaml deploy.sh allowed-versions | cmp -s -- SHA256SUMS -
  exit
fi

[[ $# == 2 && $1 == python-deploy ]]
case "$2" in
  "mkdir -m 700 -- '$remote'")
    printf 'mkdir\n' ;;
  *"if timeout 15s docker --host unix:///var/run/docker.sock info"*\
"'$cd_dir/deploy.sh' '$IMAGE_SHA' '$upload'"*\
"sudo -n '$cd_dir/deploy.sh' '$IMAGE_SHA' '$upload'"*)
    printf 'deploy\n' ;;
  "rm -rf -- '$remote'")
    printf 'cleanup\n' ;;
  *) exit 1 ;;
esac >> "$DEPLOY_TEST_DIR/calls"
MOCK
ln -s ssh "$fixtures/bin/scp"
cat > "$fixtures/bin/git" <<'MOCK'
#!/usr/bin/env bash
case $1 in
  rev-list|rev-parse) echo "$IMAGE_SHA" ;;
  fetch|merge-base) exit 0 ;;
  --glob-pathspecs) echo "${SUPERSEDING_SHA:-}" ;;
  *) exit 1 ;;
esac
MOCK
chmod +x "$fixtures/bin/ssh" "$fixtures/bin/git"
export PATH="$fixtures/bin:$PATH"

ssh-keygen -q -t ed25519 -N '' -f "$fixtures/ed25519"
ssh-keygen -q -t rsa -m PEM -N '' -f "$fixtures/rsa"
ssh-keygen -q -t ed25519 -N 'fixture-passphrase' -f "$fixtures/encrypted"

set_signer() {
  printf 'python-deploy namespaces="teaching-aid-python-deploy" %s\n' "$(<"$1")" \
    > "$fixtures/allowed_signers"
}

run_case() {
  local label=$1 secret=$2 expected_result=$3 expected_calls=$4 expected_message=${5:-}
  local output result=0 first_line=${secret%%$'\n'*}
  : > "$fixtures/calls"
  printf 'synthetic archive\n' | gzip > "$RUNNER_TEMP/image-$IMAGE_SHA.tar.gz"
  output=$(DEPLOY_SSH_PRIVATE_KEY="$secret" bash -x .github/scripts/deploy-python.sh 2>&1) || result=$?
  if [[ $result != "$expected_result" || $(<"$fixtures/calls") != "$expected_calls" ||
        $output != *"$expected_message"* || $output == *'PRIVATE KEY-----'* ||
        ( -n $first_line && $output == *"$first_line"* ) ||
        -n $(find "$RUNNER_TEMP" -name 'python-deploy.*' -print -quit) ]]; then
    printf 'Deployment regression failed: %s (exit %s)\n' "$label" "$result" >&2
    exit 1
  fi
  printf 'PASS %s\n' "$label"
}

ed25519=$(<"$fixtures/ed25519")
set_signer "$fixtures/ed25519.pub"
successful_calls=$'mkdir\nscp\ndeploy\ncleanup'
run_case 'OpenSSH LF' "$ed25519"$'\n' 0 "$successful_calls"
run_case 'OpenSSH without final LF' "$ed25519" 0 "$successful_calls"
run_case 'OpenSSH CRLF' "$(sed 's/$/\r/' "$fixtures/ed25519")"$'\n' 0 "$successful_calls"
run_case 'OpenSSH with UTF-8 BOM' $'\xef\xbb\xbf'"$ed25519" 0 "$successful_calls"

invalid_key='DEPLOY_SSH_PRIVATE_KEY must contain a valid, unencrypted SSH private key.'
run_case 'Malformed key' 'invalid-fixture' 1 '' "$invalid_key"
run_case 'Public key only' "$(<"$fixtures/ed25519.pub")" 1 '' "$invalid_key"
run_case 'Encrypted private key' "$(<"$fixtures/encrypted")" 1 '' "$invalid_key"
run_case 'Missing secret' '' 1 '' 'Missing or invalid SSH secrets'

set_signer "$fixtures/rsa.pub"
run_case 'RSA PEM' "$(<"$fixtures/rsa")" 0 "$successful_calls"
run_case 'Wrong authorized signer' "$ed25519" 255 $'mkdir\nscp\ncleanup'

set_signer "$fixtures/ed25519.pub"
SUPERSEDING_SHA=abcdef run_case 'Superseded during transfer' "$ed25519" 0 $'mkdir\nscp\ncleanup'
PATH=${PATH#*:} bash .github/scripts/test-version.sh
