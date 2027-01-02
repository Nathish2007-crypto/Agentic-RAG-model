"""Gmail tool: finds emails that mention the project. Uses read-only access."""
import html
from datetime import datetime, timezone
from pathlib import Path

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from models import Evidence

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
ROOT = Path(__file__).resolve().parent.parent
CREDENTIALS_FILE = ROOT / "credentials.json"
TOKEN_FILE = ROOT / "token.json"

RECONNECT = "Run: python tests/auth_gmail.py"


def get_credentials():
    """Loads the saved sign-in from token.json and refreshes it if needed."""
    if not TOKEN_FILE.exists():
        raise RuntimeError(f"Gmail isn't connected yet. {RECONNECT}")
    creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    if creds.valid:
        return creds
    if creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
        except RefreshError:
            raise RuntimeError(f"Gmail sign-in expired. {RECONNECT}")
        TOKEN_FILE.write_text(creds.to_json())
        return creds
    raise RuntimeError(f"Gmail sign-in is not valid. {RECONNECT}")


def _query_for(repo):
    """Search for the repo name, e.g. "Agentic-RAG-model", in the last 90 days."""
    name = repo.split("/", 1)[-1]
    return f'"{name}" newer_than:90d'


def fetch_emails(repo, limit=15):
    service = build("gmail", "v1", credentials=get_credentials(), cache_discovery=False)
    found = service.users().messages().list(
        userId="me", q=_query_for(repo), maxResults=limit
    ).execute()

    out = []
    for m in found.get("messages", []):
        msg = service.users().messages().get(
            userId="me", id=m["id"], format="metadata", metadataHeaders=["Subject", "From"]
        ).execute()
        headers = {h["name"]: h["value"] for h in msg.get("payload", {}).get("headers", [])}
        sent = datetime.fromtimestamp(int(msg.get("internalDate", 0)) / 1000, tz=timezone.utc)
        out.append(Evidence(
            id=f"gmail-{m['id']}",
            source="gmail",
            title=f"Email: {headers.get('Subject', '(no subject)')} (from {headers.get('From', 'unknown')})",
            snippet=html.unescape(msg.get("snippet", "")),
            url=f"https://mail.google.com/mail/u/0/#all/{m['id']}",
            timestamp=sent.isoformat(),
        ))
    return out