"""Exercise production scripts in disposable directories, never the real VPS."""

# Controlled executable fixtures deliberately use subprocess and PATH substitution.
# ruff: noqa: S603, S607
import fcntl
import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"


def run(*args, cwd=None, env=None):
    return subprocess.run(
        args, cwd=cwd, env=env, text=True, capture_output=True, timeout=20
    )


class Fixture(unittest.TestCase):
    def setUp(self):
        evidence = ROOT / "data/release-tests"
        evidence.mkdir(parents=True, exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=evidence)
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        self.env = {
            **os.environ,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": "/dev/null",
        }

    def ok(self, *args, cwd=None):
        result = run(*args, cwd=cwd or self.path, env=self.env)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        return result.stdout.strip()

    def script(self, name, *args):
        return run("bash", str(SCRIPTS / name), *args, cwd=self.path, env=self.env)


class ReleaseIdentityTests(Fixture):
    def setUp(self):
        super().setUp()
        self.remote = self.path / "origin.git"
        self.repo = self.path / "repo"
        self.ok("git", "init", "--bare", str(self.remote))
        self.ok("git", "clone", str(self.remote), str(self.repo))
        self.ok("git", "config", "user.email", "fixture@example.test", cwd=self.repo)
        self.ok("git", "config", "user.name", "Fixture", cwd=self.repo)
        self.ok("git", "checkout", "-b", "main", cwd=self.repo)
        (self.repo / "docker-compose.prod.yml").touch()
        (self.repo / "services/surfhub").mkdir(parents=True)
        (self.repo / "services/surfhub/Dockerfile").touch()
        self.commit = self.commit_change("first")
        self.ok("git", "tag", "-a", "v1.0.0", "-m", "release", cwd=self.repo)
        self.obj = self.ok("git", "rev-parse", "v1.0.0", cwd=self.repo)
        self.ok("git", "push", "origin", "main", "--tags", cwd=self.repo)

    def commit_change(self, value):
        (self.repo / "file").write_text(value)
        self.ok("git", "add", ".", cwd=self.repo)
        self.ok("git", "commit", "-m", value, cwd=self.repo)
        return self.ok("git", "rev-parse", "HEAD", cwd=self.repo)

    def verify(self, tag="v1.0.0", sha=None, obj=None):
        return run(
            "bash",
            str(SCRIPTS / "verify-release.sh"),
            tag,
            sha or self.commit,
            obj or self.obj,
            cwd=self.repo,
            env=self.env,
        )

    def test_valid_annotated_and_lightweight_tags(self):
        self.assertEqual(self.verify().returncode, 0)
        self.ok("git", "tag", "v1.0.1", cwd=self.repo)
        self.ok("git", "push", "origin", "v1.0.1", cwd=self.repo)
        self.assertEqual(self.verify("v1.0.1", obj=self.commit).returncode, 0)

    def test_branch_malformed_tag_and_sha_are_rejected(self):
        for tag in ["main", "refs/heads/main", "v1.0.0;touch bad", "v01.0.0", "v1.0"]:
            with self.subTest(tag=tag):
                self.assertNotEqual(self.verify(tag).returncode, 0)
        self.assertNotEqual(self.verify(sha="HEAD").returncode, 0)

    def test_tag_moved_to_new_commit_is_rejected(self):
        self.commit_change("second")
        self.ok("git", "tag", "-f", "v1.0.0", cwd=self.repo)
        self.ok("git", "push", "--force", "origin", "main", "v1.0.0", cwd=self.repo)
        self.assertNotEqual(self.verify().returncode, 0)

    def test_replaced_annotation_same_commit_is_rejected(self):
        self.ok("git", "tag", "-f", "-a", "v1.0.0", "-m", "changed", cwd=self.repo)
        self.ok("git", "push", "--force", "origin", "v1.0.0", cwd=self.repo)
        self.assertNotEqual(self.verify().returncode, 0)

    def test_missing_remote_tag_is_rejected_despite_local_tag(self):
        self.ok("git", "push", "origin", ":refs/tags/v1.0.0", cwd=self.repo)
        self.assertNotEqual(self.verify().returncode, 0)

    def test_foreign_commit_is_rejected(self):
        self.ok("git", "checkout", "-b", "foreign", cwd=self.repo)
        sha = self.commit_change("foreign")
        self.ok("git", "tag", "v2.0.0", cwd=self.repo)
        self.ok("git", "push", "origin", "v2.0.0", cwd=self.repo)
        self.assertNotEqual(self.verify("v2.0.0", sha, sha).returncode, 0)

    def test_current_remote_main_is_used(self):
        self.ok("git", "checkout", "--orphan", "replacement", cwd=self.repo)
        sha = self.commit_change("replacement")
        self.ok("git", "push", "--force", "origin", f"{sha}:main", cwd=self.repo)
        self.assertNotEqual(self.verify().returncode, 0)

    def test_predeploy_checks_out_exact_sha_and_rejects_dirty_tree(self):
        self.commit_change("later main")
        self.ok("git", "push", "origin", "main", cwd=self.repo)
        protected = self.path / "protected"
        protected.mkdir()
        shutil.copy(SCRIPTS / "verify-release.sh", protected)
        source = (SCRIPTS / "pre-deploy.sh").read_text()
        pre = protected / "pre-deploy.sh"
        pre.write_text(source.replace("/opt/git/surf-analytics", str(self.repo)))
        args = ("bash", str(pre), "v1.0.0", self.commit, self.obj)
        self.ok(*args)
        self.assertEqual(
            self.ok("git", "rev-parse", "HEAD", cwd=self.repo), self.commit
        )
        self.assertNotEqual(
            run("git", "symbolic-ref", "HEAD", cwd=self.repo).returncode, 0
        )
        (self.repo / "file").write_text("dirty")
        self.assertNotEqual(run(*args, env=self.env).returncode, 0)


