#!/usr/bin/env bash
# Run from java-backend.
# Also serves the Wrapper's wget call during Docker bootstrap only.
set -euo pipefail

properties=.mvn/wrapper/maven-wrapper.properties
url=$(sed -n 's/^distributionUrl=//p' "$properties" | tr -d '\r')
sha=$(sed -n 's/^distributionSha256Sum=//p' "$properties" | tr -d '\r')

if [[ ! $url =~ ^https://repo\.maven\.apache\.org/maven2/org/apache/maven/apache-maven/([0-9.]+)/apache-maven-([0-9.]+)-bin\.zip$ ]]; then
    echo 'Invalid Maven distribution URL' >&2
    exit 1
fi

version="${BASH_REMATCH[1]}"
filename_version="${BASH_REMATCH[2]}"
major="${version%%.*}"

if [[ "$version" != "$filename_version" ]]; then
    echo 'Maven distribution version mismatch' >&2
    exit 1
fi

if [[ ! $sha =~ ^[0-9a-f]{64}$ ]]; then
    echo 'Invalid or missing SHA256 pin' >&2
    exit 1
fi

verify_zip() {
    printf '%s  %s\n' "$sha" "$1" | sha256sum --check -
}

if [[ $# == 2 && $1 == --prefetch ]]; then
    mkdir -p "$2"
    dest=$2/maven.zip

    if [[ -f "$dest" ]]; then
        echo 'Checking cached Maven ZIP'

        if verify_zip "$dest"; then
            echo 'Using verified cached Maven ZIP'
            exit 0
        fi

        echo 'Invalid cached ZIP; removing it'
        rm -f -- "$dest"
    fi

elif [[ $# == 3 && $1 == "$url" && $2 == -O ]]; then
    dest=$3

    if [[ -f /prefetch/maven.zip ]]; then
        echo 'Using runner-provided Maven ZIP'
        verify_zip /prefetch/maven.zip
        cp /prefetch/maven.zip "$dest"
        exit 0
    fi
else
    echo 'Unexpected Maven distribution download arguments' >&2
    exit 2
fi

sources=(
    "$url"
    "${url/repo.maven.apache.org/repo1.maven.org}"
    "https://archive.apache.org/dist/maven/maven-${major}/${version}/binaries/apache-maven-${version}-bin.zip"
)

tmp=$(mktemp "${dest}.XXXXXX")
trap 'rm -f -- "$tmp"' EXIT

for source in "${sources[@]}"; do
    echo "Downloading $source"

    if curl --disable --fail --silent --show-error \
        --proto '=https' \
        --connect-timeout 10 \
        --max-time 300 \
        --retry 2 \
        --retry-max-time 600 \
        --write-out 'HTTP %{http_code}, %{size_download} bytes\n' \
        --output "$tmp" "$source"; then

        verify_zip "$tmp"
        mv -- "$tmp" "$dest"

        echo 'Maven distribution downloaded and verified'
        exit 0
    fi
done

echo 'Maven distribution unavailable from all configured endpoints' >&2
exit 1
