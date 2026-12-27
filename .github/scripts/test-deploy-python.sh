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
    -b) [[ $2 == - ]] ;;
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
staging="$DEPLOY_TEST_DIR/staging"
target="$staging/$upload"
mode=${FIXTURE_MODE:-}
record() { printf '%s\n' "$*" >> "$DEPLOY_TEST_DIR/calls"; }
if [[ $0 == */scp ]]; then
  [[ $# == 6 && $1 == SHA256SUMS && $2 == SHA256SUMS.sig &&
     $3 == compose.yaml && $4 == deploy.sh && $5 == allowed-versions && $6 == "python-deploy:$remote/" ]]
  record scp
  cp -- "${@:1:5}" "$target/"
  case "$mode" in
    bad-metadata) printf 'tampered' >> "$target/SHA256SUMS.sig" ;;
    bad-archive) printf 'x' | dd of="$target/$archive.part" conv=notrunc status=none ;;
    bad-manifest) printf 'tampered' >> "$target/SHA256SUMS" ;;
    failed-scp) exit 1 ;;
  esac
  exit 0
fi

if [[ $0 == */sftp ]]; then
  [[ $# == 1 && $1 == python-deploy ]]
  read -r request
  [[ $request == "reput \"$archive\" \"$remote/$archive.part\"" ]]
  offset=$(stat -c %s -- "$target/$archive.part")
  record "reput $offset"
  count=$(grep -c '^reput ' "$DEPLOY_TEST_DIR/calls")
  if [[ $mode == deadline ]]; then /bin/sleep "$((PYTHON_UPLOAD_BUDGET_SECONDS + 2))"; fi
  if [[ $mode == exhausted ]]; then exit 255; fi
  if [[ $mode == persistent-corruption ]]; then
    printf 'x' > "$target/$archive.part"
    exit 255
  fi
  if (( count == 1 )); then
    case "$mode" in
      interrupted|missing|corrupt|oversized)
        head -c 12 -- "$archive" > "$target/$archive.part"
        case "$mode" in
          missing) rm -- "$target/$archive.part" ;;
          corrupt) printf 'x' | dd of="$target/$archive.part" conv=notrunc status=none ;;
          oversized) truncate -s 1000 -- "$target/$archive.part" ;;
        esac
        exit 255
        ;;
    esac
  fi
  tail -c "+$((offset + 1))" -- "$archive" >> "$target/$archive.part"
  if [[ $mode == final-write-disconnect ]]; then exit 255; fi
  exit 0
fi

[[ $# == 2 && $1 == python-deploy ]]
command=${2//"$cd_dir/incoming"/"$staging"}
case "$2" in
  "mkdir -m 700 -- '$remote'")
    record mkdir
    if [[ $mode == bad-host ]]; then
      echo 'Host key verification failed.' >&2
      exit 255
    fi
    if [[ $mode == existing-task ]]; then mkdir "$target"; fi
    bash -c "$command"
    if [[ $mode == occupied-final ]]; then touch "$target/$archive"; fi
    if [[ $mode == symlink ]]; then ln -s /dev/null "$target/$archive.part"; fi
    ;;
  "bash -s -- "*)
    if [[ $2 == *"'reset'" ]]; then record reset; fi
    exec bash -c "$command"
    ;;
  "python3 -IBS - "*)
    record promote
    if [[ $mode == lost-rename-before ]]; then exit 255; fi
    if [[ $mode == collision ]]; then printf 'existing' > "$target/$archive"; fi
    bash -c "$command"
    if [[ $mode == lost-rename-corrupt ]]; then
      printf 'x' | dd of="$target/$archive" conv=notrunc status=none
      exit 255
    fi
    if [[ $mode == lost-rename-after ]]; then exit 255; fi
    ;;
  "sudo -n '$cd_dir/deploy.sh' '$IMAGE_SHA' '$upload'")
    record deploy
    if [[ $mode == deploy-unknown ]]; then exit 255; fi
    cd -- "$target"
    ssh-keygen -Y verify -f "$DEPLOY_TEST_DIR/allowed_signers" -I python-deploy \
      -n teaching-aid-python-deploy -s SHA256SUMS.sig < SHA256SUMS >/dev/null || exit 1
    sha256sum -c SHA256SUMS >/dev/null
    ;;
  "rm -rf -- '$remote'")
    record cleanup
    if [[ $mode == cleanup-fails ]]; then exit 255; fi
    if [[ $mode == collision ]]; then [[ $(<"$target/$archive") == existing ]]; fi
    bash -c "$command"
    ;;
  "cd -- '$remote' && "*) exec bash -c "$command" ;;
  *) exit 1 ;;
esac
MOCK
ln -s ssh "$fixtures/bin/scp"
ln -s ssh "$fixtures/bin/sftp"
ln -s /bin/true "$fixtures/bin/sleep"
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
  rm -rf -- "$fixtures/staging"
  mkdir -- "$fixtures/staging"
  printf 'synthetic archive\n' | gzip > "$RUNNER_TEMP/image-$IMAGE_SHA.tar.gz"
  output=$(DEPLOY_SSH_PRIVATE_KEY="$secret" bash -x .github/scripts/deploy-python.sh 2>&1) || result=$?
  if [[ $result != "$expected_result" || $(<"$fixtures/calls") != "$expected_calls" ||
        $output != *"$expected_message"* || $output == *'PRIVATE KEY-----'* ||
        ( -n $first_line && $output == *"$first_line"* ) ||
        -n $(find "$RUNNER_TEMP" -name 'python-deploy.*' -print -quit) ]]; then
    printf 'Deployment regression failed: %s (exit %s)\nRecorded calls:\n%s\n' \
      "$label" "$result" "$(<"$fixtures/calls")" >&2
    exit 1
  fi
  printf 'PASS %s\n' "$label"
}

