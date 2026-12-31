"""GitHub tool: fetches issues, PRs and commits live from the GitHub API."""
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


def fetch_issues(repo, limit=20):
    items = _get(f"/repos/{repo}/issues",
                 {"state": "all", "sort": "updated", "per_page": limit})
    out = []
    for it in items:
        kind = "PR" if "pull_request" in it else "Issue"
        labels = ", ".join(l["name"] for l in it.get("labels", [])) or "none"
        out.append(Evidence(
            id=f"gh-{kind.lower()}-{it['number']}",
            source="github",
            title=f"{kind} #{it['number']}: {it['title']} [{it['state']}]",
            snippet=_clip(f"Labels: {labels}\n{it.get('body') or ''}"),
            url=it["html_url"],
            timestamp=it["updated_at"],
        ))
    return out


def fetch_commits(repo, limit=15):
    items = _get(f"/repos/{repo}/commits", {"per_page": limit})
    out = []
    for c in items:
        msg = c["commit"]["message"]
        first = msg.splitlines()[0] if msg else "(no message)"
        author = (c["commit"].get("author") or {}).get("name", "unknown")
        out.append(Evidence(
            id=f"gh-commit-{c['sha'][:7]}",
            source="github",
            title=f"Commit {c['sha'][:7]} by {author}: {first}",
            snippet=_clip(msg),
            url=c["html_url"],
            timestamp=c["commit"]["committer"]["date"],
        ))
    return out