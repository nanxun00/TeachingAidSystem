"""Check the exact registry manifest and blobs in a Docker OCI save archive."""
import gzip
import hashlib
import json
import re
import tarfile

from protocol import DIGEST, IMAGE, SOURCE, require

TYPES = ("application/vnd.oci.image.manifest.v1+json",
         "application/vnd.docker.distribution.manifest.v2+json")
BLOB = re.compile(r"blobs/sha256/[a-f0-9]{64}")
MAX_ARCHIVE = 256 << 20


def decompress(source, target):
    with gzip.open(source, "rb") as stream, target.open("xb") as out:
        remaining = MAX_ARCHIVE
        while block := stream.read(1 << 20):
            remaining -= len(block)
            require(remaining >= 0, "uncompressed archive exceeds limit")
            out.write(block)


def verify_archive(path, expected, sha):
    require(re.fullmatch(DIGEST, expected) and 0 < path.stat().st_size <= MAX_ARCHIVE,
            "invalid image archive size or digest")
    with tarfile.open(path, "r:") as archive:
        members = {}
        for item in archive:
            name = item.name.rstrip("/")
            if item.isdir() and name in ("blobs", "blobs/sha256"):
                continue
            require(item.isfile() and name not in members and len(members) < 260
                    and (name in {"oci-layout", "index.json", "manifest.json", "repositories"}
                         or BLOB.fullmatch(name)), "invalid archive member")
            members[name] = item

        def metadata(name):
            item = members[name]
            require(0 < item.size <= 2 << 20, "invalid metadata size")
            with archive.extractfile(item) as stream:
                return stream.read()

        def blob_name(digest):
            require(re.fullmatch(DIGEST, digest), "invalid blob digest")
            return "blobs/sha256/" + digest[7:]

        def verify_blob(descriptor):
            digest = descriptor["digest"]
            item = members[blob_name(digest)]
            require(item.size == descriptor["size"] and item.size > 0, "blob size mismatch")
            with archive.extractfile(item) as stream:
                require("sha256:" + hashlib.file_digest(stream, "sha256").hexdigest() == digest,
                        "blob digest mismatch")

        require(json.loads(metadata("oci-layout")) == {"imageLayoutVersion": "1.0.0"}, "bad OCI layout")
        index = json.loads(metadata("index.json"))
        entry, = index["manifests"]
        require(index["schemaVersion"] == 2 and entry["digest"] == expected, "wrong archived manifest")
        verify_blob(entry)
        manifest = json.loads(metadata(blob_name(expected)))
        require(manifest["schemaVersion"] == 2 and manifest["mediaType"] in TYPES
                and 0 < len(manifest["layers"]) <= 128, "expected single-platform image")
        for descriptor in (manifest["config"], *manifest["layers"]):
            verify_blob(descriptor)
        config = json.loads(metadata(blob_name(manifest["config"]["digest"])))
        labels = config["config"]["Labels"]
        require(config["os"] == "linux" and config["architecture"] == "amd64"
                and config["config"]["User"] == "101:101"
                and labels["org.opencontainers.image.source"] == SOURCE
                and labels["org.opencontainers.image.revision"] == sha
                and re.fullmatch("[a-f0-9]{64}", labels["io.teaching-aid.vue.configuration-sha256"]),
                "wrong image identity")
        legacy, = json.loads(metadata("manifest.json"))
        require(legacy["RepoTags"] == [f"{IMAGE}:{sha}"]
                and legacy["Config"] == blob_name(manifest["config"]["digest"])
                and legacy["Layers"] == [blob_name(layer["digest"]) for layer in manifest["layers"]],
                "unexpected save tags or layers")
        allowed = {"oci-layout", "index.json", "manifest.json", blob_name(expected),
                   blob_name(manifest["config"]["digest"]),
                   *(blob_name(layer["digest"]) for layer in manifest["layers"])}
        require(set(members) - {"repositories"} == allowed, "unexpected image blobs")
        layers = config["rootfs"]["diff_ids"]
        require(config["rootfs"]["type"] == "layers" and isinstance(layers, list)
                and len(layers) == len(manifest["layers"])
                and all(re.fullmatch(DIGEST, layer) for layer in layers), "invalid signed rootfs")
        return labels["io.teaching-aid.vue.configuration-sha256"], manifest["config"]["digest"], layers
