"""Tests the planner, executor and API with fake data. Needs no keys or internet."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from fastapi.testclient import TestClient  # noqa: E402

import tempfile  # noqa: E402
from pathlib import Path  # noqa: E402

import main  # noqa: E402
from agent import memory  # noqa: E402
from agent import executor  # noqa: E402
from agent.planner import parse_plan  # noqa: E402
from models import Evidence  # noqa: E402
from tools.registry import TOOLS  # noqa: E402

# Use a throwaway database so tests never touch your real memory.db
memory.DB_FILE = Path(tempfile.mkdtemp()) / "test_memory.db"

# --- planner parsing ---
good = 'Sure!\n```json\n[{"question": "What is blocked?", "tool": "open_issues"},' \
       ' {"question": "Fake", "tool": "made_up_tool"}]\n```'
assert parse_plan(good) == [{"question": "What is blocked?", "tool": "open_issues"}]
assert parse_plan("no json here") is None
assert parse_plan('[{"question": "x", "tool": "nope"}]') is None

# --- fake tools so nothing hits GitHub ---
calls = []


def fake(kind, fail=False):
    def fn(repo):
        calls.append(kind)
        if fail:
            raise RuntimeError("404 Not Found")
        return [Evidence(f"{kind}-1", kind, f"{kind} item", "body", "https://github.com/x", "2026-12-01")]
    return fn


TOOLS["open_issues"]["fn"] = fake("issues")
TOOLS["merged_prs"]["fn"] = fake("prs")
TOOLS["recent_commits"]["fn"] = fake("commits")
TOOLS["releases"]["fn"] = fake("releases", fail=True)

# Same tool used twice runs once; a failing tool doesn't break the others
plan = [{"question": "a", "tool": "open_issues"},
        {"question": "b", "tool": "open_issues"},
        {"question": "c", "tool": "releases"}]
ev, steps = executor.execute("o/r", plan)
assert calls.count("issues") == 1, calls
assert len(ev) == 1 and steps[2]["error"] and steps[0]["found"] == 1, steps

# --- full API with a fake LLM ---
executor._cache.clear()


def fake_chat(system, user):
    if "plan how to answer" in system:
        return '[{"question": "What landed?", "tool": "merged_prs"}, {"question": "What is open?", "tool": "open_issues"}]'
    return "PRs landed [1]. Issues are open [2]. Fake [9]."


main.get_chat = lambda: fake_chat
client = TestClient(main.app)
r = client.post("/api/ask", json={"repo": "o/r", "question": "status?"})
assert r.status_code == 200, r.text
data = r.json()
assert [s["tool"] for s in data["plan"]] == ["merged_prs", "open_issues"], data["plan"]
assert data["cited"] == [1, 2] and data["bad_citations"] == [9], data
assert data["plan_fallback"] is False

# Bad plan from the LLM falls back to all tools
executor._cache.clear()
main.get_chat = lambda: (lambda s, u: "I can't do JSON" if "plan how" in s else "ok [1]")
data = client.post("/api/ask", json={"repo": "o/r", "question": "status?"}).json()
assert data["plan_fallback"] is True and len(data["plan"]) == len(TOOLS), data

# --- memory ---
# The two API calls above were saved; a related question should find them
hist = client.get("/api/history", params={"repo": "o/r"}).json()["history"]
assert len(hist) == 1 and hist[0]["question"] == "status?", hist  # same question twice shows once

memory.save("o/r", "What shipped in the latest release?", "Release 1.69 shipped [1].", [])
memory.save("other/repo", "What shipped in the latest release?", "Something else.", [])
found = memory.related("O/R", "Which release shipped last?")
assert len(found) == 1 and "1.69" in found[0]["answer"], found   # same repo only, case-insensitive
assert memory.related("o/r", "weather today") == []

# Memory reaches the LLM prompt, with old citation numbers stripped
seen = {}


def spy_chat(system, user):
    if "plan how" in system:
        return '[{"question": "Latest release?", "tool": "releases"}]'
    seen["user"] = user
    return "Now 1.70 is out [1]."


TOOLS["releases"]["fn"] = fake("releases")
executor._cache.clear()
main.get_chat = lambda: spy_chat
data = client.post("/api/ask", json={"repo": "o/r", "question": "What is the latest release?"}).json()
assert data["memories_used"] and "Release 1.69 shipped" in seen["user"] and "shipped [1]" not in seen["user"], seen
assert client.get("/api/history", params={"repo": "bad repo"}).status_code == 400

print("ok")
