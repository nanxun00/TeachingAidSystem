#!/usr/bin/env bash
# Provision only a throwaway container. No host SSH keys, mounts, ports or Docker socket.
set -euo pipefail
cd "$(dirname "$0")/.."
tag="java-ssh-test:$(openssl rand -hex 8)"
docker build -t "$tag" - <<'DOCKER'
FROM python:3.12-slim
RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources && apt-get -o Acquire::Retries=0 -o Acquire::https::Timeout=12 update && DEBIAN_FRONTEND=noninteractive apt-get -o Acquire::Retries=0 install -y --no-install-recommends openssh-server sudo && rm /etc/ssh/ssh_host_* && ln -s /usr/local/bin/python3 /usr/bin/python3
DOCKER
trap 'docker image rm "$tag"' EXIT
tar -cf - cd/{receive,deploy.sh,protocol.py,engine.py,image.py,database.py,database.sql,database.baseline,runner.py,java.sudoers} \
  admin.py compose.yaml tests/{test_cd.py,ssh_fixture.py} |
  docker run --network none --rm -i "$tag" sh -ec \
    'mkdir /fixture; cd /fixture; tar --no-same-owner -xf -; chmod -R go-w cd compose.yaml; python3 -B tests/ssh_fixture.py'
