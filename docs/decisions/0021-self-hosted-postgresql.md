# ADR 021: Self-hosted PostgreSQL over Supabase

[Decision index](README.md)

**Date**: 2026-03
**Status**: Active

**Decision**: Migrate from Supabase-hosted PostgreSQL to a self-hosted PostgreSQL 15 container in Docker Compose on the VPS.

**Rationale**: Lower latency (Docker network vs internet round-trip), no external dependency or connection limits, no ongoing cost, simpler architecture with everything co-located on one machine.

**Alternatives considered**:
- Stay on Supabase: Works but adds latency, cost, and an external dependency for a single-user app
- Managed PostgreSQL (e.g. DigitalOcean): Overkill for a personal project already running on a VPS

