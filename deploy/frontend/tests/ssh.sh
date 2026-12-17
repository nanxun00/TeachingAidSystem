#!/usr/bin/env bash
# Run SSH, sudo and SSHSIG with disposable identities and no access to the host Docker socket.
set -euo pipefail
cd "$(dirname "$0")/.."
tag="vue-ssh-test:$(openssl rand -hex 8)"
trap 'docker image rm "$tag" >/dev/null 2>&1 || true' EXIT
docker build --tag "$tag" - <<'DOCKER'
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
 && apt-get -o Acquire::Retries=2 -o Acquire::https::Timeout=20 update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends openssh-server sudo \
 && rm -f /etc/ssh/ssh_host_* \
 && ln -s /usr/local/bin/python3 /usr/bin/python3
DOCKER
tar -cf - cd/{receive,deploy.sh,protocol.py,engine.py,image.py,runner.py,vue.sudoers,gateway.locations.conf} \
  compose.yaml tests/{test_cd.py,ssh_fixture.py} |
  docker run --network none --rm -i "$tag" sh -ec \
    'mkdir /fixture; cd /fixture; tar -xf -; python3 -B tests/ssh_fixture.py'
