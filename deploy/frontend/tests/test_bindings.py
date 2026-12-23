"""Check required reusable-workflow bindings and safe presence diagnostics."""

import os
from pathlib import Path
import re
import subprocess
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[3]
CALLED = ROOT / ".github/workflows/deploy-vue.yml"
CALLER = ROOT / ".github/workflows/vue-image.yml"
NAMES = (
    "VUE_DEPLOY_HOST",
    "VUE_DEPLOY_PORT",
    "VUE_DEPLOY_KNOWN_HOSTS",
    "VUE_DEPLOY_SSH_PRIVATE_KEY",
    "VUE_DEPLOY_SIGNING_PRIVATE_KEY",
)


def step_block(text, name):
    """Extract one step up to the next YAML job or step."""
    step = text.split(f"      - name: {name}\n", 1)[1]
    return re.split(r"\n(?:      - |  [a-z-]+:\n)", step, maxsplit=1)[0]


class SecretBindingTests(unittest.TestCase):
    def setUp(self):
        self.called = CALLED.read_text()
        self.caller = CALLER.read_text()
        self.bindings = step_block(self.called, "Check vue-production bindings")
        self.scope = step_block(
            self.caller, "Reject deployment secrets outside vue-production"
        )

    def test_five_required_secrets_passed_explicitly_to_environment_job(self):
        declarations = self.called.split("  workflow_call:\n    secrets:\n", 1)[1].split(
            "    inputs:", 1
        )[0]
        declared = re.findall(r"^      (VUE_DEPLOY_[A-Z_]+):\n        required: true$", declarations, re.M)
        self.assertCountEqual(declared, NAMES)

        caller = self.caller.split("    uses: ./.github/workflows/deploy-vue.yml\n", 1)[1]
        forwarded = caller.split("    secrets:\n", 1)[1].split("    with:", 1)[0]
        pairs = re.findall(r"^      (VUE_DEPLOY_[A-Z_]+): \$\{\{ secrets\.([A-Z_]+) \}\}$", forwarded, re.M)
        self.assertCountEqual(pairs, [(name, name) for name in NAMES])

        release = self.called.split("\n  release:\n", 1)[1]
        self.assertIn("\n    environment: vue-production\n", release)
        self.assertNotIn("secrets: inherit", caller)
        for name in NAMES:
            self.assertIn(f"          {name}_PRESENT: ${{{{ secrets.{name} != '' }}}}", self.bindings)
            self.assertIn(f"          {name}_EXPOSED: ${{{{ secrets.{name} != '' }}}}", self.scope)
            # Only the actual signing or delivery step receives the secret value.
            self.assertIn(f"          {name}: ${{{{ secrets.{name} }}}}", release)

    def run_step(self, block, suffix, default, overrides=()):
        script = textwrap.dedent(block.split("        run: |\n", 1)[1])
        env = {**os.environ, **{f"{name}_{suffix}": default for name in NAMES}}
        env.update({f"{name}_{suffix}": "false" if default == "true" else "true"
                    for name in overrides})
        return subprocess.run(["bash"], input=script, env=env, text=True,
                              capture_output=True, timeout=10)

    def test_all_present_passes(self):
        result = self.run_step(self.bindings, "PRESENT", "true")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout + result.stderr, "")

    def test_each_missing_binding_reports_only_its_name(self):
        for name in NAMES:
            with self.subTest(name=name):
                result = self.run_step(self.bindings, "PRESENT", "true", [name])
                self.assertEqual(result.returncode, 1)
                self.assertEqual(
                    result.stdout,
                    f"::error::vue-production Secret {name} is missing or unavailable.\n",
                )
                self.assertEqual(result.stderr, "")

    def test_multiple_missing_bindings_are_all_reported(self):
        result = self.run_step(self.bindings, "PRESENT", "false")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(len(result.stdout.splitlines()), len(NAMES))
        for name in NAMES:
            self.assertIn(f"Secret {name} is missing or unavailable.", result.stdout)

    def test_any_secret_visible_outside_environment_is_rejected(self):
        result = self.run_step(self.scope, "EXPOSED", "false")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout + result.stderr, "")
        for name in NAMES:
            with self.subTest(name=name):
                result = self.run_step(self.scope, "EXPOSED", "false", [name])
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout,
                                 f"::error::Secret {name} is visible outside vue-production.\n")
                self.assertEqual(result.stderr, "")
