"""Check existing deployment health gates locally, without Docker or a VPS.

Run with: python3 -m unittest discover -s scripts/tests -p test_deployment_healthchecks.py
"""

# Controlled executable fixtures exercise the shell boundary.
# ruff: noqa: S603, S607
import os
import subprocess
import sys
import tempfile
import textwrap
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class DeploymentHealthTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        self.env = {
            **os.environ,
            "PATH": f"{self.path}:{os.environ['PATH']}",
            "CONTAINER_STATE": "running healthy",
            "HTTP_STATUS": "200",
            "CURL_EXIT": "0",
            "TIDE_CHECK_EXIT": "0",
        }
        docker = self.path / "docker"
        docker.write_text(
            f"#!{sys.executable}\n"
            "import os, sys\n"
            "from pathlib import Path\n"
            "args = sys.argv[1:]\n"
            "with Path('calls').open('a') as log: log.write(' '.join(args) + '\\n')\n"
            "if args[0] == 'inspect':\n"
            "    print(os.environ['CONTAINER_STATE'])\n"
            "elif 'ps' in args:\n"
            "    if os.environ['CONTAINER_STATE']:\n"
            "        print('fixture-id' if '-q' in args else os.environ['CONTAINER_STATE'])\n"
            "elif 'check_tide_model' in args:\n"
            "    sys.exit(int(os.environ['TIDE_CHECK_EXIT']))\n"
            "elif 'curl' in args:\n"
            "    status = os.environ['HTTP_STATUS']\n"
            "    if 'X-Forwarded-Proto: https' not in args: status = '301'\n"
            "    if '-w' in args: print(status, end='')\n"
            "    sys.exit(int(os.environ['CURL_EXIT']))\n"
        )
        docker.chmod(0o700)
        sleep = self.path / "sleep"
        sleep.write_text("#!/bin/sh\nexit 0\n")
        sleep.chmod(0o700)

    def script(self, name):
        # Only relocate filesystem paths; execute the complete original script.
        script = (ROOT / "scripts" / name).read_text()
        script = script.replace("/opt/git/surf-analytics", str(self.path))
        script = script.replace("/tmp/surf-analytics-deploy-logs", str(self.path))  # noqa: S108 - redirect existing path into private fixture
        return subprocess.run(
            ["bash", "-c", script, name, "v1.2.3"],
            env=self.env,
            cwd=self.path,
            capture_output=True,
            text=True,
            timeout=10,
        )

    def test_only_running_and_healthy_passes_existing_container_gates(self):
        for state in [
            "running healthy",
            "running unhealthy",
            "running starting",
            "running",
            "exited healthy",
            "",
        ]:
            self.env["CONTAINER_STATE"] = state
            for script in ["deploy-production.sh", "post-deploy.sh"]:
                with self.subTest(state=state, script=script):
                    result = self.script(script)
                    self.assertEqual(
                        result.returncode == 0,
                        state == "running healthy",
                        result.stdout,
                    )

    def test_post_deploy_requires_200_and_successful_curl(self):
        for status, code in [
            ("200", "0"),
            ("204", "0"),
            ("301", "0"),
            ("302", "0"),
            ("500", "22"),
            ("000", "7"),
            ("200", "18"),
        ]:
            with self.subTest(status=status, curl_exit=code):
                self.env.update(HTTP_STATUS=status, CURL_EXIT=code)
                result = self.script("post-deploy.sh")
                self.assertEqual(
                    result.returncode == 0,
                    (status, code) == ("200", "0"),
                    result.stdout,
                )

    def test_post_deploy_retains_setup_and_security_checks(self):
        result = self.script("post-deploy.sh")
        self.assertEqual(result.returncode, 0, result.stdout)
        calls = (self.path / "calls").read_text()
        self.assertIn("manage.py migrate", calls)
        self.assertIn("manage.py setup_periodic_tasks", calls)
        self.assertIn("manage.py check --deploy --fail-level WARNING", calls)
        self.assertIn("X-Forwarded-Proto: https", calls)

    def test_tide_gate_runs_in_worker_before_post_deploy_database_writes(self):
        result = self.script("post-deploy.sh")
        self.assertEqual(result.returncode, 0, result.stdout)
        calls = (self.path / "calls").read_text()
        self.assertIn(
            "exec -T celery-worker uv run --no-sync python manage.py check_tide_model",
            calls,
        )
        self.assertLess(
            calls.index("check_tide_model"), calls.index("manage.py migrate")
        )

    def test_tide_failure_stops_post_deploy_and_reaches_actions_step(self):
        self.env["TIDE_CHECK_EXIT"] = "42"
        result = self.script("post-deploy.sh")
        self.assertEqual(result.returncode, 42, result.stdout)
        calls = (self.path / "calls").read_text()
        self.assertNotIn("manage.py migrate", calls)
        self.assertNotIn("setup_periodic_tasks", calls)
        self.assertNotIn("complete and healthy", result.stdout)

        # Local SSH stand-in carries the actual failed script status through
        # the unchanged Actions run block. No network, sudo or Docker access.
        script = (ROOT / "scripts/post-deploy.sh").read_text()
        script = script.replace("/opt/git/surf-analytics", str(self.path))
        script = script.replace("/tmp/surf-analytics-deploy-logs", str(self.path))  # noqa: S108
        (self.path / "post-deploy.sh").write_text(script)
        ssh = self.path / "ssh"
        ssh.write_text('#!/bin/sh\nexec bash ./post-deploy.sh "$TAG_NAME"\n')
        ssh.chmod(0o700)
        workflow = (ROOT / ".github/workflows/deploy-production.yml").read_text()
        step = workflow.split("    - name: Post-Deploy Stage\n", 1)[1]
        step = textwrap.dedent(
            step.split("      run: |\n", 1)[1].split("    - name:", 1)[0]
        )
        result = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step],
            env={
                **self.env,
                "TAG_NAME": "v1.2.3",
                "VPS_PORT": "22",
                "VPS_USER": "fixture",
                "VPS_HOST": "fixture.invalid",
            },
            cwd=self.path,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 42, result.stderr)
        self.assertNotIn("complete and healthy", result.stdout)

    def test_compose_http_gate_requires_200_and_successful_curl(self):
        # Read the surfhub CMD-SHELL command, including Compose's dollar escaping.
        compose = (ROOT / "docker-compose.prod.yml").read_text()
        health = compose.split("  surfhub:\n", 1)[1].split("    healthcheck:\n", 1)[1]
        command = health.split("        - >-\n", 1)[1].split("      interval:", 1)[0]
        command = " ".join(line.strip() for line in command.splitlines()).replace(
            "$$", "$"
        )

        class HealthHandler(BaseHTTPRequestHandler):
            status = 200
            truncate = False

            def do_GET(self):
                status = (
                    self.status
                    if self.headers.get("X-Forwarded-Proto") == "https"
                    else 301
                )
                self.send_response(status)
                self.send_header("Content-Length", "5" if self.truncate else "0")
                self.end_headers()

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), HealthHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)
        command = command.replace(
            "http://localhost:8000/health/",
            f"http://127.0.0.1:{server.server_port}/health/",
        )
        for status, truncate in [
            (200, False),
            (204, False),
            (301, False),
            (302, False),
            (500, False),
            (200, True),
        ]:
            with self.subTest(status=status, truncated_body=truncate):
                HealthHandler.status = status
                HealthHandler.truncate = truncate
                result = subprocess.run(
                    ["sh", "-c", command],
                    env=self.env,
                    cwd=self.path,
                    capture_output=True,
                    timeout=10,
                )
                self.assertEqual(
                    result.returncode == 0, (status, truncate) == (200, False)
                )
