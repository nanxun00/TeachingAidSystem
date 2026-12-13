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
  -i "$key")
remote_created=false
cleanup() {
  if [[ $remote_created == true ]]; then
    # The staging path is generated on the runner from numeric run identifiers.
    # shellcheck disable=SC2029
    ssh "${options[@]}" python-deploy "rm -rf -- '$remote_dir'" ||
      echo "::warning::Could not remove the remote staging directory."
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
cd -- "$work"
sha256sum -- "$archive" compose.yaml deploy.sh > SHA256SUMS
# OpenSSH pairs this public key with its sibling private key, also used by SSH and SCP.
ssh-keygen -Y sign -f "$key.pub" -n teaching-aid-python-deploy SHA256SUMS

# shellcheck disable=SC2029
ssh "${options[@]}" python-deploy "mkdir -m 700 -- '$remote_dir'"
remote_created=true
scp "${options[@]}" -- "$archive" SHA256SUMS SHA256SUMS.sig compose.yaml deploy.sh "python-deploy:$remote_dir/"

main_ref=$(git ls-remote --exit-code "$GITHUB_SERVER_URL/$GITHUB_REPOSITORY.git" refs/heads/main)
if [[ ${main_ref%%$'\t'*} != "$IMAGE_SHA" ]]; then
  echo "Skipping deployment of $IMAGE_SHA because main advanced during transfer."
  exit 0
fi

script="$cd_dir/deploy.sh"
# The SHA and staging name are constrained before interpolation into this command.
# shellcheck disable=SC2029
ssh "${options[@]}" python-deploy "
  if timeout 15s docker --host unix:///var/run/docker.sock info >/dev/null 2>&1; then
    '$script' '$IMAGE_SHA' '$upload'
  else
    sudo -n '$script' '$IMAGE_SHA' '$upload'
  fi"
