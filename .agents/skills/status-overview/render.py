"""Render a project status overview as a local HTML page.

Run from inside any Git repository hosted on GitHub. Data comes from git and the
GitHub CLI; nothing is written except the output file.

Usage: python3 render.py [--no-fetch] [--deploy-workflow FILE]
                         [--tag-pattern PATTERN] [--output PATH]
"""

import argparse
import datetime as dt
import html
import json
import re
import subprocess
import sys
from pathlib import Path

SEVERITIES = ["high", "medium", "low"]
ROOT = Path.cwd()


def run(*cmd):
    """Return stdout, or None when the command fails."""
    try:
        res = subprocess.run(  # noqa: S603 - fixed git/gh commands from this script
            cmd, check=False, cwd=ROOT, capture_output=True, text=True, timeout=60
        )
    except OSError, subprocess.TimeoutExpired:
        return None
    return res.stdout.strip() if res.returncode == 0 else None


def gh_json(*args):
    """Run a gh command and parse its JSON output."""
    out = run("gh", *args)
    return json.loads(out) if out else None


def e(value):
    """Escape a value for HTML."""
    return html.escape(str(value))


def tag(text, kind):
    """Render a status badge."""
    return f'<span class="tag {kind}">{e(text)}</span>'


def table(headers, rows, empty):
    """Render a table, or a muted note when empty."""
    if not rows:
        return f'<p class="muted">{e(empty)}</p>'
    head = "".join(f"<th>{e(h)}</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows
    )
    return f'<div class="tbl"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def link(url, text):
    """Render a link."""
    return f'<a href="{e(url)}">{e(text)}</a>'


def age(iso):
    """Describe how long ago an ISO timestamp was."""
    stamp = dt.datetime.fromisoformat(iso)
    days = (dt.datetime.now(dt.UTC) - stamp).days
    return "today" if days == 0 else f"{days} d ago"


