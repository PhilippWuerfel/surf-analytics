"""Focused workflow checks using local shell processes and fake SSH, never a VPS.

Run with: python3 -m unittest discover -s scripts/tests -p test_deployment_security.py
"""

# Controlled executable fixtures exercise the shell boundary.
# ruff: noqa: S603, S607
import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = (ROOT / ".github/workflows/deploy-production.yml").read_text()
# Extract literal run blocks without introducing a YAML dependency.
STEPS = {
    name: textwrap.dedent(body)
    for name, body in re.findall(
        r"    - name: ([^\n]+)\n(?:(?!    - name:).)*?      run: \|\n((?:        [^\n]*\n|\n)+)",
        WORKFLOW,
        re.S,
    )
}
STAGES = ["Pre-Deploy Stage (Testing Phase)", "Deploy Stage", "Post-Deploy Stage"]


class DeploymentSecurityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        self.env = {
            **os.environ,
            "HOME": str(self.path),
            "PATH": f"{self.path}:{os.environ['PATH']}",
            "TAG_NAME": "v1.2.3-rc1",
            "VPS_HOST": "host.example.test",
            "VPS_PORT": "2222",
            "VPS_USER": "fixture",
            "VPS_SSH_KEY": "fixture-key\n$(touch injected)",
            "VPS_KNOWN_HOSTS": "fixture-host-key\n$(touch injected)",
            "SSH_EXIT": "0",
        }
        ssh = self.path / "ssh"
        ssh.write_text(
            f"#!{sys.executable}\n"
            "import json, os, sys\n"
            "from pathlib import Path\n"
            "Path('ssh-args').write_text(json.dumps(sys.argv[1:]))\n"
            "sys.exit(int(os.environ['SSH_EXIT']))\n"
        )
        ssh.chmod(0o700)

    def step(self, name):
        return subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", STEPS[name]],
            env=self.env,
            cwd=self.path,
            capture_output=True,
            text=True,
            timeout=10,
        )

    def test_setup_writes_literal_private_files_and_rejects_missing_inputs(self):
        self.assertEqual(self.step("Setup SSH").returncode, 0)
        for filename, variable in [
            ("deploy_key", "VPS_SSH_KEY"),
            ("known_hosts", "VPS_KNOWN_HOSTS"),
        ]:
            path = self.path / ".ssh" / filename
            self.assertEqual(path.read_text(), self.env[variable] + "\n")
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with self.subTest(missing=variable):
                value = self.env[variable]
                self.env[variable] = ""
                self.assertNotEqual(self.step("Setup SSH").returncode, 0)
                self.env[variable] = value
        self.assertFalse((self.path / "injected").exists())

    def test_existing_release_names_survive_both_shells_as_one_argument(self):
        for tag in ["v1.2.3", "v01.002.0003", "v1.2.3-rc1", "v1.2.3-RC"]:
            self.env["TAG_NAME"] = tag
            for stage in STAGES:
                with self.subTest(tag=tag, stage=stage):
                    result = self.step(stage)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    args = json.loads((self.path / "ssh-args").read_text())
                    self.assertIn("StrictHostKeyChecking=yes", args)
                    self.assertIn(
                        f"UserKnownHostsFile={self.path}/.ssh/known_hosts", args
                    )
                    self.assertIn("GlobalKnownHostsFile=/dev/null", args)
                    remote = subprocess.run(
                        ["sh", "-c", "set -- " + args[-1] + '; printf "%s\\n" "$@"'],
                        capture_output=True,
                        text=True,
                        check=True,
                    ).stdout.splitlines()
                    expected = ["/opt/deployment-scripts/pre-deploy.sh", tag]
                    if stage != STAGES[0]:
                        script = (
                            "deploy-production.sh"
                            if stage == STAGES[1]
                            else "post-deploy.sh"
                        )
                        expected = ["sudo", f"/opt/deployment-scripts/{script}", tag]
                    self.assertEqual(remote, expected)

    def test_invalid_refs_are_rejected_before_ssh(self):
        for tag in [
            "main",
            "",
            "v1.2",
            "v1.2.3-rc.1",
            "v1.2.3+build",
            "v1.2.3\n",
            "v1.2.3;touch injected",
            "v1.2.3$(touch injected)",
            "v1.2.3`touch injected`",
            "v1.2.3';touch injected;#",
        ]:
            with self.subTest(tag=tag):
                self.env["TAG_NAME"] = tag
                self.assertNotEqual(self.step(STAGES[0]).returncode, 0)
                self.assertFalse((self.path / "ssh-args").exists())
                self.assertFalse((self.path / "injected").exists())

    def test_connection_values_are_literal_arguments_and_not_options(self):
        for variable, option in [
            ("VPS_PORT", "-p"),
            ("VPS_USER", "-l"),
            ("VPS_HOST", "--"),
        ]:
            self.env[variable] = "-oProxyCommand=touch injected;$(touch injected)"
            for stage in STAGES:
                with self.subTest(variable=variable, stage=stage):
                    self.assertEqual(self.step(stage).returncode, 0)
                    args = json.loads((self.path / "ssh-args").read_text())
                    self.assertEqual(args[args.index(option) + 1], self.env[variable])
                    self.assertFalse((self.path / "injected").exists())

    def test_ssh_failure_fails_each_stage(self):
        self.env["SSH_EXIT"] = "255"
        for stage in STAGES:
            with self.subTest(stage=stage):
                self.assertEqual(self.step(stage).returncode, 255)

    def test_notifications_do_not_execute_ref_contents(self):
        self.env["TAG_NAME"] = (
            'v1.2.3";touch injected;#$(touch injected)`touch injected`'
        )
        for name in [
            "Deployment Success Notification",
            "Deployment Failure Notification",
        ]:
            result = self.step(name)
            self.assertEqual(result.returncode, 0)
            self.assertIn(self.env["TAG_NAME"], result.stdout)
            self.assertFalse((self.path / "injected").exists())

    def test_shell_blocks_have_no_github_expression_interpolation(self):
        self.assertEqual(len(STEPS), 12)
        for name, script in STEPS.items():
            with self.subTest(step=name):
                self.assertNotIn("${{", script)
        self.assertIn("permissions:\n  contents: read\n", WORKFLOW)
        self.assertEqual(WORKFLOW.count("persist-credentials: false"), 2)
        self.assertEqual(
            len(re.findall(r"uses: [\w/-]+@[0-9a-f]{40} # v\d+\.", WORKFLOW)), 4
        )
