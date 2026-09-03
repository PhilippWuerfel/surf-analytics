# ADR 008: uv as package manager

[Decision index](README.md)

**Date**: 2025
**Status**: Active

**Decision**: Use uv instead of pip/poetry for Python dependency management.

**Rationale**: Significantly faster than pip (10-100x), handles virtual environments natively, supports `pyproject.toml` as the single config file. Each service maintains its own `.venv` managed by uv.

