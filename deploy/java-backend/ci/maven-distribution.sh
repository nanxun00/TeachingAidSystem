#!/usr/bin/env bash
# Run from java-backend. Also serves the Wrapper's wget call during Docker bootstrap only.
set -euo pipefail

properties=.mvn/wrapper/maven-wrapper.properties
url=$(sed -n 's/^distributionUrl=//p' "$properties" | tr -d '\r')
sha=$(sed -n 's/^distributionSha256Sum=//p' "$properties" | tr -d '\r')
if [[ ! $url =~ ^https://repo\.maven\.apache\.org/maven2/org/apache/maven/apache-maven/([0-9.]+)/apache-maven-([0-9.]+)-bin\.zip$ ||
      ${BASH_REMATCH[1]} != "${BASH_REMATCH[2]}" || ! $sha =~ ^[0-9a-f]{64}$ ]]; then
    echo 'Invalid Maven distribution URL or missing SHA256 pin' >&2
    exit 1
fi

if [[ $# == 2 && $1 == --prefetch ]]; then
    dest=$2/maven.zip
elif [[ $# == 3 && $1 == "$url" && $2 == -O ]]; then
    dest=$3
    if [[ -f /prefetch/maven.zip ]]; then
        echo 'Using runner-provided Maven ZIP (Wrapper will verify SHA256)'
        cp /prefetch/maven.zip "$dest"
        exit 0
    fi
else
    echo 'Unexpected Maven distribution download arguments' >&2
    exit 2
fi

# Retry transient transport failures only. A mismatched checksum is terminal.
for source in "$url" "${url/repo.maven.apache.org/repo1.maven.org}"; do
    echo "Downloading $source"
    if curl --disable --fail --silent --show-error --proto '=https' \
        --connect-timeout 10 --max-time 90 --retry 2 --retry-max-time 120 \
        --write-out 'HTTP %{http_code}, %{size_download} bytes\n' --output "$dest" "$source"; then
        printf '%s  %s\n' "$sha" "$dest" | sha256sum --check -
        exit 0
    fi
done
echo 'Maven distribution unavailable from both Central endpoints' >&2
exit 1
