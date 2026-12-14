"""Local path regression tests with PyYAML. Supports the glob subset used by these workflows."""
import re
import unittest
from pathlib import Path

import yaml


def workflow(name):
    path = Path(__file__).resolve().parents[3] / ".github/workflows" / (name + ".yml")
    return yaml.load(path.read_text(), Loader=yaml.BaseLoader)


def matches(paths, filename):
    selected = False
    for item in paths:
        pattern = re.escape(item.lstrip("!")).replace(r"\*\*/", "(?:.*/)?")
        pattern = pattern.replace(r"\*\*", ".*").replace(r"\*", "[^/]*")
        if re.fullmatch(pattern, filename):
            selected = not item.startswith("!")
    return selected


class TriggerTests(unittest.TestCase):
    def test_paths(self):
        java = workflow("java-image")["on"]
        python = workflow("python-image")["on"]
        self.assertEqual(java["pull_request"], java["push"])
        for trigger in (java, python):
            self.assertEqual(trigger["push"]["branches"], ["main"])
            self.assertIn("workflow_dispatch", trigger)
        for path, expected in (
            ("java-backend/pom.xml", (True, False)),
            ("java-backend/continew-server/src/main/java/App.java", (True, False)),
            ("deploy/java-backend/ci/empty-views.sql", (True, False)),
            ("deploy/java-backend/Dockerfile", (True, False)),
            (".github/workflows/java-image.yml", (True, False)),
            (".github/workflows/java-ci.yml", (True, False)),
            (".github/scripts/smoke-java.sh", (True, False)),
            ("python-service/app/main.py", (False, True)),
            ("deploy/python-service/compose.yaml", (False, True)),
            (".github/workflows/python-image.yml", (False, True)),
            ("README.md", (False, False)),
            ("docs/development/java-ci.md", (False, False)),
            ("java-backend/style/STYLE.md", (False, False)),
            (".gitattributes", (True, True)),
        ):
            with self.subTest(path=path):
                self.assertEqual(tuple(matches(t["push"]["paths"], path) for t in (java, python)), expected)

    def test_deploy_and_publish(self):
        deploy = workflow("deploy-python")
        self.assertEqual(deploy["on"]["workflow_run"]["workflows"], ["Python image"])
        self.assertIn(".github/workflows/python-image.yml", deploy["jobs"]["check-secret-scope"]["if"])
        java = workflow("java-image")
        self.assertEqual(java["permissions"], {"contents": "read"})
        self.assertEqual(java["jobs"]["smoke"]["needs"], "verify")
        job = java["jobs"]["publish"]
        self.assertEqual(job["needs"], "smoke")
        self.assertEqual(job["permissions"], {"contents": "read", "packages": "write"})
        self.assertEqual(job["if"], "github.event_name == 'push' && "
                         "github.repository == 'nanxun00/TeachingAidSystem' && github.ref == 'refs/heads/main'")


if __name__ == "__main__":
    unittest.main()
