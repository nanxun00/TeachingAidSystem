"""Digest preserving, single-platform image transport; never extract uploaded tar paths."""
import hashlib
import io
import json
import re
import struct
import tarfile

from protocol import DIGEST, IMAGE, LIMITS, SOURCE, canonical, require

OCI = "application/vnd.oci.image."
DOCKER = "application/vnd.docker.distribution.manifest.v2+json"
TYPES = (OCI + "manifest.v1+json", DOCKER)


def digest(raw):
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def descriptors(raw, expected):
    require(digest(raw) == expected, "registry manifest digest mismatch")
    doc = json.loads(raw)
    require(doc["schemaVersion"] == 2 and doc["mediaType"] in TYPES and 0 < len(doc["layers"]) <= 128,
            "expected one OCI or Docker image")
    entries = [doc["config"], *doc["layers"]]
    for entry in entries:
        require(re.fullmatch(DIGEST, entry["digest"]) and type(entry["size"]) is int
                and entry["size"] > 0 and not ({"urls", "data"} & entry.keys()), "invalid descriptor")
    require(entries[0]["size"] <= 2 << 20 and sum(x["size"] for x in entries) <= LIMITS["image.pack"],
            "oversize image")
    return entries


def check_config(raw, sha):
    config = json.loads(raw)
    labels = config["config"]["Labels"]
    require(config["os"] == "linux" and config["architecture"] == "amd64"
            and labels["org.opencontainers.image.source"] == SOURCE
            and labels["org.opencontainers.image.revision"] == sha
            and labels["org.opencontainers.image.version"] == sha
            and labels["org.opencontainers.image.title"] == "teaching-aid-java"
            and config["config"]["User"] == "10001:10001", "wrong image identity")
    return config["created"]


def pack(path, raw, expected, sha, fetch):
    """fetch(digest) returns a context manager for one unmodified registry blob."""
    require(0 < len(raw) <= 1 << 20, "manifest too large")
    with path.open("xb") as out:
        out.write(struct.pack(">I", len(raw)) + raw)
        for index, entry in enumerate(descriptors(raw, expected)):
            h = hashlib.sha256()
            left = entry["size"]
            with fetch(entry["digest"]) as stream:
                while left:
                    chunk = stream.read(min(1 << 20, left))
                    require(chunk, "incomplete registry response")
                    h.update(chunk)
                    out.write(chunk)
                    left -= len(chunk)
                require(not stream.read(1) and "sha256:" + h.hexdigest() == entry["digest"], "bad blob")
            if index == 0:
                with path.open("rb") as src:
                    out.flush()
                    src.seek(4 + len(raw))
                    created = check_config(src.read(entry["size"]), sha)
    require(path.stat().st_size <= LIMITS["image.pack"], "image too large")
    return created


def oci_archive(folder, manifest, output):
    """Generate only fixed OCI paths from checked hashes. No user-provided archive names."""
    expected = manifest["image_digest"]
    sha = manifest["commit_sha"]
    with (folder / "image.pack").open("rb") as src, tarfile.open(output, "x") as tar:
        size, = struct.unpack(">I", src.read(4))
        require(0 < size <= 1 << 20, "bad manifest size")
        raw = src.read(size)
        entries = descriptors(raw, expected)
        desc = dict(mediaType=json.loads(raw)["mediaType"], digest=expected, size=size,
                    annotations={"io.containerd.image.name": f"{IMAGE}:{sha}",
                                 "org.opencontainers.image.ref.name": sha})

        def add(name, data):
            item = tarfile.TarInfo(name)
            item.size = len(data)
            tar.addfile(item, io.BytesIO(data))

        add("oci-layout", canonical({"imageLayoutVersion": "1.0.0"}))
        add("index.json", canonical({"schemaVersion": 2, "manifests": [desc]}))
        add("blobs/sha256/" + expected[7:], raw)
        # Classic Docker needs its own manifest pointing at the SAME validated blobs.
        names = ["blobs/sha256/" + entry["digest"][7:] for entry in entries]
        add("manifest.json", canonical([dict(Config=names[0], Layers=names[1:],
                                             RepoTags=[f"{IMAGE}:{sha}"])]))
        seen = set()
        for i, entry in enumerate(entries):
            start = src.tell()
            h = hashlib.sha256()
            left = entry["size"]
            while left:
                chunk = src.read(min(1 << 20, left))
                require(chunk, "incomplete image")
                left -= len(chunk)
                h.update(chunk)
            require("sha256:" + h.hexdigest() == entry["digest"], "image blob digest mismatch")
            if i == 0:
                src.seek(start)
                config = src.read(entry["size"])
                require(check_config(config, sha) == manifest["build_time"], "build time mismatch")
                rootfs = json.loads(config)["rootfs"]
                layers = rootfs["diff_ids"]
                require(rootfs["type"] == "layers" and isinstance(layers, list)
                        and len(layers) == len(entries) - 1
                        and all(re.fullmatch(DIGEST, layer) for layer in layers), "invalid layer identities")
            if entry["digest"] not in seen:
                src.seek(start)
                item = tarfile.TarInfo("blobs/sha256/" + h.hexdigest())
                item.size = entry["size"]
                tar.addfile(item, src)
                seen.add(entry["digest"])
        require(not src.read(1), "unexpected image data")
        return entries[0]["digest"], layers
