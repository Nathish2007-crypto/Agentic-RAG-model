# Agentic RAG over live data

Ask a question about a software project and get an answer where every claim links back to its source. The agent breaks your question into smaller ones, decides which data source can answer each, pulls live data from GitHub and Gmail, and writes a cited answer. It also remembers what you asked before, so it can tell you what changed since last time.

![Screenshot of the app](docs/screenshot.png)

## What it does

- **Plans before it fetches.** The LLM splits a question like "What shipped recently and is anything blocking a release?" into sub-questions and picks one tool for each.
- **Uses live data.** Nothing is pre-indexed. Issues, pull requests, commits, releases and emails are fetched when you ask.
- **Cites everything.** Each sentence in the answer ends with a number like [3] that opens the exact issue, commit or email it came from.
- **Catches made-up citations.** If the model cites a number that doesn't exist, the app flags it instead of hiding it.
- **Remembers.** Past questions and answers are stored per repo. Related ones are passed to the model so it can say "last time 1.69 was the newest, now 1.70 is out".

## How it works

```mermaid
flowchart LR
    Q[User question] --> M[(Memory<br/>SQLite)]
    Q --> P[Planner<br/>LLM splits the question<br/>and picks tools]
    P --> T1[open_issues]
    P --> T2[merged_prs]
    P --> T3[recent_commits]
    P --> T4[releases]
    P --> T5[gmail]
    T1 & T2 & T3 & T4 & T5 --> E[Evidence list]
    E --> S[Synthesizer<br/>LLM writes a cited answer]
    M --> S
    S --> C[Citation check]
    C --> A[Answer + plan + evidence<br/>shown in the browser]
    A --> M
```

1. **Memory lookup.** Finds earlier questions about the same repo that share keywords with the new one.
2. **Plan.** The LLM returns a small JSON plan: a list of sub-questions, each with one tool name. Unknown tool names are dropped. If the plan can't be read at all, every tool is used as a fallback.
3. **Retrieve.** The chosen tools run in parallel. Each tool runs once even if two sub-questions need it, and results are cached for 5 minutes. If one tool fails, the others still return.
4. **Synthesize.** The LLM gets the numbered evidence, the sub-questions and any remembered answers, and writes the answer with citations.
5. **Check.** Citation numbers are parsed and compared with the evidence list. `[2, 4]` is normalized to `[2][4]` so each one links.
6. **Save.** The question, plan and answer go into memory for next time.

## Project layout

```
main.py                FastAPI app: /api/ask, /api/history, serves the page
llm.py                 LLM client (any OpenAI-compatible API) with timeout and retries
models.py              Evidence and Answer data classes

agent/
  planner.py           Decomposes the question and picks tools
  executor.py          Runs tools in parallel, caches, collects evidence
  synthesizer.py       Writes the cited answer and checks citations
  memory.py            SQLite memory: save, recent, related

tools/
  registry.py          The list of tools the planner can choose from
  github.py            Open issues, merged PRs, commits, releases
  gmail.py             Emails that mention the repo (read-only)

static/                index.html, style.css, script.js (no framework)

tests/
  test_agent.py        Planner, executor, API and memory tests with fake data
  check_llm.py         Checks your LLM key and model work
  check_gemini.py      Calls Gemini's own endpoint directly
  auth_gmail.py        One-time Gmail sign-in
```

## Setup

You need Python 3.11 or newer.

### 1. Install

```bash
git clone https://github.com/Nathish2007-crypto/Agentic-RAG-model.git
cd Agentic-RAG-model
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
```

### 2. Add your keys

Copy `.env.example` to `.env` and fill it in:

| Variable | Where to get it |
|---|---|
| `GITHUB_TOKEN` | GitHub → Settings → Developer settings → Fine-grained tokens. Read-only access to public repos is enough. |
| `LLM_API_KEY` | A free key from [Google AI Studio](https://aistudio.google.com/apikey). |
| `LLM_BASE_URL` | Already set for Gemini. Any OpenAI-compatible API works (Groq, OpenAI, etc.). |
| `LLM_MODEL` | A chat model your key can use. Run `python tests/check_llm.py` to test it. |

### 3. Connect Gmail (optional)

Skip this and the app still works. The `gmail` step will just show as not connected.

1. In [Google Cloud Console](https://console.cloud.google.com), create a project and enable the **Gmail API**.
2. In **Google Auth Platform**, set the audience to External, keep it in Testing, and add your own email as a test user.
3. Under **Clients**, create a **Desktop app** client, download the JSON, and save it as `credentials.json` in the project folder.
4. Run `python tests/auth_gmail.py` and sign in. This saves `token.json`.

The app only asks for read-only access and only reads each email's subject, sender and Gmail's short preview. Apps in Testing mode need you to sign in again about once a week.

### 4. Run

```bash
uvicorn main:app --reload
```

Open http://localhost:8000. API docs are at http://localhost:8000/docs.

## Example questions

| Repo | Question |
|---|---|
| `streamlit/streamlit` | What shipped in the latest release and what bugs are still open? |
| `fastapi/fastapi` | What has this project been working on recently? |
| your own repo | What changed recently and did I get any emails about it? |

## Design choices

- **Live retrieval instead of a vector index.** The data changes every day, so it's fetched at question time. Caching for 5 minutes keeps GitHub's rate limits in check.
- **The LLM picks tools, the code enforces them.** The planner can only choose names from `tools/registry.py`. A bad plan falls back to all tools instead of failing.
- **Citations are checked, not trusted.** The answer is parsed after generation, and any citation that points to nothing is shown as a warning.
- **Fetched text is treated as data.** Issues and emails are wrapped in `<evidence>` tags, and the prompt tells the model to ignore instructions inside them. The frontend escapes all text before showing it.
- **Memory can be out of date, so it's never cited.** Old answers are passed in only for comparison, with their old citation numbers removed.
- **Adding a source is one file and one registry entry.** The planner, executor and UI pick it up without other changes.

## Tests

```bash
python tests/test_agent.py
```

This runs the planner parsing, parallel executor, API and memory with fake tools and a fake LLM, so it needs no keys or internet.

## Limitations and next steps

- Memory matches on keywords. Embeddings would find related questions that use different words.
- Gmail search looks for the repo name, so emails that talk about the project without naming it are missed.
- It's built for one user running it locally. Hosting it would need per-user sign-in and storage.
- On Gemini's free tier, Google may use the text you send to improve its products. Use a paid key or another provider for private data.
- More sources could plug in the same way: Google Calendar for deadlines, Notion or Jira for tasks.

## Tech stack

Python, FastAPI, SQLite, Gemini through its OpenAI-compatible API, GitHub REST API, Gmail API, and plain HTML, CSS and JavaScript.
