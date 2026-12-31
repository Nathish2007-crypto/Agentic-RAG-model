import re
import time
from dataclasses import asdict

import requests
from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from agent.synthesizer import answer
from llm import get_chat
from tools.github import fetch_commits, fetch_issues

app = FastAPI(title="Agentic RAG")


class AskRequest(BaseModel):
    repo: str
    question: str


# 5-minute cache so repeated questions don't hit GitHub rate limits
_cache = {}
CACHE_SECONDS = 300


def get_evidence(repo):
    now = time.time()
    if repo in _cache and now - _cache[repo][0] < CACHE_SECONDS:
        return _cache[repo][1]
    evidence = fetch_issues(repo) + fetch_commits(repo)
    _cache[repo] = (now, evidence)
    return evidence


@app.post("/api/ask")
def ask(req: AskRequest):
    repo = req.repo.strip()
    question = req.question.strip()

    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        raise HTTPException(400, "Repo must look like owner/name")
    if not question:
        raise HTTPException(400, "Question is empty")

    try:
        evidence = get_evidence(repo)
    except requests.HTTPError as e:
        raise HTTPException(502, f"GitHub error {e.response.status_code}. Check the repo name or your token.")

    result = answer(question, evidence, get_chat())
    return {
        "answer": result.text,
        "cited": result.cited,
        "bad_citations": result.bad_citations,
        "evidence": [asdict(e) for e in result.evidence],
    }


# Serves the web page from the static folder.
# Keep this line last so it doesn't block the /api routes.
app.mount("/", StaticFiles(directory="static", html=True), name="static")