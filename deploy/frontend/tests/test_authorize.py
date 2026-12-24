"""Exercise the actual Vue authorize step with isolated GitHub API responses."""

import copy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import textwrap
import unittest


WORKFLOW = Path(__file__).resolve().parents[3] / ".github/workflows/deploy-vue.yml"
REPO = "nanxun00/TeachingAidSystem"
SHA = "a" * 40


class AuthorizationTests(unittest.TestCase):
    def setUp(self):
        # The preflight runs before checkout, so keep its shell in the workflow.
        authorize = WORKFLOW.read_text().split("\n  authorize:\n", 1)[1].split(
            "\n  release:\n", 1
        )[0]
        self.script = textwrap.dedent(authorize.split("        run: |\n", 1)[1])
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        mock = Path(self.directory.name) / "gh"
        mock.write_text(
            """#!/usr/bin/env bash
set -eu
[[ $# == 2 && "$1" == api ]]
case "$2" in
  "repos/$GITHUB_REPOSITORY/environments/vue-production")
    [[ "${API_FAILURE:-}" != environment ]] || exit 1
    printf '%s\\n' "$ENVIRONMENT_RESPONSE" ;;
  "repos/$GITHUB_REPOSITORY/environments/vue-production/deployment-branch-policies")
    [[ "${API_FAILURE:-}" != branches ]] || exit 1
    printf '%s\\n' "$BRANCH_RESPONSE" ;;
  *) exit 1 ;;
esac
"""
        )
        mock.chmod(0o700)
        self.environment = {
            "name": "vue-production",
            "deployment_branch_policy": {
                "custom_branch_policies": True,
                "protected_branches": False,
            },
            "protection_rules": [{"type": "branch_policy"}],
        }
        self.branches = {
            "total_count": 1,
            "branch_policies": [{"name": "main", "type": "branch"}],
        }
        self.caller = {
            "ENABLED": "true",
            "GITHUB_EVENT_NAME": "push",
            "GITHUB_REPOSITORY": REPO,
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_WORKFLOW_REF": f"{REPO}/.github/workflows/vue-image.yml@refs/heads/main",
            "GITHUB_WORKFLOW_SHA": SHA,
            "GITHUB_SHA": SHA,
            "RELEASE_SHA": SHA,
            "RELEASE_DIGEST": "sha256:" + "b" * 64,
        }

    def check(self, expected=None, *, environment=None, branches=None, **overrides):
        env = {
            **os.environ,
            **self.caller,
            "PATH": self.directory.name + os.pathsep + os.environ["PATH"],
            "ENVIRONMENT_RESPONSE": json.dumps(
                self.environment if environment is None else environment
            ),
            "BRANCH_RESPONSE": json.dumps(
                self.branches if branches is None else branches
            ),
            "API_FAILURE": "",
            **overrides,
        }
        result = subprocess.run(
            ["bash"], input=self.script, text=True, capture_output=True, env=env, timeout=10
        )
        if expected is None:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("::error::", result.stderr)
            self.assertIn(expected, result.stderr)

    def test_main_only_without_reviewers(self):
        self.check()

    def test_reviewer_presence_and_self_review_are_optional(self):
        for self_review in (True, False, None):
            with self.subTest(self_review=self_review):
                environment = copy.deepcopy(self.environment)
                environment["protection_rules"].append({
                    "type": "required_reviewers",
                    "prevent_self_review": self_review,
                    "reviewers": [{"type": "User"}],
                })
                self.check(environment=environment)
        environment = copy.deepcopy(self.environment)
        del environment["protection_rules"]
        self.check(environment=environment)

    def test_reject_untrusted_caller(self):
        for key, value, expected in (
            ("ENABLED", "false", "VUE_CD_ENABLED"),
            ("GITHUB_EVENT_NAME", "pull_request", "requires a push"),
            ("GITHUB_EVENT_NAME", "workflow_dispatch", "requires a push"),
            ("GITHUB_REPOSITORY", "fork/TeachingAidSystem", "Unexpected repository"),
            ("GITHUB_REF", "refs/heads/topic", "refs/heads/main"),
            ("GITHUB_REF", "refs/tags/main", "refs/heads/main"),
            ("GITHUB_WORKFLOW_REF", f"{REPO}/.github/workflows/other.yml@refs/heads/main",
             "Expected vue-image.yml"),
            ("GITHUB_WORKFLOW_SHA", "c" * 40, "Caller workflow SHA"),
            ("RELEASE_SHA", "c" * 40, "Release SHA differs"),
            ("RELEASE_DIGEST", "latest", "Invalid release digest"),
        ):
            with self.subTest(key=key, value=value):
                self.check(expected, **{key: value})
        self.check("Invalid release SHA", GITHUB_SHA="invalid",
                   GITHUB_WORKFLOW_SHA="invalid", RELEASE_SHA="invalid")

    def test_reject_missing_or_unrestricted_environment(self):
        self.check("Cannot read", API_FAILURE="environment")
        self.check("Unexpected environment name.", environment={"name": "other"})
        for policy in (
            None,
            {"custom_branch_policies": False, "protected_branches": False},
            {"custom_branch_policies": False, "protected_branches": True},
            {"custom_branch_policies": True, "protected_branches": True},
        ):
            with self.subTest(policy=policy):
                self.check("Selected branches", environment={
                    **self.environment, "deployment_branch_policy": policy
                })

    def test_reject_wrong_branch_policy(self):
        self.check("Cannot list", API_FAILURE="branches")
        for branches, message in (
            ({"total_count": 0, "branch_policies": []}, "exactly one"),
            ({"total_count": 2, "branch_policies": [
                {"name": "main", "type": "branch"}, {"name": "topic", "type": "branch"}
            ]}, "exactly one"),
            ({"total_count": 1, "branch_policies": [
                {"name": "main", "type": "branch"}, {"name": "topic", "type": "branch"}
            ]}, "exactly one"),
            ({"total_count": 1, "branch_policies": [{"name": "*", "type": "branch"}]},
             "match main exactly"),
            ({"total_count": 1, "branch_policies": [{"name": "main", "type": "tag"}]},
             "Expected a branch rule"),
            ({"total_count": 1, "branch_policies": [{"name": "main"}]},
             "Expected a branch rule"),
        ):
            with self.subTest(branches=branches):
                self.check(message, branches=branches)
