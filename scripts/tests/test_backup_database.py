"""Exercise backup/restore against disposable local PostgreSQL 15 and 18 containers.

Requires Docker Compose and locally available postgres:15-alpine and
postgres:18-alpine images; never pulls images or uses existing project volumes.
Run: python3 -m unittest discover -s scripts/tests -p test_backup_database.py -v
"""

# Controlled local Docker fixtures exercise the real shell/PostgreSQL boundary.
# ruff: noqa: S603, S607
import gzip
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class BackupDatabaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory(prefix="surf-backup-test-")
        cls.addClassCleanup(tmp.cleanup)
        cls.path = Path(tmp.name)
        cls.compose = cls.path / "compose.yml"
        cls.compose.write_text(
            "services:\n"
            + "".join(
                f"  {service}:\n"
                f"    image: postgres:{version}-alpine\n"
                "    network_mode: none\n"
                "    environment:\n"
                "      POSTGRES_USER: backup_test\n"
                "      POSTGRES_DB: backup_test\n"
                "      POSTGRES_HOST_AUTH_METHOD: trust\n"
                f"    tmpfs:\n      - {mount}\n"
                "    healthcheck:\n"
                "      test: [CMD, pg_isready, -U, backup_test, -d, backup_test]\n"
                "      interval: 1s\n"
                "      timeout: 3s\n"
                "      retries: 30\n"
                for service, version, mount in [
                    ("pg15", 15, "/var/lib/postgresql/data"),
                    ("pg18", 18, "/var/lib/postgresql"),
                ]
            )
        )
        cls.docker = [
            "docker",
            "compose",
            "-p",
            cls.path.name,
            "-f",
            str(cls.compose),
        ]
        cls.addClassCleanup(
            subprocess.run, [*cls.docker, "down"], check=True, timeout=60
        )
        subprocess.run(
            [
                *cls.docker,
                "up",
                "-d",
                "--pull",
                "never",
                "--wait",
                "--wait-timeout",
                "60",
            ],
            check=True,
            timeout=90,
        )

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=self.path)
        self.addCleanup(tmp.cleanup)
        self.backups = Path(tmp.name)
        self.env = {
            **os.environ,
            "COMPOSE_PROJECT_NAME": self.path.name,
            "COMPOSE_FILE": str(self.compose),
            "BACKUP_ENV_FILE": str(self.path / "no-backup-config"),
            "BACKUP_DIR": str(self.backups),
            "BACKUP_RETAIN_DAYS": "0",
            "DB_USER": "backup_test",
            "DB_NAME": "backup_test",
            "DB_SERVICE": "pg18",
        }

    def sql(self, service, query):
        result = subprocess.run(
            [
                *self.docker,
                "exec",
                "-T",
                service,
                "psql",
                "-X",
                "-v",
                "ON_ERROR_STOP=1",
                "-U",
                "backup_test",
                "-d",
                "backup_test",
                "-At",
                "-c",
                query,
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=15,
        )
        return result.stdout.strip()

    def script(self, *args):
        return subprocess.run(
            ["bash", str(ROOT / "scripts/backup-database.sh"), *args],
            input="yes\n",
            env=self.env,
            capture_output=True,
            text=True,
            timeout=30,
        )

    def test_backup_and_restore_pg15_and_pg18_into_pg18(self):
        for source in ["pg15", "pg18"]:
            with self.subTest(source=source):
                self.sql(
                    source,
                    "DROP TABLE IF EXISTS backup_probe; "
                    "CREATE TABLE backup_probe (id integer PRIMARY KEY, value text); "
                    "INSERT INTO backup_probe VALUES (1, 'surf'), (2, 'welle');",
                )
                self.env["DB_SERVICE"] = source
                backup = self.script()
                self.assertEqual(backup.returncode, 0, backup.stdout + backup.stderr)
                self.assertIn("Backup complete:", backup.stdout)
                dumps = list(self.backups.glob("db_*.sql.gz"))
                self.assertEqual(len(dumps), 1)
                self.assertIn(
                    b"COPY public.backup_probe", gzip.decompress(dumps[0].read_bytes())
                )
                self.sql("pg18", "DROP TABLE IF EXISTS backup_probe;")
                self.env["DB_SERVICE"] = "pg18"
                restored = self.script("--restore", "latest")
                self.assertEqual(
                    restored.returncode, 0, restored.stdout + restored.stderr
                )
                self.assertNotIn("ERROR:", restored.stderr)
                self.assertIn("Restore complete.", restored.stdout)
                self.assertEqual(
                    self.sql("pg18", "SELECT id, value FROM backup_probe ORDER BY id;"),
                    "1|surf\n2|welle",
                )
                dumps[0].unlink()

    def test_failed_dump_exits_without_success_message(self):
        self.env["DB_NAME"] = "database_does_not_exist"
        result = self.script()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("does not exist", result.stderr)
        self.assertNotIn("Backup complete:", result.stdout)

    def test_sql_error_stops_restore_before_later_statements(self):
        self.sql(
            "pg18",
            "DROP TABLE IF EXISTS error_probe; CREATE TABLE error_probe (id integer);",
        )
        (self.backups / "db_error.sql.gz").write_bytes(
            gzip.compress(b"SELECT 1 / 0;\nINSERT INTO error_probe VALUES (1);\n")
        )
        result = self.script("--restore", "latest")
        self.assertIn("division by zero", result.stderr)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("Restore complete.", result.stdout)
        self.assertEqual(self.sql("pg18", "SELECT count(*) FROM error_probe;"), "0")
