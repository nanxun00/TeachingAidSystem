#!/usr/bin/env bash
set +x
set -euo pipefail

[[ ${DEPLOY_HOST:-} =~ ^[a-zA-Z0-9:][a-zA-Z0-9.:-]*$ &&
   ${DEPLOY_PORT:-} =~ ^[0-9]{1,5}$ &&
   ${DEPLOY_USER:-} =~ ^[a-z_][a-z0-9_-]*$ &&
   -n ${DEPLOY_SSH_PRIVATE_KEY:-} && -n ${DEPLOY_KNOWN_HOSTS:-} ]] ||
  { echo "Missing or invalid SSH secrets in the python-production environment." >&2; exit 1; }
(( 10#$DEPLOY_PORT >= 1 && 10#$DEPLOY_PORT <= 65535 )) || exit 1

[[ ${IMAGE_SHA:-} =~ ^[0-9a-f]{40}$ && ${GITHUB_RUN_ID:-} =~ ^[0-9]+$ &&
   ${GITHUB_RUN_ATTEMPT:-} =~ ^[0-9]+$ ]] ||
  { echo "::error::Invalid deployment SHA or workflow run identifiers." >&2; exit 1; }

# Keep the credential values out of child process environments and use the file identity.
export -n DEPLOY_SSH_PRIVATE_KEY DEPLOY_KNOWN_HOSTS
unset SSH_AUTH_SOCK
export LC_ALL=C
umask 077
work=$(mktemp -d "$RUNNER_TEMP/python-deploy.XXXXXXXX")
upload="gha-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
cd_dir=/opt/teaching-aid/python-service/cd
remote_dir="$cd_dir/incoming/$upload"
key="$work/id_deploy"
known_hosts="$work/known_hosts"
options=(-F /dev/null -o "HostName=$DEPLOY_HOST" -o "Port=$DEPLOY_PORT" -o "User=$DEPLOY_USER"
  -o "UserKnownHostsFile=$known_hosts" -o GlobalKnownHostsFile=/dev/null -o StrictHostKeyChecking=yes
  -o BatchMode=yes -o IdentitiesOnly=yes -o ConnectTimeout=15 -o ServerAliveInterval=15
  -o ServerAliveCountMax=3
  -i "$key")
remote_created=false
deployment_pending=false
unknown_deployment() {
  printf '::error::Python deployment UNKNOWN run=%s attempt=%s sha=%s\n' \
    "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" "$IMAGE_SHA" >&2
  remote_created=false
  deployment_pending=false
}
cleanup() {
  if [[ $deployment_pending == true ]]; then
    unknown_deployment
  fi
  if [[ $remote_created == true ]]; then
    # The staging path is generated on the runner from numeric run identifiers.
    # shellcheck disable=SC2029
    timeout -k 2s 20s ssh "${options[@]}" python-deploy "rm -rf -- '$remote_dir'" ||
      printf '::warning::Could not remove the remote staging directory %s.\n' "$upload"
  fi
  rm -rf -- "$work"
}
trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

# Preserve the key body, accepting Windows line endings and a leading UTF-8 BOM.
if ! printf '%s\n' "${DEPLOY_SSH_PRIVATE_KEY#$'\xef\xbb\xbf'}" | sed 's/\r$//' > "$key" ||
   [[ ! -f $key || ! -r $key || ! -s $key ]]; then
  echo "::error::Could not write a readable deployment key under RUNNER_TEMP." >&2
  exit 1
fi
unset DEPLOY_SSH_PRIVATE_KEY
if ! ssh-keygen -y -P '' -f "$key" < /dev/null > "$key.pub" 2>/dev/null || [[ ! -s $key.pub ]]; then
  echo "::error::DEPLOY_SSH_PRIVATE_KEY must contain a valid, unencrypted SSH private key." >&2
  exit 1
fi
printf '%s\n' "$DEPLOY_KNOWN_HOSTS" > "$known_hosts"
unset DEPLOY_KNOWN_HOSTS

archive="image-$IMAGE_SHA.tar.gz"
mv -- "$RUNNER_TEMP/$archive" "$work/"
cp -- deploy/python-service/{compose.yaml,deploy.sh} "$work/"
repo=$PWD
git rev-list "$IMAGE_SHA" > "$work/allowed-versions"
cd -- "$work"
sha256sum -- "$archive" compose.yaml deploy.sh allowed-versions > SHA256SUMS
# OpenSSH pairs this public key with its sibling private key, also used by SSH and SCP.
ssh-keygen -Y sign -f "$key.pub" -n teaching-aid-python-deploy SHA256SUMS

fail_upload() {
  printf '::error::Python upload %s: %s\n' "$upload" "$*" >&2
  exit 1
}

# Retain the existing outer Actions deadline. Isolated tests can exercise a
# shorter upload budget without changing the production workflow timeout.
upload_budget=${PYTHON_UPLOAD_BUDGET_SECONDS:-1800}
[[ $upload_budget =~ ^[1-9][0-9]{0,3}$ ]] && (( upload_budget <= 1800 )) ||
  fail_upload "invalid upload budget"
upload_deadline=$((SECONDS + upload_budget))
within_upload_budget() {
  local remaining=$((upload_deadline - SECONDS))
  (( remaining > 0 )) || return 124
  timeout -k 2s "${remaining}s" "$@"
}

upload_ssh() {
  within_upload_budget ssh "${options[@]}" python-deploy "$@"
}

metadata=(SHA256SUMS SHA256SUMS.sig compose.yaml deploy.sh allowed-versions)
archive_bytes=$(stat -c %s -- "$archive")
(( archive_bytes > 0 )) || fail_upload "empty local archive"
archive_hash=$(awk 'NR == 1 {print $1}' SHA256SUMS)
metadata_hashes=$(sha256sum -- "${metadata[@]}")

# Paths sent to the remote shell contain only fixed names and validated IDs.
upload_ssh "mkdir -m 700 -- '$remote_dir'" || fail_upload "could not claim staging directory"
remote_created=true

archive_state() {
  upload_ssh "bash -s -- '$remote_dir' '$archive' '$archive_bytes' '$1'" <<'REMOTE'
set -euo pipefail
cd -- "$1"
part="$2.part"
action=$4
# Never follow symbolic links or touch a formal archive during transfer.
if [[ -L $part || ( -e $part && ! -f $part ) || -e $2 || -L $2 ]]; then
  exit 42
fi
if [[ $action == reset ]]; then
  rm -f -- "$part"
fi
if [[ ! -e $part ]]; then
  (umask 077; set -C; : > "$part")
fi
length=$(stat -c %s -- "$part")
if (( length > $3 )); then
  printf '%s oversized\n' "$length"
else
  hash=$(sha256sum -- "$part")
  printf '%s %s\n' "$length" "${hash%% *}"
fi
REMOTE
}

permanent_ssh_error() {
  [[ $1 =~ Host\ key\ verification\ failed|REMOTE\ HOST\ IDENTIFICATION\ HAS\ CHANGED|Permission\ denied|Authentication\ failed ]]
}

reset_used=false
archive_verified=false
for attempt in 1 2 3 4; do
  if state=$(archive_state probe 2>&1); then
    [[ $state =~ ^(0|[1-9][0-9]{0,17})\ ([0-9a-f]{64}|oversized)$ ]] ||
      fail_upload "invalid remote archive state"
    read -r offset remote_hash <<< "$state"
    if (( offset > archive_bytes )); then
      prefix_matches=false
    else
      prefix_hash=$(within_upload_budget head -c "$offset" -- "$archive" | sha256sum) ||
        fail_upload "could not verify local prefix within the upload budget"
      prefix_matches=false
      [[ ${prefix_hash%% *} != "$remote_hash" ]] || prefix_matches=true
    fi
    if [[ $prefix_matches == false ]]; then
      [[ $reset_used == false ]] || fail_upload "remote archive failed verification after reset"
      reset_used=true
      archive_state reset >/dev/null || fail_upload "could not reset invalid archive"
      offset=0
    fi

    if (( offset < archive_bytes )); then
      printf 'Python upload %s: transfer attempt %s/4, offset=%s total=%s\n' \
        "$upload" "$attempt" "$offset" "$archive_bytes"
      if output=$(printf 'reput "%s" "%s/%s.part"\n' "$archive" "$remote_dir" "$archive" |
        within_upload_budget sftp -b - "${options[@]}" python-deploy 2>&1); then
        :
      elif permanent_ssh_error "$output"; then
        fail_upload "SFTP authentication, host verification or permissions failed"
      fi
    fi

    # Probe even after an interrupted upload. The final write may have reached
    # disk before the SSH client received its acknowledgment.
    if state=$(archive_state probe 2>&1); then
      if [[ $state == "$archive_bytes $archive_hash" ]]; then
        archive_verified=true
        break
      fi
    else
      status=$?
      [[ $status != 42 ]] && ! permanent_ssh_error "$state" ||
        fail_upload "unsafe staging file or SSH access rejected"
    fi
  else
    status=$?
    [[ $status != 42 ]] && ! permanent_ssh_error "$state" ||
      fail_upload "unsafe staging file or SSH access rejected"
  fi
  (( SECONDS < upload_deadline )) || fail_upload "upload deadline expired"
  (( attempt < 4 )) || break
  printf '::warning::Python upload %s incomplete after attempt %s/4.\n' "$upload" "$attempt"
  within_upload_budget sleep "$((attempt * 5))" || fail_upload "upload deadline expired"
done
[[ $archive_verified == true ]] || fail_upload "archive verification failed after four attempts"

within_upload_budget scp "${options[@]}" -- "${metadata[@]}" "python-deploy:$remote_dir/" ||
  fail_upload "metadata transfer failed"
remote_metadata=$(upload_ssh "cd -- '$remote_dir' && sha256sum -- SHA256SUMS SHA256SUMS.sig compose.yaml deploy.sh allowed-versions") ||
  fail_upload "could not verify metadata"
[[ $remote_metadata == "$metadata_hashes" ]] || fail_upload "metadata checksum mismatch"

promote_archive() {
  upload_ssh "python3 -IBS - '$remote_dir' '$archive' '$archive_bytes' '$archive_hash'" <<'REMOTE'
import ctypes
import hashlib
import os
import stat
import sys

os.chdir(sys.argv[1])
archive = os.fsencode(sys.argv[2])
with os.fdopen(os.open(archive + b".part", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as part:
    info = os.fstat(part.fileno())
    if not stat.S_ISREG(info.st_mode) or info.st_size != int(sys.argv[3]):
        sys.exit(42)
    digest = hashlib.sha256()
    for block in iter(lambda: part.read(1024 * 1024), b""):
        digest.update(block)
    if digest.hexdigest() != sys.argv[4]:
        sys.exit(42)
rename = ctypes.CDLL(None, use_errno=True).renameat2
rename.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint)
# AT_FDCWD and RENAME_NOREPLACE. Fail closed if the filesystem lacks support.
if rename(-100, archive + b".part", -100, archive, 1) != 0:
    sys.exit(42)
REMOTE
}

if promote_archive; then
  :
else
  status=$?
  # An SSH failure can hide a completed rename. Reconcile to a verified
  # final file, and never retry the rename or accept a known collision.
  case $status in
    124|137|255)
      promoted=$(upload_ssh "cd -- '$remote_dir' && test ! -e '$archive.part' &&
        test ! -L '$archive.part' && test ! -L '$archive' && test -f '$archive' &&
        stat -c %s -- '$archive' && sha256sum -- '$archive'") ||
        fail_upload "archive promotion outcome could not be verified"
      [[ $promoted == "$archive_bytes"$'\n'"$archive_hash  $archive" ]] ||
        fail_upload "archive promotion outcome could not be verified"
      ;;
    *) fail_upload "atomic archive promotion rejected" ;;
  esac
fi

current=$(cd -- "$repo" && bash .github/scripts/check-version.sh python "$IMAGE_SHA")
[[ $current == current=true ]] || exit 0

script="$cd_dir/deploy.sh"
# The SHA and staging name are constrained before interpolation into this command.
# shellcheck disable=SC2029
deployment_pending=true
if ssh "${options[@]}" python-deploy "sudo -n '$script' '$IMAGE_SHA' '$upload'"; then
  deployment_pending=false
else
  status=$?
  if (( status >= 128 )); then
    unknown_deployment
  else
    deployment_pending=false
  fi
  exit "$status"
fi
