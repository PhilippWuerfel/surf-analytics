#!/usr/bin/env python3
"""Validate documentation and coding-agent discovery invariants."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
SKIP_PARTS = {
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".venv",
    ".venv-docker",
    "node_modules",
}
REQUIRED_PATHS = (
    "AGENTS.md",
    "CLAUDE.md",
    "docs/SPEC.md",
    "docs/architecture.md",
    "docs/decisions/README.md",
    "docs/agent-rules/README.md",
    ".agents/skills/README.md",
)
FORBIDDEN_PROVIDER_PATHS = (
    ".claude",
    ".codex",
    ".opencode",
)
SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ADR_FILE_RE = re.compile(r"^(\d{4})-[a-z0-9]+(?:-[a-z0-9]+)*\.md$")


def _markdown_files() -> list[Path]:
    return sorted(
        path
        for path in ROOT.rglob("*.md")
        if not any(part in SKIP_PARTS for part in path.relative_to(ROOT).parts)
    )


def _without_fenced_code(text: str) -> str:
    return re.sub(r"^(```|~~~).*?^\1\s*$", "", text, flags=re.MULTILINE | re.DOTALL)


def _github_slug(heading: str) -> str:
    heading = re.sub(r"<[^>]+>", "", heading.strip().lower())
    heading = re.sub(r"[^\w\- ]", "", heading)
    return heading.replace(" ", "-")


def _heading_anchors(text: str) -> set[str]:
    anchors: set[str] = set()
    counts: Counter[str] = Counter()
    for match in re.finditer(r"^#{1,6}\s+(.+?)\s*#*\s*$", text, re.MULTILINE):
        base = _github_slug(match.group(1))
        suffix = counts[base]
        counts[base] += 1
        anchors.add(base if suffix == 0 else f"{base}-{suffix}")
    return anchors


def _check_markdown_links(files: list[Path]) -> list[str]:
    errors: list[str] = []
    anchors = {path.resolve(): _heading_anchors(path.read_text()) for path in files}
    pattern = re.compile(r"(?<!!)\[[^\]]*\]\(([^)]+)\)")

    for source in files:
        text = _without_fenced_code(source.read_text())
        for match in pattern.finditer(text):
            target = match.group(1).strip()
            if target.startswith("<") and target.endswith(">"):
                target = target[1:-1]
            if not target or re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I):
                continue
            if " " in target:
                target = target.split(" ", 1)[0]

            path_part, separator, fragment = target.partition("#")
            path_part = unquote(path_part.split("?", 1)[0])
            if Path(path_part).is_absolute():
                errors.append(
                    f"{source.relative_to(ROOT)}: absolute Markdown link {target!r}"
                )
                continue

            destination = (
                (source.parent / path_part).resolve() if path_part else source.resolve()
            )
            if not destination.exists():
                errors.append(
                    f"{source.relative_to(ROOT)}: missing link target {target!r}"
                )
                continue
            if (
                separator
                and destination.suffix.lower() == ".md"
                and destination in anchors
                and unquote(fragment) not in anchors[destination]
            ):
                errors.append(f"{source.relative_to(ROOT)}: missing anchor {target!r}")
    return errors


def _check_adrs() -> list[str]:
    errors: list[str] = []
    directory = ROOT / "docs/decisions"
    adr_files = sorted(
        path for path in directory.glob("*.md") if path.name != "README.md"
    )
    ids: list[int] = []

    for path in adr_files:
        filename_match = ADR_FILE_RE.fullmatch(path.name)
        if not filename_match:
            errors.append(f"{path.relative_to(ROOT)}: invalid ADR filename")
            continue

        text = path.read_text()
        title_match = re.search(r"^# ADR (\d{3}): .+$", text, re.MULTILINE)
        if not title_match:
            errors.append(
                f"{path.relative_to(ROOT)}: missing '# ADR NNN: title' heading"
            )
            continue

        file_id = int(filename_match.group(1))
        title_id = int(title_match.group(1))
        ids.append(file_id)
        if file_id != title_id:
            errors.append(
                f"{path.relative_to(ROOT)}: filename ADR {file_id:04d} "
                f"does not match title ADR {title_id:03d}"
            )
        for field in ("Date", "Status", "Decision"):
            if not re.search(rf"^\*\*{field}\*\*: .+", text, re.MULTILINE):
                errors.append(f"{path.relative_to(ROOT)}: missing {field} field")

    duplicates = sorted(
        identifier for identifier, count in Counter(ids).items() if count > 1
    )
    if duplicates:
        errors.append(f"docs/decisions: duplicate ADR IDs {duplicates}")

    index = (directory / "README.md").read_text()
    indexed = {
        int(match.group(1))
        for match in re.finditer(r"\]\((\d{4})-[a-z0-9-]+\.md\)", index)
    }
    file_ids = set(ids)
    if indexed != file_ids:
        missing = sorted(file_ids - indexed)
        extra = sorted(indexed - file_ids)
        errors.append(
            f"docs/decisions/README.md: index mismatch; missing={missing}, extra={extra}"
        )
    return errors


def _frontmatter_value(frontmatter: str, key: str) -> str | None:
    match = re.search(rf"^{re.escape(key)}:\s*(.+?)\s*$", frontmatter, re.MULTILINE)
    return match.group(1).strip("\"'") if match else None


def _check_skills() -> list[str]:
    errors: list[str] = []
    skills_root = ROOT / ".agents/skills"
    names: list[str] = []
    for path in sorted(skills_root.glob("*/SKILL.md")):
        text = path.read_text()
        match = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
        if not match:
            errors.append(f"{path.relative_to(ROOT)}: missing YAML frontmatter")
            continue
        name = _frontmatter_value(match.group(1), "name")
        description = _frontmatter_value(match.group(1), "description")
        if not name:
            errors.append(f"{path.relative_to(ROOT)}: missing skill name")
        else:
            names.append(name)
            if not SKILL_NAME_RE.fullmatch(name) or len(name) > 64:
                errors.append(
                    f"{path.relative_to(ROOT)}: invalid portable skill name {name!r}"
                )
            if name != path.parent.name:
                errors.append(
                    f"{path.relative_to(ROOT)}: skill name {name!r} "
                    f"does not match directory {path.parent.name!r}"
                )
        if not description or not 1 <= len(description) <= 1024:
            errors.append(
                f"{path.relative_to(ROOT)}: description must be 1-1024 characters"
            )

    duplicates = sorted(name for name, count in Counter(names).items() if count > 1)
    if duplicates:
        errors.append(f".agents/skills: duplicate skill names {duplicates}")
    return errors


def _check_agent_guidance() -> list[str]:
    errors: list[str] = []
    for relative in REQUIRED_PATHS:
        if not (ROOT / relative).exists():
            errors.append(f"missing required guidance path: {relative}")
    claude = ROOT / "CLAUDE.md"
    if claude.is_file() and claude.read_text() != "@AGENTS.md\n":
        errors.append("CLAUDE.md must contain only the canonical @AGENTS.md import")
    git = shutil.which("git")
    if git is None:
        errors.append("git is required to validate tracked provider-specific paths")
        tracked: set[str] = set()
    else:
        tracked = set(
            subprocess.check_output(  # noqa: S603 - resolved trusted git executable
                [git, "ls-files", "-z"], cwd=ROOT
            )
            .decode()
            .rstrip("\0")
            .split("\0")
        )
    for relative in FORBIDDEN_PROVIDER_PATHS:
        tracked_existing = (relative in tracked and (ROOT / relative).exists()) or any(
            path.startswith(f"{relative}/") and (ROOT / path).exists()
            for path in tracked
        )
        if tracked_existing:
            errors.append(f"provider-specific path is not supported: {relative}")

    agents = (ROOT / "AGENTS.md").read_text()
    if len(agents.encode()) > 32 * 1024:
        errors.append(
            "AGENTS.md exceeds Codex's default 32 KiB project instruction budget"
        )
    if len(agents.splitlines()) > 200:
        errors.append("AGENTS.md exceeds the repository's 200-line guidance budget")

    current_guidance = [
        ROOT / "AGENTS.md",
        *sorted((ROOT / "docs/agent-rules").glob("*.md")),
    ]
    current_guidance.extend(sorted((ROOT / ".agents/skills").glob("**/*.md")))
    for path in current_guidance:
        text = path.read_text()
        if "docs/DECISIONS.md" in text:
            errors.append(
                f"{path.relative_to(ROOT)}: obsolete docs/DECISIONS.md reference"
            )
        if re.search(r"(?<![\w])(?:/home/|/Users/)[^\s`)]*", text):
            errors.append(f"{path.relative_to(ROOT)}: machine-specific absolute path")
    return errors


def _main() -> int:
    files = _markdown_files()
    errors = [
        *_check_markdown_links(files),
        *_check_adrs(),
        *_check_skills(),
        *_check_agent_guidance(),
    ]
    if errors:
        sys.stderr.write("Documentation checks failed:\n")
        for error in errors:
            sys.stderr.write(f"- {error}\n")
        return 1
    sys.stdout.write(
        f"Documentation checks passed: {len(files)} Markdown files, "
        f"{len(list((ROOT / 'docs/decisions').glob('[0-9][0-9][0-9][0-9]-*.md')))} ADRs, "
        f"{len(list((ROOT / '.agents/skills').glob('*/SKILL.md')))} skills.\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
