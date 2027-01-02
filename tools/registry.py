"""Every tool the agent can pick from. To add a new source later (Gmail, Calendar),
write its fetch function and add one entry here. Nothing else needs to change."""
from tools.github import fetch_commits, fetch_merged_prs, fetch_open_issues, fetch_releases
from tools.gmail import fetch_emails

TOOLS = {
    "open_issues": {
        "description": "Open issues: bugs, blockers and feature requests that are still pending",
        "fn": fetch_open_issues,
    },
    "merged_prs": {
        "description": "Recently merged pull requests: features and fixes that actually landed",
        "fn": fetch_merged_prs,
    },
    "recent_commits": {
        "description": "Latest commits on the main branch: day-to-day changes",
        "fn": fetch_commits,
    },
    "releases": {
        "description": "Published releases with version numbers and release notes",
        "fn": fetch_releases,
    },
    "gmail": {
        "description": "Emails in the user's own Gmail that mention this project: "
                       "GitHub notification emails, messages from teammates, deadlines",
        "fn": fetch_emails,
    },
}