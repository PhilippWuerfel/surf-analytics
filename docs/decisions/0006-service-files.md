# ADR 006: Business logic in services.py

[Decision index](README.md)

**Date**: 2025
**Status**: Superseded by ADR-024

**Decision**: Keep business logic in dedicated `services.py` files per app. Views are thin (validate input, call service, return response). Models handle data structure and validation only.

**Rationale**: Separates concerns cleanly. Services can be reused by views, Celery tasks, and future API endpoints without duplication. Makes testing easier (mock the service, test the logic).

