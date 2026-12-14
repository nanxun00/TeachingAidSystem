#!/usr/bin/env bash
set -euo pipefail
root=$PWD
guard=$root/.github/scripts/check-version.sh
workflow=.github/workflows/python-image.yml
grep -qx '  workflow_dispatch:' "$workflow"
grep -q "github.ref == 'refs/heads/main'" "$workflow"
# Keep the push filter and the freshness guard in sync.
diff -u <(sed -n "s/^      - '\(.*\)'$/\1/p" "$workflow") \
  <(sed -n "/^  java)/q; s/^      '\(.*\)'$/\1/p" "$guard")

tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
git init -q -b main "$tmp"
cd "$tmp"
git remote add origin "$tmp"
# Synthetic DAG in a disposable fixture. No workspace refs or Git identity needed.
snapshot() {
  git fast-import --quiet <<EOF
commit refs/heads/$1
committer Fixture <fixture@example.invalid> 1000000000 +0000
data 1
x
${3:+from $3
}M 100644 inline $2
data 1
x

EOF
  git rev-parse "$1"
}
check() {
  local actual
  actual=$(bash "$guard" "$1" "$2" 2>"$tmp/check.log") || { cat "$tmp/check.log"; exit 1; }
  [[ $actual == "current=$3" ]] || { echo "Unexpected $1 verdict for $2" >&2; exit 1; }
}
a=$(snapshot main python-service/app/main.py)
check python "$a" true
tip=$a
for path in java-backend/pom.xml frontend/src/App.vue docs/guide.md python-service/README.md .github/workflows/java-ci.yml; do
  tip=$(snapshot main "$path" "$tip")
  check python "$a" true
done
check java "$a" false
outside=$(snapshot topic topic.txt "$a")
if bash "$guard" python "$outside" 2>/dev/null; then exit 1; fi
for path in python-service/app/sub/api.py python-service/uv.lock python-service/Dockerfile \
  .github/workflows/python-image.yml .github/workflows/deploy-python.yml \
  deploy/python-service/deploy.sh .github/scripts/deploy-python.sh .gitattributes; do
  old=$tip
  tip=$(snapshot main "$path" "$old")
  check python "$old" false
  check python "$tip" true
done
# Reproduce the server's signed allow-list check for out-of-order jobs.
git rev-list "$old" > allowed-versions
grep -Fxq "$a" allowed-versions
if grep -Fxq "$tip" allowed-versions; then exit 1; fi
echo 'PASS service filters, manual trigger, ancestry and queued releases'
