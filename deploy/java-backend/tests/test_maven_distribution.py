"""Exercise the Runner prefetcher offline without changing the project Wrapper."""
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "ci/maven-distribution.sh"
URL = "https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.16/apache-maven-3.9.16-bin.zip"
SHA = hashlib.sha256(b"fixture").hexdigest()


class DistributionTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.properties = self.root / ".mvn/wrapper/maven-wrapper.properties"
        self.properties.parent.mkdir(parents=True)
        curl = self.root / "curl"
        curl.write_text("""#!/bin/bash
set -eu
url=${!#}
echo "$url" >> calls
while [[ $1 != --output ]]; do shift; done
case "$MODE:$url" in
    down:*|fallback:https://repo.maven.apache.org/*) exit 22 ;;
    archive:https://repo.maven.apache.org/*|archive:https://repo1.maven.org/*) exit 22 ;;
    corrupt:*) printf corrupt > "$2" ;;
    *) printf fixture > "$2" ;;
esac
""")
        curl.chmod(0o700)

    def prefetch(self, mode, url=URL, sha=SHA):
        self.properties.write_text(f"distributionUrl={url}\ndistributionSha256Sum={sha}\n")
        return subprocess.run(["bash", SCRIPT, "--prefetch", self.root], cwd=self.root,
                              env={"PATH": f"{self.root}:{os.environ['PATH']}", "MODE": mode},
                              capture_output=True).returncode

    def test_primary(self):
        self.assertEqual(self.prefetch("ok"), 0)
        self.assertEqual((self.root / "calls").read_text().splitlines(), [URL])

    def test_fallback(self):
        self.assertEqual(self.prefetch("fallback"), 0)
        self.assertEqual((self.root / "calls").read_text().splitlines(),
                         [URL, URL.replace("repo.maven.apache.org", "repo1.maven.org")])

    def test_unavailable(self):
        self.assertNotEqual(self.prefetch("down"), 0)
        self.assertEqual(len((self.root / "calls").read_text().splitlines()), 3)

    def test_bad_checksum_stops_before_fallback(self):
        self.assertNotEqual(self.prefetch("corrupt"), 0)
        self.assertEqual((self.root / "calls").read_text().splitlines(), [URL])

    def test_reject_unpinned_or_insecure_download(self):
        self.assertNotEqual(self.prefetch("ok", sha=""), 0)
        self.assertNotEqual(self.prefetch("ok", url=URL.replace("https:", "http:")), 0)
        self.assertFalse((self.root / "calls").exists())

    def test_valid_cache(self):
        (self.root / "maven.zip").write_bytes(b"fixture")

        self.assertEqual(self.prefetch("down"), 0)
        self.assertFalse((self.root / "calls").exists())

    def test_invalid_cache_is_replaced(self):
        (self.root / "maven.zip").write_bytes(b"corrupt")

        self.assertEqual(self.prefetch("ok"), 0)
        self.assertEqual(
            (self.root / "maven.zip").read_bytes(),
            b"fixture",
        )

    def test_failed_download_leaves_no_zip(self):
        self.assertNotEqual(self.prefetch("down"), 0)
        self.assertFalse((self.root / "maven.zip").exists())

    def test_apache_archive_fallback(self):
        self.assertEqual(self.prefetch("archive"), 0)
        self.assertEqual(
            (self.root / "calls").read_text().splitlines(),
            [
                URL,
                URL.replace("repo.maven.apache.org", "repo1.maven.org"),
                "https://archive.apache.org/dist/maven/maven-3/3.9.16/binaries/apache-maven-3.9.16-bin.zip",
            ],
        )

if __name__ == "__main__":
    unittest.main()
