"""Run this once to sign in to Gmail. It opens your browser and saves token.json."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from tools.gmail import CREDENTIALS_FILE, SCOPES, TOKEN_FILE

if not CREDENTIALS_FILE.exists():
    print(f"credentials.json not found. Put it here: {CREDENTIALS_FILE}")
    sys.exit(1)

flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_FILE), SCOPES)
creds = flow.run_local_server(port=0)
TOKEN_FILE.write_text(creds.to_json())

profile = build("gmail", "v1", credentials=creds, cache_discovery=False) \
    .users().getProfile(userId="me").execute()
print("Gmail connected as", profile["emailAddress"])
print("token.json saved. Keep it out of GitHub.")