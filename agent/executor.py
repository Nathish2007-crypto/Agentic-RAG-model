"""Runs the tools from the plan in parallel and collects the evidence."""
import time
from concurrent.futures import ThreadPoolExecutor

from tools.registry import TOOLS

CACHE_SECONDS = 300  # reuse results for 5 minutes so we don't hit GitHub rate limits
_cache = {}


def _run_tool(repo, tool):
    key = (repo, tool)
    now = time.time()
    if key in _cache and now - _cache[key][0] < CACHE_SECONDS:
        return _cache[key][1]
    evidence = TOOLS[tool]["fn"](repo)
    _cache[key] = (now, evidence)
    return evidence


def execute(repo, plan):
    """Returns (evidence, steps). Each tool runs once even if several sub-questions use it."""
    tools = list(dict.fromkeys(step["tool"] for step in plan))
    results, errors = {}, {}

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {tool: pool.submit(_run_tool, repo, tool) for tool in tools}
        for tool, future in futures.items():
            try:
                results[tool] = future.result()
            except Exception as e:  # one broken tool shouldn't sink the whole answer
                results[tool] = []
                errors[tool] = str(e)[:200]

    evidence, seen = [], set()
    for tool in tools:
        for e in results[tool]:
            if e.id not in seen:
                seen.add(e.id)
                evidence.append(e)

    steps = [
        {**step, "found": len(results[step["tool"]]), "error": errors.get(step["tool"])}
        for step in plan
    ]
    return evidence, steps