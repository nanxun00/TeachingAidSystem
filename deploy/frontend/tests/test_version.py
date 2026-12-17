"""Exercise the deploy version guard against a disposable Git history."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

CHECK = Path(__file__).resolve().parents[1] / "cd/check-version.sh"


class VersionTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name) / "repo"
        self.repo.mkdir()
        self.git("init", "-b", "main")
        self.git("config", "user.email", "vue-fixture@example.invalid")
        self.git("config", "user.name", "Vue fixture")
        self.base = self.commit("frontend/a.ts", "base")
        self.git("remote", "add", "origin", str(self.repo))

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, text=True,
                                       stderr=subprocess.PIPE, timeout=15).strip()

    def commit(self, name, content):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        self.git("add", name)
        self.git("commit", "-m", content)
        return self.git("rev-parse", "HEAD")

    def check(self, sha):
        return subprocess.run(["bash", str(CHECK), sha], cwd=self.repo,
                              capture_output=True, timeout=20).returncode

    def test_unrelated_main_change_keeps_candidate_current(self):
        self.commit("deploy/java-backend/Dockerfile", "unrelated")
        self.assertEqual(self.check(self.base), 0)

    def test_newer_vue_change_blocks_even_after_revert(self):
        self.commit("frontend/a.ts", "new")
        self.assertNotEqual(self.check(self.base), 0)
        latest = self.commit("frontend/a.ts", "base")
        self.assertNotEqual(self.check(self.base), 0)
        self.assertEqual(self.check(latest), 0)

    def test_side_commit_on_main_history_is_not_first_parent(self):
        self.git("switch", "-c", "topic")
        side = self.commit("frontend/a.ts", "topic")
        self.git("switch", "main")
        self.git("merge", "--no-ff", "--no-edit", "topic")
        self.assertNotEqual(self.check(side), 0)
