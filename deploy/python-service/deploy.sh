#!/usr/bin/env bash
set -euo pipefail
umask 077
export LC_ALL=C

log() {
    printf '[python-deploy] %s\n' "$*"
}

fail() {
    log "$*" >&2
    exit 1
}

sha=${1:-}
upload=${2:-}
[[ $# -ge 1 && $# -le 2 && $sha =~ ^[0-9a-f]{40}$ ]] ||
    fail "Usage: deploy.sh <40-character lowercase Git SHA> [gha-RUN_ID-RUN_ATTEMPT]"
if (( $# == 2 )); then
    [[ $upload =~ ^gha-[0-9]+-[0-9]+$ ]] || fail "Invalid upload directory name."
fi

cd_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
project_dir=$(dirname -- "$cd_dir")
image_name=ghcr.io/nanxun00/teaching-aid-python
container=teaching-aid-python
state_file="$cd_dir/image.env"
docker=(docker --host unix:///var/run/docker.sock)

timeout 15s "${docker[@]}" info >/dev/null 2>&1 ||
    fail "Docker is unavailable to this process. Verify the daemon and non-interactive permissions."
exec 9>"$cd_dir/deploy.lock"
flock -n 9 || fail "Another Python deployment holds the server lock."

mapfile -t target < "$cd_dir/target"
project=${target[0]:-}
service=${target[1]:-}
[[ ${#target[@]} == 2 && $project =~ ^[a-z0-9][a-z0-9_-]*$ &&
   $service =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]] || fail "Invalid Compose project/service in cd/target."

# Use the operator-approved Compose file and optional copy of its interpolation environment.
compose_env="$cd_dir/compose.env"
[[ -f $compose_env ]] || compose_env=/dev/null
compose=("${docker[@]}" compose --project-directory "$project_dir" --project-name "$project"
    --env-file "$compose_env" -f "$cd_dir/compose.yaml")

work=$(mktemp -d "$cd_dir/.deploy.XXXXXXXX")
rollback_needed=false
previous=
previous_id=

image_id() {
    timeout 15s "${docker[@]}" image inspect --format '{{.Id}}' "$image_name:$1"
}

write_version() {
    printf 'PYTHON_IMAGE_TAG=%s\nPYTHON_IMAGE_ID=%s\n' "$1" "$2" > "$work/image.env" &&
        mv -fT -- "$work/image.env" "$state_file"
}

apply_version() {
    local version=$1 action=$2
    shift 2
    PYTHON_IMAGE_TAG=$version timeout 90s "${compose[@]}" -f "$work/image.override.yaml" "$action" "$@"
}

wait_healthy() {
    local expected_id=$1 deadline=$((SECONDS + 90)) status http_status
    while (( SECONDS < deadline )); do
        status=$(timeout 5s "${docker[@]}" inspect --type container --format \
            '{{.Image}} {{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' \
            "$container" 2>/dev/null) || return 1
        case "$status" in
            "$expected_id running healthy")
                http_status=$(curl --noproxy '*' --silent --show-error --output /dev/null \
                    --max-time 3 --write-out '%{http_code}' http://127.0.0.1:18000/health) || http_status=000
                [[ $http_status == 200 ]] && return 0
                ;;
            "$expected_id running starting"|"$expected_id restarting "*) ;;
            *) log "Container did not reach healthy (image, state, health: $status)."; return 1 ;;
        esac
        sleep 2
    done
    log "Timed out waiting for Docker health and HTTP 200 from /health (last HTTP: ${http_status:-pending})."
    return 1
}

finish() {
    local result=$?
    trap - EXIT
    if [[ $rollback_needed == true ]]; then
        trap '' HUP INT TERM
        log "Deployment failed. Restoring $previous."
        if [[ $(image_id "$previous") == "$previous_id" ]] &&
            apply_version "$previous" up --detach --no-deps --no-build --pull never "$service" &&
            wait_healthy "$previous_id" && write_version "$previous" "$previous_id"; then
            log "Rollback verified for $previous."
        else
            log "Rollback failed. Inspect Compose and Docker health before retrying." >&2
        fi
    fi
    rm -rf -- "$work" || log "Could not remove the temporary deployment directory."
    exit "$result"
}

trap finish EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

# Override only the image and pull policy of the existing Compose service.
cat > "$work/image.override.yaml" <<EOF_OVERRIDE
services:
  $service:
    image: $image_name:\${PYTHON_IMAGE_TAG:?Set PYTHON_IMAGE_TAG}
    pull_policy: never
EOF_OVERRIDE

live=$(timeout 15s "${docker[@]}" container ls --all --quiet --no-trunc --filter "name=^/$container$")
if [[ -n $live ]]; then
    live_target=$("${docker[@]}" inspect --type container --format \
        '{{index .Config.Labels "com.docker.compose.project"}}/{{index .Config.Labels "com.docker.compose.service"}}' "$live")
    [[ $live_target == "$project/$service" ]] || fail "Existing container belongs to a different Compose project/service."
    live_project_dir=$("${docker[@]}" inspect --type container --format \
        '{{index .Config.Labels "com.docker.compose.project.working_dir"}}' "$live")
    [[ $live_project_dir == "$project_dir" ]] || fail "Existing container uses a different Compose project directory."
fi

if [[ -f $state_file ]]; then
    mapfile -t version_record < "$state_file"
    [[ ${#version_record[@]} == 2 ]] || fail "Invalid rollback version in cd/image.env."
    previous=${version_record[0]#PYTHON_IMAGE_TAG=}
    previous_id=${version_record[1]#PYTHON_IMAGE_ID=}
    [[ ${version_record[0]} == "PYTHON_IMAGE_TAG=$previous" &&
       ${version_record[1]} == "PYTHON_IMAGE_ID=$previous_id" && $previous =~ ^[0-9a-f]{40}$ &&
       $previous_id =~ ^sha256:[0-9a-f]{64}$ ]] || fail "Invalid rollback version in cd/image.env."
else
    [[ -n $live ]] || fail "Cannot initialize the rollback version without the existing container."
    live_image=$("${docker[@]}" inspect --type container --format '{{.Config.Image}}' "$live")
    previous=${live_image#"$image_name:"}
    [[ $live_image == "$image_name:$previous" && $previous =~ ^[0-9a-f]{40}$ ]] ||
        fail "The existing container must use a full GHCR SHA tag."
    previous_id=$("${docker[@]}" inspect --type container --format '{{.Image}}' "$live")
    wait_healthy "$previous_id" || fail "The existing container is not healthy. No changes applied."
fi

[[ $(image_id "$previous") == "$previous_id" ]] ||
    fail "The pinned rollback image $previous is missing or its local tag changed."

# Render without printing Compose environment values to the Actions log.
if ! apply_version "$sha" config --format json "$service" 2>/dev/null |
    python3 -c '
import json
import sys

try:
    config = json.load(sys.stdin)["services"][sys.argv[1]]
    ports = config.get("ports", [])
    valid = (
        config.get("image") == sys.argv[2]
        and config.get("container_name") == "teaching-aid-python"
        and config.get("pull_policy") == "never"
        and config.get("restart") == "unless-stopped"
        and config.get("init") is True
        and not config.get("network_mode")
        and len(ports) == 1
        and ports[0].get("host_ip") == "127.0.0.1"
        and str(ports[0].get("published")) == "18000"
        and ports[0].get("target") == 8000
        and ports[0].get("protocol", "tcp") == "tcp"
    )
except (ValueError, KeyError):
    valid = False
sys.exit(not valid)
' "$service" "$image_name:$sha"; then
    fail "Compose config is invalid or differs from the expected container, image or loopback binding."
fi

if [[ -n $upload ]]; then
    archive="image-$sha.tar.gz"
    incoming="$cd_dir/incoming/$upload"
    for file in "$archive" SHA256SUMS SHA256SUMS.sig compose.yaml deploy.sh allowed-versions; do
        # In the sudo path, open uploaded files with the caller's permissions.
        if [[ $EUID == 0 && -n ${SUDO_USER:-} ]]; then
            timeout 180s runuser -u "$SUDO_USER" -- cat -- "$incoming/$file" > "$work/$file"
        else
            timeout 180s cat -- "$incoming/$file" > "$work/$file"
        fi || fail "Missing or unreadable upload: $file."
        [[ -s $work/$file ]] || fail "Empty upload: $file."
    done
    log "Verifying the signed upload for $sha."
    (
        cd -- "$work"
        ssh-keygen -Y verify -f "$cd_dir/allowed_signers" -I python-deploy \
            -n teaching-aid-python-deploy -s SHA256SUMS.sig < SHA256SUMS >/dev/null &&
        sha256sum -- "$archive" compose.yaml deploy.sh allowed-versions | cmp -s -- SHA256SUMS -
    ) || fail "The signed upload failed signature or checksum verification."

    # Under flock, reject a signed but stale upload even after a long queue wait.
    grep -Fxq -- "$previous" "$work/allowed-versions" ||
        fail "The deployed version is not an ancestor of this candidate."
    if ! cmp -s -- "$work/deploy.sh" "$cd_dir/deploy.sh" ||
        ! cmp -s -- "$work/compose.yaml" "$cd_dir/release-compose.yaml"; then
        fail "The uploaded script or Compose template differs from the operator-approved version."
    fi
    gzip -t -- "$work/$archive" || fail "Image archive failed gzip verification."

    if [[ $sha != "$previous" ]]; then
        log "Loading $image_name:$sha from the local archive."
        timeout 240s "${docker[@]}" image load --input "$work/$archive"
        [[ $(image_id "$previous") == "$previous_id" ]] ||
            fail "The archive changed the rollback image tag. Investigate the local Docker image store."
    fi
fi

candidate_id=$(image_id "$sha") || fail "Target image $sha is missing locally."
if [[ ! -f $state_file ]]; then
    write_version "$previous" "$previous_id"
fi
log "Updating $project/$service from $previous to $sha."
rollback_needed=true
apply_version "$sha" up --detach --no-deps --no-build --pull never "$service"
wait_healthy "$candidate_id" || fail "The candidate failed the health checks."
write_version "$sha" "$candidate_id"
rollback_needed=false
log "Deployment verified for $sha (Docker healthy and /health HTTP 200)."