def default_branch():
    """Return the remote default branch, for example origin/main."""
    ref = run("git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    if ref:
        return ref
    repo = gh_json("repo", "view", "--json", "defaultBranchRef")
    name = (repo or {}).get("defaultBranchRef", {}).get("name") or "main"
    return f"origin/{name}"


def project_name():
    """Return the GitHub repository name, or the checkout directory name."""
    repo = gh_json("repo", "view", "--json", "name")
    return (repo or {}).get("name") or ROOT.name


def find_deploy_workflow():
    """Return the only .github/workflows/deploy*.yml file name, if exactly one exists."""
    folder = ROOT / ".github" / "workflows"
    found = sorted(folder.glob("deploy*.yml")) + sorted(folder.glob("deploy*.yaml"))
    return found[0].name if len(found) == 1 else None


def release(base, pattern, workflow):
    """Collect the latest release tag, commits since it and the last deploy workflow run.

    Neither proves which revision is deployed; the page labels them as what they are.
    """
    tags = run("git", "tag", "--list", pattern, "--sort=-creatordate")
    latest = tags.splitlines()[0] if tags else None
    info = {"tag": latest, "ahead": [], "on_base": None, "run": None}
    if latest:
        info["on_base"] = (
            run("git", "merge-base", "--is-ancestor", latest, base) is not None
        )
        log = run("git", "log", "--format=%h\t%s", f"{latest}..{base}", "--no-merges")
        info["ahead"] = (
            [line.split("\t", 1) for line in log.splitlines()] if log else []
        )
    if workflow:
        runs = gh_json(
            "run",
            "list",
            "--workflow",
            workflow,
            "--limit",
            "1",
            "--json",
            "headBranch,conclusion,status,createdAt,url",
        )
        info["run"] = runs[0] if runs else None
        info["run_unavailable"] = runs is None
    return info


def ci_state(rollup):
    """Summarize a PR's status checks as one badge."""
    states = [
        (c.get("conclusion") or c.get("state") or c.get("status") or "").upper()
        for c in rollup or []
    ]
    if not states:
        return tag("no checks", "info")
    if any(s in ("FAILURE", "ERROR", "CANCELLED", "TIMED_OUT") for s in states):
        return tag("failing", "bad")
    if all(s in ("SUCCESS", "NEUTRAL", "SKIPPED") for s in states):
        return tag("passing", "ok")
    return tag("running", "warn")


def label_value(labels, prefix):
    """Return the value of the first label with the given prefix."""
    for item in labels:
        if item["name"].startswith(prefix):
            return item["name"][len(prefix) :]
    return None


def plan_changes(prs, base):
    """List each remaining change of each plan with the open PR titled by its ID.

    Plans are read from the default branch, not the checkout: a change's PR
    removes its section, so its own branch would hide it. A plan keeps only
    changes that have not merged, so an open PR means in review and no PR means
    not started. An empty Changes section can await further planning.
    Without PR data the state is unknown. Returns None when the default
    branch cannot be read.

    A PR belongs to a change when its title starts with "<id>: ", so a title
    that also mentions another change does not count for it.
    """
    title_ids = {}
    for p in prs or []:
        prefix = re.match(r"(\S+): ", p["title"])
        if prefix:
            title_ids.setdefault(prefix.group(1), []).append(p)
    if run("git", "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}") is None:
        return None
    listing = run("git", "ls-tree", "-z", "--name-only", base, "docs/plans/") or ""
    rows = []
    for path in sorted(filter(None, listing.split("\0"))):
        name = Path(path).name
        if not name.endswith(".md") or name in ("README.md", "_template.md"):
            continue
        text = run("git", "show", f"{base}:{path}") or ""
        title = re.search(r"^# (.+)$", text, re.MULTILINE)
        plan = e(title.group(1) if title else Path(path).stem)
        # Only the ## Changes section lists changes; other sections may use ###
        # headings with a colon too.
        section = re.search(r"^## Changes[ \t]*$(.*?)(?=^## |\Z)", text, re.M | re.S)
        changes = re.findall(
            r"^### (\S+?): (.+)$", section.group(1) if section else "", re.MULTILINE
        )
        if not changes:
            # An unfinished outcome may have no next change yet; older plans
            # without a Changes section are still flagged as unrecognized.
            if (
                section
                and not re.sub(r"<!--.*?-->", "", section.group(1), flags=re.S).strip()
            ):
                rows.append(
                    (plan, "No next change defined", tag("needs planning", "info"))
                )
                continue
            rows.append(
                (
                    plan,
                    "No changes in the <code>### id: Title</code> format"
                    " under <code>## Changes</code>",
                    tag("unrecognized", "warn"),
                )
            )
        for change_id, change in changes:
            if prs is None:
                state = tag("unknown", "info")
            else:
                found = title_ids.get(change_id, [])
                state = (
                    " ".join(
                        link(p["url"], f"#{p['number']}")
                        + " "
                        + ci_state(p.get("statusCheckRollup"))
                        for p in found
                    )
                    if found
                    else tag("not started", "info")
                )
            rows.append((plan, f"<code>{e(change_id)}</code> {e(change)}", state))
    return rows


def local_state(base):
    """List local branches ahead of the default branch, and all extra worktrees."""
    rows = []
    refs = run("git", "for-each-ref", "--format=%(refname:short)", "refs/heads") or ""
    for branch in refs.splitlines():
        count = run("git", "rev-list", "--count", f"{base}..{branch}")
        if count and count != "0":
            rows.append(("Branch", e(branch), f"{count} commits not on {e(base)}"))
    porcelain = run("git", "worktree", "list", "--porcelain") or ""
    main_path = Path(re.findall(r"^worktree (.+)$", porcelain, re.MULTILINE)[0])
    for path in re.findall(r"^worktree (.+)$", porcelain, re.MULTILINE)[1:]:
        dirty = run("git", "-C", path, "status", "--porcelain")
        n = len(dirty.splitlines()) if dirty else 0
        shown = Path(path)
        if shown.is_relative_to(main_path):
            shown = shown.relative_to(main_path)
        rows.append(("Worktree", e(shown), f"{n} uncommitted files" if n else "clean"))
    return rows


UNAVAILABLE = '<p class="call">Unavailable: the GitHub query failed.</p>'


def count_tile(items, label, warn_above):
    """Return a summary tile, marked unavailable when the query failed."""
    if items is None:
        return ("?", f"{label} (unavailable)", "bad")
    return (
        str(len(items)),
        label,
        "warn" if warn_above and len(items) > warn_above else "",
    )


def default_output():
    """Place the page in the repository's Git directory, which is never committed."""
    common = run("git", "rev-parse", "--git-common-dir") or ".git"
    return (ROOT / common).resolve() / "status-overview.html"


def main():
    """Collect all sources and write the overview page."""
    global ROOT
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--no-fetch", action="store_true", help="skip git fetch")
    parser.add_argument(
        "--deploy-workflow",
        help="GitHub Actions workflow file that deploys (default: the only deploy*.yml)",
    )
    parser.add_argument(
        "--tag-pattern", default="v*", help="glob for release tags (default: v*)"
    )
    parser.add_argument("--output", type=Path, help="output file path")
    args = parser.parse_args()

    top = run("git", "rev-parse", "--show-toplevel")
    if not top:
        sys.exit("Run this from inside a Git repository.")
    ROOT = Path(top)

    if not args.no_fetch:
        run("git", "fetch", "--quiet", "--tags", "origin")
    base = default_branch()
    workflow = args.deploy_workflow or find_deploy_workflow()
    dep = release(base, args.tag_pattern, workflow)
    prs = gh_json(
        "pr",
        "list",
        "--state",
        "open",
        "--limit",
        "100",
        "--json",
        "number,title,headRefName,isDraft,updatedAt,url,statusCheckRollup",
    )
    issues = gh_json(
        "issue",
        "list",
        "--state",
        "open",
        "--limit",
        "200",
        "--json",
        "number,title,labels,createdAt,url",
    )
    own = (
        None
        if prs is None
        else [p for p in prs if not p["headRefName"].startswith("dependabot")]
    )
    bots = (
        None
        if prs is None
        else [p for p in prs if p["headRefName"].startswith("dependabot")]
    )
    plan_rows = plan_changes(own, base)
    local_rows = local_state(base)
    ok_gh = run("gh", "auth", "status") is not None

    # Stats
    tiles = []
    if dep["tag"]:
        tiles += [
            (dep["tag"], "latest release tag", "ok" if dep["on_base"] else "bad"),
            (
                str(len(dep["ahead"])),
                f"commits on {base} since the tag",
                "ok" if not dep["ahead"] else "warn",
            ),
        ]
    tiles += [
        count_tile(own, "open PRs", 0),
        count_tile(issues, "open issues", 0),
        count_tile(bots, "Dependabot PRs", 5),
    ]
    stats = "".join(
        f'<div class="stat {k}"><b>{e(v)}</b><span>{e(t)}</span></div>'
        for v, t, k in tiles
    )

    # Release tag and deploy workflow
    notes = []
    if dep["tag"] and dep["on_base"] is False:
        notes.append(
            f'<p class="call">Tag {e(dep["tag"])} is not contained in <code>{e(base)}</code>.</p>'
        )
    if dep["run"]:
        r = dep["run"]
        result = r.get("conclusion") or r.get("status")
        kind = (
            "ok"
            if result == "success"
            else "bad"
            if result in ("failure", "cancelled")
            else "warn"
        )
        notes.append(
            f"<p>Last run of <code>{e(workflow)}</code>: {link(r['url'], r['headBranch'])} on {e(r['createdAt'][:10])} {tag(result, kind)}</p>"
        )
    elif dep.get("run_unavailable"):
        notes.append(
            f'<p class="call">Runs of <code>{e(workflow)}</code> are unavailable.</p>'
        )
    if dep["tag"]:
        deploy = "".join(notes) + table(
            ["Commit", "Message"],
            [(f"<code>{e(h)}</code>", e(s)) for h, s in dep["ahead"]],
            f"{base} matches the latest release tag.",
        )
    else:
        deploy = "".join(notes) or (
            f'<p class="muted">No tags matching <code>{e(args.tag_pattern)}</code>'
            " and no deploy workflow found.</p>"
        )

    # PRs
    pr_rows = (
        None
        if own is None
        else [
            (
                link(p["url"], f"#{p['number']}"),
                e(p["title"]) + (" " + tag("draft", "info") if p["isDraft"] else ""),
                ci_state(p.get("statusCheckRollup")),
                age(p["updatedAt"]),
            )
            for p in own
        ]
    )

    # Issues grouped by severity
    groups = {s: [] for s in SEVERITIES + ["unrated"]}
    for i in issues or []:
        sev = label_value(i["labels"], "severity:") or "unrated"
        evid = label_value(i["labels"], "evidence:")
        groups.setdefault(sev, []).append(
            (
                link(i["url"], f"#{i['number']}"),
                e(i["title"]),
                tag(
                    evid,
                    "ok"
                    if evid == "reproduced"
                    else "warn"
                    if evid == "observed"
                    else "info",
                )
                if evid
                else tag("no evidence label", "info"),
                age(i["createdAt"]),
            )
        )
    sev_kind = {"high": "bad", "medium": "warn", "low": "info", "unrated": "info"}
    issue_html = (
        "".join(
            f"<h3>{tag(name, sev_kind.get(name, 'info'))} {len(rows)}</h3>"
            + table(["Issue", "Title", "Evidence", "Created"], rows, "")
            for name, rows in groups.items()
            if rows
        )
        or '<p class="muted">No open issues.</p>'
    )
    if issues is None:
        issue_html = UNAVAILABLE

    bot_rows = [
        (link(p["url"], f"#{p['number']}"), e(p["title"]), age(p["updatedAt"]))
        for p in bots or []
    ]

    name = project_name()
    page = TEMPLATE.format(
        title=e(f"{name} status"),
        generated=e(dt.datetime.now().strftime("%Y-%m-%d %H:%M")),
        warning=""
        if ok_gh
        else '<p class="call">GitHub CLI is not authenticated: PRs and issues are missing.</p>',
        stats=stats,
        deploy=deploy,
        prs=UNAVAILABLE
        if pr_rows is None
        else table(["PR", "Title", "CI", "Updated"], pr_rows, "No open PRs."),
        issues=issue_html,
        plans=f'<p class="call">Unavailable: {e(base)} could not be read.</p>'
        if plan_rows is None
        else table(["Plan", "Change", "State"], plan_rows, f"No plans on {base}."),
        bots=UNAVAILABLE
        if bots is None
        else f"<details><summary>{len(bots)} open Dependabot PRs</summary>"
        + table(["PR", "Title", "Updated"], bot_rows, "None.")
        + "</details>",
        local=table(
            ["Kind", "Name", "State"],
            local_rows,
            f"No local branches ahead of {base} and no extra worktrees.",
        ),
    )
    out = args.output or default_output()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page)
    print(out)  # noqa: T201 - the output path is the script's result


