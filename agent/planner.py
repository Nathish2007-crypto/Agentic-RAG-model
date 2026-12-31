"""Decomposer: asks the LLM to split a question into sub-questions and pick a tool for each."""
import json
import re

from tools.registry import TOOLS

MAX_STEPS = 4

SYSTEM = """You plan how to answer a question about a GitHub repository.
Split the question into 1 to 4 short sub-questions. For each one, pick the ONE tool
from the list below that can answer it. Use as few sub-questions as the question needs.

Tools:
TOOL_LIST

Reply with JSON only, no other text, in exactly this shape:
[{"question": "short sub-question", "tool": "tool_name"}]"""


def _system_prompt():
    tool_list = "\n".join(f"- {name}: {t['description']}" for name, t in TOOLS.items())
    return SYSTEM.replace("TOOL_LIST", tool_list)


def parse_plan(text):
    """Pull the JSON list out of the LLM reply. Returns None if it's unusable."""
    match = re.search(r"\[.*\]", text or "", re.S)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    if not isinstance(data, list):
        return None

    steps = []
    for item in data:
        if not isinstance(item, dict):
            continue
        tool = item.get("tool")
        question = str(item.get("question", "")).strip()
        if tool in TOOLS and question:  # ignore made-up tool names
            steps.append({"question": question[:200], "tool": tool})
    return steps[:MAX_STEPS] or None


def make_plan(question, chat):
    """Returns (plan, used_fallback). If the LLM gives a bad plan, use every tool."""
    steps = parse_plan(chat(_system_prompt(), f"Question: {question}"))
    if steps:
        return steps, False
    return [{"question": question, "tool": name} for name in TOOLS], True