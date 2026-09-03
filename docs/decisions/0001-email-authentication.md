# ADR 001: Email-based authentication over username

[Decision index](README.md)

**Date**: Project inception
**Status**: Active

**Decision**: Use email as the primary identifier (`USERNAME_FIELD = "email"`) instead of Django's default username.

**Rationale**: Email is the natural identifier for this app. Users don't need public profiles or display names. Email also serves as the communication channel for verification and future alerts.

**Alternatives considered**:
- Django default username + email: Adds unnecessary field, users would forget usernames
- Social auth (OAuth): Over-engineering for a personal tool

