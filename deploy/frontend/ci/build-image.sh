#!/usr/bin/env bash
set -euo pipefail

if [[ ${VUE_PUBLISH_REQUESTED:-false} == true ]]; then
  : "${VUE_RELEASE_CLIENT_ID:?Set VUE_RELEASE_CLIENT_ID before enabling Vue image publication}"
  export VITE_CLIENT_ID="$VUE_RELEASE_CLIENT_ID"
  export VITE_API_BASE_URL="${VUE_RELEASE_API_DOC_BASE_URL:-}"
  python3 - <<'PY'
import os
from urllib.parse import urlsplit

client_id = os.environ["VITE_CLIENT_ID"]
if (not client_id or any(c.isspace() for c in client_id)
        or client_id in {"ci-public", "local-container-demo", "vue-smoke-fixture"}):
    raise SystemExit("VUE_RELEASE_CLIENT_ID must be a real public client identifier")
value = os.environ["VITE_API_BASE_URL"]
if value:
    url = urlsplit(value)
    if (any(c.isspace() for c in value) or url.scheme != "https" or not url.hostname
            or url.username is not None or url.password is not None or url.query or url.fragment
            or url.hostname.endswith((".invalid", ".localhost"))
            or url.hostname == "localhost"):
        raise SystemExit("VUE_RELEASE_API_DOC_BASE_URL must be an approved public HTTPS base URL")
    # Accessing port rejects malformed values.
    _ = url.port
PY
else
  export VITE_CLIENT_ID=vue-smoke-fixture
  export VITE_API_BASE_URL=
fi

config_hash=$(printf '%s\0' / /api false false "$VITE_CLIENT_ID" "$VITE_API_BASE_URL" "${VITE_LOGIN_PUBLIC_KEY:-}" | sha256sum)
config_hash=${config_hash%% *}

docker buildx build --platform linux/amd64 --load --provenance=false \
  --file deploy/frontend/Dockerfile --tag "$VUE_CANDIDATE_IMAGE" \
  --build-arg VITE_CLIENT_ID --build-arg VITE_LOGIN_PUBLIC_KEY --build-arg VITE_API_BASE_URL \
  --label "org.opencontainers.image.source=$GITHUB_SERVER_URL/$GITHUB_REPOSITORY" \
  --label "org.opencontainers.image.revision=$GITHUB_SHA" \
  --label "io.teaching-aid.vue.configuration-sha256=$config_hash" .

printf 'configuration=%s\n' "$config_hash" >> "$GITHUB_OUTPUT"
