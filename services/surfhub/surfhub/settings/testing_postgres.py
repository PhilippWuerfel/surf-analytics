"""PostgreSQL tests with real migrations and otherwise isolated test settings."""

from .base import DATABASES as POSTGRES_DATABASES
from .testing import *

DATABASES = POSTGRES_DATABASES
MIGRATION_MODULES = {}
