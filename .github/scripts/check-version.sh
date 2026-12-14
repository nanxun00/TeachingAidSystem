#!/usr/bin/env bash
# Run from repository root, with full history. Git failures must never mean "current".
set -euo pipefail
service=$1
sha=$2
[[ $sha =~ ^[0-9a-f]{40}$ ]] || exit 1
case $service in
  python)
    paths=(
      'python-service/app/**'
      'python-service/tests/**'
      'python-service/Dockerfile'
      'python-service/.dockerignore'
      'python-service/.python-version'
      'python-service/uv.lock'
      'python-service/pyproject.toml'
      'deploy/python-service/**'
      '.github/workflows/python-service.yml'
      '.github/workflows/python-image.yml'
      '.github/workflows/deploy-python.yml'
      '.github/scripts/deploy-python.sh'
      '.github/scripts/test-deploy-python.sh'
      '.github/scripts/check-version.sh'
      '.github/scripts/test-version.sh'
      '.gitattributes'
    ) ;;
  java)
    paths=('java-backend/**' 'deploy/java-backend/**' '.github/workflows/java-*.yml'
      '.github/workflows/deploy-java.yml' '.github/scripts/*java*.sh'
      '.github/scripts/check-version.sh' '.github/scripts/test-version.sh' '.gitattributes') ;;
  *) exit 1 ;;
esac

git fetch --no-tags origin refs/heads/main
tip=$(git rev-parse --verify FETCH_HEAD)
git merge-base --is-ancestor "$sha" "$tip" || {
  echo 'Candidate is outside main history or history is incomplete.' >&2
  exit 1
}
# Include merges and changes later reverted. An unrelated newer commit is harmless.
change=$(git --glob-pathspecs log --first-parent -1 --format=%H "$sha..$tip" -- "${paths[@]}")
if [[ -n $change ]]; then
  echo "Skipping $sha superseded by $change for $service." >&2
  echo current=false
else
  echo current=true
fi