TEMPLATE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
:root{{--bg:#f6f7f9;--surface:#fff;--subtle:#eef1f5;--line:#dde2e9;--text:#17202c;--muted:#5b6778;--accent:#1f5fd6;
--ok:#14794f;--ok-soft:#e0f3ea;--warn:#935f00;--warn-soft:#fbf0d9;--bad:#b3261e;--bad-soft:#fbe6e4;--info-soft:#e9ecf2}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{--bg:#12161c;--surface:#1b2129;--subtle:#242c36;--line:#343e4b;
--text:#e7ecf2;--muted:#a2aebd;--accent:#7fabf5;--ok:#62cf9f;--ok-soft:#17372a;--warn:#e7b65c;--warn-soft:#3b2e13;--bad:#f39a93;--bad-soft:#431f1c;--info-soft:#2a323d}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--text);font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}}
.wrap{{max-width:1040px;margin:0 auto;padding:36px 16px 72px}}h1{{font-size:1.9rem;margin:0 0 4px}}h2{{font-size:1.3rem;margin:44px 0 8px}}
h3{{font-size:1rem;margin:20px 0 6px}}a{{color:var(--accent)}}code{{font:.87em ui-monospace,Menlo,monospace;background:var(--subtle);padding:.1em .35em;border-radius:4px}}
.muted{{color:var(--muted)}}.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-top:22px}}
.stat{{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:13px 15px}}.stat b{{display:block;font-size:1.5rem;overflow-wrap:anywhere}}
.stat span{{color:var(--muted);font-size:.88rem}}.stat.ok b{{color:var(--ok)}}.stat.warn b{{color:var(--warn)}}.stat.bad b{{color:var(--bad)}}
.call{{background:var(--bad-soft);color:var(--bad);border-radius:8px;padding:10px 14px}}
.tbl{{overflow-x:auto;background:var(--surface);border:1px solid var(--line);border-radius:10px;margin:10px 0}}
table{{border-collapse:collapse;width:100%;font-size:.93rem}}th,td{{text-align:left;padding:8px 12px;border-bottom:1px solid var(--line);vertical-align:top}}
th{{font-size:.8rem;color:var(--muted);background:var(--subtle)}}tr:last-child td{{border-bottom:0}}
.tag{{display:inline-block;font-size:.77rem;font-weight:600;padding:2px 8px;border-radius:999px;white-space:nowrap}}
.ok{{background:var(--ok-soft);color:var(--ok)}}.warn{{background:var(--warn-soft);color:var(--warn)}}.bad{{background:var(--bad-soft);color:var(--bad)}}.info{{background:var(--info-soft);color:var(--muted)}}
.stat.ok,.stat.warn,.stat.bad{{background:var(--surface)}}summary{{cursor:pointer;color:var(--muted)}}
footer{{margin-top:48px;color:var(--muted);font-size:.85rem;border-top:1px solid var(--line);padding-top:14px}}
</style></head><body><div class="wrap">
<h1>{title}</h1><p class="muted">Generated {generated} from git and GitHub. Do not edit by hand; regenerate it.</p>
{warning}<div class="stats">{stats}</div>
<h2>Release tag and deploy workflow</h2>{deploy}
<h2>Open pull requests</h2>{prs}
<h2>Open issues</h2>{issues}
<h2>Plans</h2>{plans}
<h2>Dependabot</h2>{bots}
<h2>Local</h2>{local}
<footer>Generated by the <code>status-overview</code> skill.</footer>
</div></body></html>
"""

if __name__ == "__main__":
    main()
