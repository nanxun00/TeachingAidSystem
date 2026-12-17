#!/usr/bin/env bash
# Run at the repository root with complete history. Only a current first-parent Vue release can deploy.
set -euo pipefail
sha=$1
[[ $sha =~ ^[0-9a-f]{40}$ ]]
git fetch --no-tags origin refs/heads/main
tip=$(git rev-parse --verify FETCH_HEAD)
git merge-base --is-ancestor "$sha" "$tip"
git rev-list --first-parent "$tip" | grep -Fx "$sha" > /dev/null
change=$(git --glob-pathspecs log --first-parent -1 --format=%H "$sha..$tip" --   'frontend/**' 'deploy/frontend/**' 'docs/development/eslint-baseline.json'   '.github/workflows/vue-ci.yml' '.github/workflows/vue-image.yml' '.github/workflows/deploy-vue.yml' '.gitattributes')
if [[ -n $change ]]; then
  echo "Vue candidate $sha superseded by $change" >&2
  exit 1
fi