ed25519=$(<"$fixtures/ed25519")
set_signer "$fixtures/ed25519.pub"
successful_calls=$'mkdir\nreput 0\nscp\npromote\ndeploy\ncleanup'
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
run_case 'Wrong authorized signer' "$ed25519" 1 "$successful_calls"

set_signer "$fixtures/ed25519.pub"
SUPERSEDING_SHA=abcdef run_case 'Superseded during transfer' "$ed25519" 0 $'mkdir\nreput 0\nscp\npromote\ncleanup'
FIXTURE_MODE=interrupted run_case 'Resume checked prefix' "$ed25519" 0 $'mkdir\nreput 0\nreput 12\nscp\npromote\ndeploy\ncleanup'
FIXTURE_MODE=missing run_case 'Recreate missing partial file' "$ed25519" 0 $'mkdir\nreput 0\nreput 0\nscp\npromote\ndeploy\ncleanup'
for mode in corrupt oversized; do
  FIXTURE_MODE=$mode run_case "Restart after $mode partial file" "$ed25519" 0 \
    $'mkdir\nreput 0\nreset\nreput 0\nscp\npromote\ndeploy\ncleanup'
done
FIXTURE_MODE=exhausted run_case 'Upload retry exhaustion' "$ed25519" 1 \
  $'mkdir\nreput 0\nreput 0\nreput 0\nreput 0\ncleanup' 'after four attempts'
# Bash SECONDS can tick immediately. Leave time for mkdir and the initial
# probe so the deadline interrupts SFTP, not setup.
FIXTURE_MODE=deadline PYTHON_UPLOAD_BUDGET_SECONDS=5 run_case 'Upload deadline' "$ed25519" 1 \
  $'mkdir\nreput 0\ncleanup' 'upload deadline expired'
FIXTURE_MODE=bad-host run_case 'Host key rejection' "$ed25519" 1 'mkdir'
FIXTURE_MODE=existing-task run_case 'Refuse another attempt directory' "$ed25519" 1 'mkdir'
FIXTURE_MODE=symlink run_case 'Refuse symbolic link' "$ed25519" 1 $'mkdir\ncleanup'
FIXTURE_MODE=final-write-disconnect run_case 'Lost last write acknowledgment' "$ed25519" 0 "$successful_calls"
FIXTURE_MODE=persistent-corruption run_case 'Only reset a corrupt archive once' "$ed25519" 1 \
  $'mkdir\nreput 0\nreset\nreput 0\ncleanup' 'failed verification after reset'
FIXTURE_MODE=failed-scp run_case 'Metadata transfer failure' "$ed25519" 1 \
  $'mkdir\nreput 0\nscp\ncleanup' 'metadata transfer failed'
FIXTURE_MODE=bad-manifest run_case 'Tampered checksum manifest' "$ed25519" 1 \
  $'mkdir\nreput 0\nscp\ncleanup' 'metadata checksum mismatch'
FIXTURE_MODE=occupied-final run_case 'Existing formal archive before upload' "$ed25519" 1 $'mkdir\ncleanup'
FIXTURE_MODE=bad-metadata run_case 'Tampered uploaded signature' "$ed25519" 1 \
  $'mkdir\nreput 0\nscp\ncleanup' 'metadata checksum mismatch'
FIXTURE_MODE=bad-archive run_case 'Archive changed before promotion' "$ed25519" 1 \
  $'mkdir\nreput 0\nscp\npromote\ncleanup' 'atomic archive promotion rejected'
FIXTURE_MODE=collision run_case 'Atomic no-clobber promotion' "$ed25519" 1 \
  $'mkdir\nreput 0\nscp\npromote\ncleanup' 'atomic archive promotion rejected'
FIXTURE_MODE=lost-rename-before run_case 'Unconfirmed incomplete promotion' "$ed25519" 1 \
  $'mkdir\nreput 0\nscp\npromote\ncleanup' 'promotion outcome could not be verified'
FIXTURE_MODE=lost-rename-after run_case 'Reconcile completed promotion' "$ed25519" 0 "$successful_calls"
FIXTURE_MODE=lost-rename-corrupt run_case 'Reject corrupt formal file after lost acknowledgment' "$ed25519" 1 \
  $'mkdir\nreput 0\nscp\npromote\ncleanup' 'promotion outcome could not be verified'
FIXTURE_MODE=deploy-unknown run_case 'Unknown deploy does not retry or clean remote' "$ed25519" 255 \
  $'mkdir\nreput 0\nscp\npromote\ndeploy' "UNKNOWN run=101 attempt=2 sha=$IMAGE_SHA"
FIXTURE_MODE=cleanup-fails run_case 'Cleanup failure preserves deploy result' "$ed25519" 0 \
  "$successful_calls" 'Could not remove the remote staging directory'
PATH=${PATH#*:} bash .github/scripts/test-version.sh
