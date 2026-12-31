"""GitHub tools: each function fetches one kind of live data from the GitHub API."""
import os

import requests

from models import Evidence

API = "https://api.github.com"


def _headers():
    h = {"Accept": "application/vnd.github+json",
         "X-GitHub-Api-Version": "2022-11-28"}
    token = os.getenv("GITHUB_TOKEN")
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _clip(text, limit=600):
    text = (text or "").replace("\r", "").strip()
    return text if len(text) <= limit else text[:limit] + "..."


def _get(path, params):
    r = requests.get(f"{API}{path}", headers=_headers(), params=params, timeout=15)
    r.raise_for_status()
    return r.json()


def fetch_open_issues(repo, limit=20):
    """Open issues only (GitHub mixes PRs into /issues, so we skip those)."""
    items = _get(f"/repos/{repo}/issues",
                 {"state": "open", "sort": "updated", "per_page": limit})
    out = []
    for it in items:
        if "pull_request" in it:
            continue
        labels = ", ".join(l["name"] for l in it.get("labels", [])) or "none"
        out.append(Evidence(
            id=f"gh-issue-{it['number']}",
            source="github issues",
            title=f"Issue #{it['number']}: {it['title']} [open]",
            snippet=_clip(f"Labels: {labels}\n{it.get('body') or ''}"),
            url=it["html_url"],
            timestamp=it["updated_at"],
        ))
    return out


def fetch_merged_prs(repo, limit=20):
    """Pull requests that were actually merged, newest first."""
    items = _get(f"/repos/{repo}/pulls",
                 {"state": "closed", "sort": "updated", "direction": "desc", "per_page": limit})
    out = []
    for pr in items:
        if not pr.get("merged_at"):
            continue  # closed without merging
        author = (pr.get("user") or {}).get("login", "unknown")
        out.append(Evidence(
            id=f"gh-pr-{pr['number']}",
            source="github pull requests",
            title=f"PR #{pr['number']} by {author}: {pr['title']} [merged]",
            snippet=_clip(pr.get("body") or ""),
            url=pr["html_url"],
            timestamp=pr["merged_at"],
        ))
    return out


def fetch_commits(repo, limit=15):
    """Latest commits on the default branch."""
    items = _get(f"/repos/{repo}/commits", {"per_page": limit})
    out = []
    for c in items:
        msg = c["commit"]["message"]
        first = msg.splitlines()[0] if msg else "(no message)"
        author = (c["commit"].get("author") or {}).get("name", "unknown")
        out.append(Evidence(
            id=f"gh-commit-{c['sha'][:7]}",
            source="github commits",
            title=f"Commit {c['sha'][:7]} by {author}: {first}",
            snippet=_clip(msg),
            url=c["html_url"],
            timestamp=c["commit"]["committer"]["date"],
        ))
    return out


def fetch_releases(repo, limit=10):
    """Published releases and their notes."""
    items = _get(f"/repos/{repo}/releases", {"per_page": limit})
    out = []
    for rel in items:
        name = rel.get("name") or rel.get("tag_name") or "unnamed release"
        out.append(Evidence(
            id=f"gh-release-{rel['id']}",
            source="github releases",
            title=f"Release {name} ({rel.get('tag_name', '')})",
            snippet=_clip(rel.get("body") or ""),
            url=rel["html_url"],
            timestamp=rel.get("published_at") or rel.get("created_at") or "",
        ))
    return out