DOCKER = """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
with open(os.environ["TRACE"], "a") as f:
    f.write(json.dumps(args) + "\\n")
if os.environ.get("FAIL") and os.environ["FAIL"] in " ".join(args):
    sys.exit(1)
if os.environ.get("FAIL_PING_ONCE") and "inspect ping" in " ".join(args):
    marker = Path(os.environ["TRACE"] + ".ping")
    if not marker.exists():
        marker.touch()
        sys.exit(1)
if "http://localhost:8000/health/" in args:
    print(os.environ.get("INTERNAL_HTTP", "200"))
if "ps" in args:
    if args[-1] != os.environ.get("MISSING"):
        print(args[-1])
if args[0] == "inspect":
    service = args[-1]
    state = "running healthy" if service in ["db-postgres", "redis", "surfhub", "nginx"] else "running none"
    if service == os.environ.get("BAD_SERVICE"):
        state = os.environ["BAD_STATE"]
    print(state)
"""


class DeploymentTests(Fixture):
    def setUp(self):
        super().setUp()
        self.protected = self.path / "protected"
        self.protected.mkdir()
        (self.path / "scripts").mkdir()
        self.lock = self.path / "deploy.lock"
        for name in ["deploy-production.sh", "post-deploy.sh", "verify-release.sh"]:
            source = (
                (SCRIPTS / name)
                .read_text()
                .replace("/opt/git/surf-analytics", str(self.path))
            )
            source = source.replace(
                "/run/lock/surf-analytics-deploy.lock", str(self.lock)
            )
            (self.protected / name).write_text(source)
        # Git identity and checkout are exercised with real git above.
        (self.protected / "pre-deploy.sh").write_text("#!/bin/sh\nexit 0\n")
        for script in self.protected.iterdir():
            script.chmod(0o755)
            shutil.copy(script, self.path / "scripts")
        bin_dir = self.path / "bin"
        bin_dir.mkdir()
        (bin_dir / "docker").write_text(DOCKER)
        (bin_dir / "sleep").write_text("#!/bin/sh\nexit 0\n")
        (bin_dir / "runuser").write_text('#!/bin/sh\nshift 3\nexec "$@"\n')
        for executable in bin_dir.iterdir():
            executable.chmod(0o755)
        self.trace = self.path / "trace.jsonl"
        self.env.update(PATH=f"{bin_dir}:{os.environ['PATH']}", TRACE=str(self.trace))

    def deploy(self):
        return run(
            "bash",
            str(self.protected / "deploy-production.sh"),
            "v1.0.0",
            "a" * 40,
            "b" * 40,
            env=self.env,
        )

    def commands(self):
        return (
            [" ".join(json.loads(line)) for line in self.trace.read_text().splitlines()]
            if self.trace.exists()
            else []
        )

    def test_migrations_and_setup_complete_before_exposure(self):
        result = self.deploy()
        self.assertEqual(result.returncode, 0, result.stderr)
        commands = self.commands()
        exposure = next(
            i for i, cmd in enumerate(commands) if "up -d --no-build" in cmd
        )
        for required in [
            "stop nginx surfhub celery-worker celery-beat flower",
            "migrate --noinput",
            "migrate --check",
            "setup_periodic_tasks",
            "check --deploy --fail-level WARNING",
        ]:
            self.assertLess(
                next(i for i, cmd in enumerate(commands) if required in cmd), exposure
            )

    def test_required_failure_never_exposes_consumers(self):
        for failure in [
            "build",
            "stop nginx",
            "up -d --no-deps",
            "migrate --noinput",
            "migrate --check",
            "setup_periodic_tasks",
            "check --deploy",
        ]:
            with self.subTest(failure=failure):
                self.trace.unlink(missing_ok=True)
                self.env["FAIL"] = failure
                self.assertNotEqual(self.deploy().returncode, 0)
                self.assertFalse(
                    any("up -d --no-build" in cmd for cmd in self.commands())
                )

    def test_mismatched_protected_installation_stops_before_docker(self):
        (self.path / "scripts/post-deploy.sh").write_text("old version")
        self.assertNotEqual(self.deploy().returncode, 0)
        self.assertEqual(self.commands(), [])

    def test_concurrent_deployment_is_rejected_before_docker(self):
        with self.lock.open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.assertNotEqual(self.deploy().returncode, 0)
        self.assertEqual(self.commands(), [])

    def test_every_required_role_rejects_bad_or_missing_state(self):
        for service in [
            "db-postgres",
            "redis",
            "surfhub",
            "nginx",
            "celery-worker",
            "celery-beat",
            "flower",
        ]:
            for state in [
                "running unhealthy",
                "exited healthy",
                "restarting healthy",
                "running starting",
            ]:
                with self.subTest(service=service, state=state):
                    self.env.update(BAD_SERVICE=service, BAD_STATE=state)
                    self.assertNotEqual(self.deploy().returncode, 0)
            self.env.pop("BAD_SERVICE")
            self.env["MISSING"] = service
            self.assertNotEqual(self.deploy().returncode, 0)
            self.env.pop("MISSING")

    def test_internal_redirect_is_not_healthy(self):
        self.env["INTERNAL_HTTP"] = "301"
        self.assertNotEqual(self.deploy().returncode, 0)

    def test_worker_startup_delay_is_retried(self):
        self.env["FAIL_PING_ONCE"] = "1"
        result = self.deploy()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sum("inspect ping" in cmd for cmd in self.commands()), 2)

    def test_worker_ping_and_internal_health_fail_the_deploy(self):
        for failure in ["inspect ping", "http://localhost:8000/health/"]:
            self.env["FAIL"] = failure
            self.assertNotEqual(self.deploy().returncode, 0)


