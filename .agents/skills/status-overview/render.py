"""Render a read-only project status overview as a local HTML page.

Data comes from git and the GitHub CLI; nothing is written except the output
file. Usage: python3 .agents/skills/status-overview/render.py [--no-fetch]
"""

import datetime as dt
import html
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "data" / "status" / "overview.html"
SEVERITIES = ["high", "medium", "low"]
EVIDENCE = ["reproduced", "observed", "code-read"]


def run(*cmd):
    """Return stdout, or None when the command fails."""
    try:
        res = subprocess.run(  # noqa: S603 - fixed git/gh commands from this script
            cmd, cwd=ROOT, capture_output=True, text=True, timeout=60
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
    days = (
        dt.datetime.now(dt.UTC) - dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    ).days
    return "heute" if days == 0 else f"vor {days} T."


def deployment():
    """Collect the latest deploy tag, commits since it and the last deploy run."""
    tags = run("git", "tag", "--list", "v*", "--sort=-creatordate")
    latest = tags.splitlines()[0] if tags else None
    info = {"tag": latest, "ahead": [], "on_main": None}
    if latest:
        info["on_main"] = (
            run("git", "merge-base", "--is-ancestor", latest, "origin/main") is not None
        )
        log = run(
            "git", "log", "--format=%h\t%s", f"{latest}..origin/main", "--no-merges"
        )
        info["ahead"] = (
            [line.split("\t", 1) for line in log.splitlines()] if log else []
        )
        info["date"] = run("git", "log", "-1", "--format=%cs", latest)
    runs = gh_json(
        "run",
        "list",
        "--workflow",
        "deploy-production.yml",
        "--limit",
        "1",
        "--json",
        "headBranch,conclusion,status,createdAt,url",
    )
    info["run"] = runs[0] if runs else None
    return info


def ci_state(rollup):
    """Summarize a PR's status checks as one badge."""
    states = [
        (c.get("conclusion") or c.get("state") or c.get("status") or "").upper()
        for c in rollup or []
    ]
    if not states:
        return tag("keine Checks", "info")
    if any(s in ("FAILURE", "ERROR", "CANCELLED", "TIMED_OUT") for s in states):
        return tag("rot", "bad")
    if all(s in ("SUCCESS", "NEUTRAL", "SKIPPED") for s in states):
        return tag("grün", "ok")
    return tag("läuft", "warn")


def label_value(labels, prefix):
    """Return the value of the first label with the given prefix."""
    for item in labels:
        if item["name"].startswith(prefix):
            return item["name"][len(prefix) :]
    return None


def plans():
    """Read the active plan table from docs/plans/README.md."""
    readme = ROOT / "docs" / "plans" / "README.md"
    if not readme.exists():
        return []
    rows = re.findall(
        r"^\| \[(.+?)\]\((.+?)\) \| (.+?) \| (.+?) \|$", readme.read_text(), re.M
    )
    return [(e(title), e(date), e(status)) for title, _, date, status in rows]


def local_state():
    """List local branches and worktrees that are not plain main."""
    rows = []
    refs = run("git", "for-each-ref", "--format=%(refname:short)", "refs/heads") or ""
    for branch in refs.splitlines():
        count = run("git", "rev-list", "--count", f"origin/main..{branch}")
        if count and count != "0":
            rows.append(("Branch", e(branch), f"{count} Commits nicht auf main"))
    porcelain = run("git", "worktree", "list", "--porcelain") or ""
    for path in re.findall(r"^worktree (.+)$", porcelain, re.M)[1:]:
        dirty = run("git", "-C", path, "status", "--porcelain")
        n = len(dirty.splitlines()) if dirty else 0
        rows.append(
            (
                "Worktree",
                e(Path(path).relative_to(ROOT) if path.startswith(str(ROOT)) else path),
                f"{n} uncommittete Dateien" if n else "sauber",
            )
        )
    return rows


def main():
    """Collect all sources and write the overview page."""
    if "--no-fetch" not in sys.argv:
        run("git", "fetch", "--quiet", "--tags", "origin")
    dep = deployment()
    prs = (
        gh_json(
            "pr",
            "list",
            "--state",
            "open",
            "--limit",
            "100",
            "--json",
            "number,title,headRefName,isDraft,updatedAt,url,statusCheckRollup",
        )
        or []
    )
    issues = (
        gh_json(
            "issue",
            "list",
            "--state",
            "open",
            "--limit",
            "200",
            "--json",
            "number,title,labels,createdAt,url",
        )
        or []
    )
    own = [p for p in prs if not p["headRefName"].startswith("dependabot")]
    bots = [p for p in prs if p["headRefName"].startswith("dependabot")]
    plan_rows = plans()
    local_rows = local_state()
    ok_gh = run("gh", "auth", "status") is not None

    # Stats
    tiles = [
        (
            dep["tag"] or "–",
            "letzter Deploy-Tag",
            "ok" if dep.get("on_main") else "bad",
        ),
        (
            str(len(dep["ahead"])),
            "Commits auf main seit dem Tag",
            "ok" if not dep["ahead"] else "warn",
        ),
        (str(len(own)), "offene PRs", ""),
        (str(len(issues)), "offene Issues", ""),
        (str(len(bots)), "Dependabot-PRs", "warn" if len(bots) > 5 else ""),
    ]
    stats = "".join(
        f'<div class="stat {k}"><b>{e(v)}</b><span>{e(t)}</span></div>'
        for v, t, k in tiles
    )

    # Deployment
    notes = []
    if dep["tag"] and dep.get("on_main") is False:
        notes.append(
            f'<p class="call">Der Tag {e(dep["tag"])} ist nicht in <code>main</code> enthalten.</p>'
        )
    if dep.get("run"):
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
            f"<p>Letzter Deploy-Lauf: {link(r['url'], r['headBranch'])} am {e(r['createdAt'][:10])} {tag(result, kind)}</p>"
        )
    ahead = table(
        ["Commit", "Nachricht"],
        [(f"<code>{e(h)}</code>", e(s)) for h, s in dep["ahead"]],
        "main entspricht dem letzten Deploy-Tag.",
    )

    # PRs
    pr_rows = [
        (
            link(p["url"], f"#{p['number']}"),
            e(p["title"]) + (" " + tag("Entwurf", "info") if p["isDraft"] else ""),
            ci_state(p.get("statusCheckRollup")),
            age(p["updatedAt"]),
        )
        for p in own
    ]

    # Issues grouped by severity
    groups = {s: [] for s in SEVERITIES + ["unbewertet"]}
    for i in issues:
        sev = label_value(i["labels"], "severity:") or "unbewertet"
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
                else tag("ohne Stufe", "info"),
                age(i["createdAt"]),
            )
        )
    sev_kind = {"high": "bad", "medium": "warn", "low": "info", "unbewertet": "info"}
    issue_html = (
        "".join(
            f"<h3>{tag(name, sev_kind.get(name, 'info'))} {len(rows)}</h3>"
            + table(["Issue", "Titel", "Beweis", "Erstellt"], rows, "")
            for name, rows in groups.items()
            if rows
        )
        or '<p class="muted">Keine offenen Issues.</p>'
    )

    bot_rows = [
        (link(p["url"], f"#{p['number']}"), e(p["title"]), age(p["updatedAt"]))
        for p in bots
    ]

    page = TEMPLATE.format(
        generated=e(dt.datetime.now().strftime("%d.%m.%Y %H:%M")),
        warning=""
        if ok_gh
        else '<p class="call">GitHub CLI nicht angemeldet: PRs und Issues fehlen.</p>',
        stats=stats,
        deploy="".join(notes) + ahead,
        prs=table(["PR", "Titel", "CI", "Aktualisiert"], pr_rows, "Keine offenen PRs."),
        issues=issue_html,
        plans=table(["Plan", "Datum", "Status"], plan_rows, "Keine aktiven Pläne."),
        bots=f"<details><summary>{len(bots)} offene Dependabot-PRs</summary>"
        + table(["PR", "Titel", "Aktualisiert"], bot_rows, "Keine.")
        + "</details>",
        local=table(
            ["Art", "Name", "Zustand"],
            local_rows,
            "Keine lokalen Branches oder Worktrees außerhalb von main.",
        ),
    )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(page)
    print(OUT)  # noqa: T201 - the output path is the script's result


TEMPLATE = """<!doctype html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Surf Analytics Status</title>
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
<h1>Surf Analytics Status</h1><p class="muted">Erzeugt am {generated} aus git und GitHub. Nicht von Hand bearbeiten, neu erzeugen.</p>
{warning}<div class="stats">{stats}</div>
<h2>Deployment</h2>{deploy}
<h2>Offene Pull Requests</h2>{prs}
<h2>Offene Issues</h2>{issues}
<h2>Aktive Pläne</h2>{plans}
<h2>Dependabot</h2>{bots}
<h2>Lokal</h2>{local}
<footer>Erzeugt von <code>.agents/skills/status-overview/render.py</code>.</footer>
</div></body></html>
"""

if __name__ == "__main__":
    main()
