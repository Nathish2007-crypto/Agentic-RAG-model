import re
from dataclasses import asdict

import openai
from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from agent.executor import execute
from agent.planner import make_plan
from agent.synthesizer import answer
from llm import get_chat

app = FastAPI(title="Agentic RAG")


class AskRequest(BaseModel):
    repo: str
    question: str


@app.post("/api/ask")
def ask(req: AskRequest):
    repo = req.repo.strip()
    question = req.question.strip()

    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        raise HTTPException(400, "Repo must look like owner/name")
    if not question:
        raise HTTPException(400, "Question is empty")

    chat = get_chat()
    try:
        # 1. Decompose: LLM splits the question and picks tools
        plan, used_fallback = make_plan(question, chat)

        # 2. Retrieve: run the chosen tools in parallel
        evidence, steps = execute(repo, plan)
        if not evidence and all(s["error"] for s in steps):
            raise HTTPException(502, f"GitHub error: {steps[0]['error']}")

        # 3. Synthesize: cited answer from the evidence
        result = answer(question, evidence, chat, [s["question"] for s in steps])
    except openai.APIError as e:
        raise HTTPException(503, f"The AI model is busy or unreachable. Try again in a minute. ({type(e).__name__})")

    return {
        "plan": steps,
        "plan_fallback": used_fallback,
        "answer": result.text,
        "cited": result.cited,
        "bad_citations": result.bad_citations,
        "evidence": [asdict(e) for e in result.evidence],
    }


# Serves the web page from the static folder.
# Keep this line last so it doesn't block the /api routes.
app.mount("/", StaticFiles(directory="static", html=True), name="static")