class TransportTests(Fixture):
    def test_public_health_requires_exact_200_and_valid_tls(self):
        bin_dir = self.path / "bin"
        bin_dir.mkdir()
        curl = bin_dir / "curl"
        curl.write_text('#!/bin/sh\nprintf "%s" "$HTTP_STATUS"\nexit "$CURL_STATUS"\n')
        curl.chmod(0o755)
        self.env.update(
            PATH=f"{bin_dir}:{os.environ['PATH']}", HTTP_STATUS="200", CURL_STATUS="0"
        )
        self.assertEqual(
            self.script(
                "check-public-health.sh", "https://example.test/health/"
            ).returncode,
            0,
        )
        for code in ["301", "302", "401", "500", "000"]:
            self.env["HTTP_STATUS"] = code
            self.assertNotEqual(
                self.script(
                    "check-public-health.sh", "https://example.test/health/"
                ).returncode,
                0,
            )
        self.env.update(HTTP_STATUS="200", CURL_STATUS="60")
        self.assertNotEqual(
            self.script(
                "check-public-health.sh", "https://example.test/health/"
            ).returncode,
            0,
        )
        self.assertNotEqual(
            self.script(
                "check-public-health.sh", "http://example.test/health/"
            ).returncode,
            0,
        )

    def test_real_ssh_rejects_wrong_host_key_before_authentication(self):
        # OpenSSH handshake uses an ephemeral high port and disposable keys.
        sshd = shutil.which("sshd")
        self.assertIsNotNone(
            sshd, "OpenSSH server is a required release-test prerequisite"
        )
        for name in ["host", "wrong", "client"]:
            self.ok(
                "ssh-keygen",
                "-q",
                "-t",
                "ed25519",
                "-N",
                "",
                "-f",
                str(self.path / name),
            )
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        config = self.path / "sshd_config"
        config.write_text(
            f"Port {port}\nListenAddress 127.0.0.1\nHostKey {self.path / 'host'}\nPidFile {self.path / 'sshd.pid'}\nUsePAM no\nPasswordAuthentication no\n"
        )
        with (self.path / "sshd.log").open("w+") as log:
            server = subprocess.Popen(
                [sshd, "-D", "-e", "-f", str(config)], stdout=log, stderr=log
            )
            self.addCleanup(lambda: server.poll() is None and server.kill())
            try:
                for _ in range(50):
                    if server.poll() is not None:
                        log.seek(0)
                        self.fail(log.read())
                    try:
                        with socket.create_connection(("127.0.0.1", port), timeout=0.1):
                            break
                    except OSError:
                        time.sleep(0.02)
                wrong = (self.path / "wrong.pub").read_text().split()
                self.env.update(
                    VPS_HOST="127.0.0.1",
                    VPS_PORT=str(port),
                    VPS_USER="fixture",
                    VPS_SSH_KEY=(self.path / "client").read_text(),
                    VPS_KNOWN_HOSTS=f"[127.0.0.1]:{port} {' '.join(wrong[:2])}",
                )
                result = self.script("ssh-deploy.sh", "v1.0.0", "a" * 40, "b" * 40)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Host key verification failed", result.stderr)
            finally:
                server.terminate()
                server.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
