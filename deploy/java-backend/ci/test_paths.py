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
            (".github/workflows/deploy-java.yml", (True, False)),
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

    def test_java_release_chain(self):
        jobs = workflow("java-image")["jobs"]
        gate = jobs["check-java-scope"]
        self.assertEqual(gate["needs"], "publish")
        for required in ("vars.JAVA_CD_ENABLED == 'true'", "github.event_name == 'push'",
                         "needs.publish.outputs.sha == github.sha", "needs.publish.outputs.digest != ''"):
            self.assertIn(required, gate["if"])
        job = jobs["deploy"]
        self.assertEqual(job["needs"], ["publish", "check-java-scope"])
        names = {"JAVA_DEPLOY_" + suffix for suffix in (
            "HOST", "PORT", "USER", "KNOWN_HOSTS", "SSH_PRIVATE_KEY", "SIGNING_PRIVATE_KEY")}
        self.assertEqual(job["secrets"], {name: "${{ secrets." + name + " }}" for name in names})
        for name in names:
            self.assertIn("secrets." + name + " != ''", gate["steps"][0]["env"]["EXPOSED"])
        self.assertEqual(job["uses"], "./.github/workflows/deploy-java.yml")
        cd = workflow("deploy-java")
        self.assertEqual(list(cd["on"]), ["workflow_call"])
        self.assertEqual(cd["on"]["workflow_call"]["secrets"],
                         {name: {"required": "true"} for name in names})
        release = cd["jobs"]["release"]
        self.assertNotIn("environment", job)
        self.assertNotIn("environment", gate)
        ready = release["steps"][0]["env"]
        self.assertEqual(set(ready), {"READY"})
        self.assertEqual(set(re.findall(r"secrets[.](JAVA_DEPLOY_\w+) != ''", ready["READY"])), names)
        self.assertEqual(ready["READY"].count("&&"), len(names) - 1)
        signing = next(step for step in release["steps"] if step.get("name") == "Sign deployment manifest")
        self.assertEqual(signing["env"], {
            "JAVA_DEPLOY_SIGNING_PRIVATE_KEY": "${{ secrets.JAVA_DEPLOY_SIGNING_PRIVATE_KEY }}"})
        self.assertEqual(release["needs"], "authorize")
        self.assertEqual(release["environment"], "java-production")
        self.assertEqual(release["permissions"], {"contents": "read", "packages": "read"})
        self.assertEqual(release["concurrency"]["cancel-in-progress"], "false")
        self.assertNotIn("environment", cd["jobs"]["authorize"])

    def test_deploy_and_publish(self):
        deploy = workflow("deploy-python")
        self.assertEqual(deploy["on"]["workflow_run"]["workflows"], ["Python image"])
        self.assertIn(".github/workflows/python-image.yml", deploy["jobs"]["check-secret-scope"]["if"])
        java = workflow("java-image")
        self.assertEqual(java["permissions"], {"contents": "read"})
        self.assertEqual(java["jobs"]["smoke"]["needs"], "verify")
        job = java["jobs"]["publish"]
        self.assertEqual(job["needs"], "smoke")
        self.assertEqual(job["permissions"], {"actions": "read", "contents": "read", "packages": "write"})
        self.assertEqual(job["if"], "github.event_name == 'push' && "
                         "github.repository == 'nanxun00/TeachingAidSystem' && github.ref == 'refs/heads/main'")

    def test_java_identity_binding(self):
        cd = workflow("deploy-java")
        self.assertEqual(list(cd["on"]), ["workflow_call"])
        authorize = cd["jobs"]["authorize"]["steps"][0]["run"]
        for required in ('"$GITHUB_REPOSITORY" == nanxun00/TeachingAidSystem',
                         '"$GITHUB_REPOSITORY_ID" == "1460018098"',
                         '"$GITHUB_REF" == refs/heads/main',
                         '"$GITHUB_WORKFLOW_REF" == "$GITHUB_REPOSITORY/.github/workflows/java-image.yml@refs/heads/main"',
                         '"$ENABLED" == true',
                         '.name == "java-production"',
                         '.deployment_branch_policy.custom_branch_policies == true',
                         '.total_count == 1',
                         '.branch_policies[0].name == "main"',
                         '.branch_policies[0].type == "branch"'):
            self.assertIn(required, authorize)
        self.assertNotIn("required_reviewers", authorize)
        self.assertNotIn("prevent_self_review", authorize)
        release = cd["jobs"]["release"]
        self.assertEqual(release["env"]["JAVA_CD_ENABLED"], "${{ vars.JAVA_CD_ENABLED }}")
        steps = {step.get("name"): step for step in release["steps"]}
        self.assertIn('test "$JAVA_CD_ENABLED" = true',
                      steps["Verify main ancestry and export the exact published image"]["run"])
        self.assertIn('test "$JAVA_CD_ENABLED" = true',
                      steps["Recheck Java changes before delivery"]["run"])
        for step in release["steps"]:
            self.assertNotIn("pull_request", step.get("if", ""))
        self.assertNotIn("environment", cd["jobs"]["authorize"])


if __name__ == "__main__":
    unittest.main()
