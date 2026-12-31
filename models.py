from dataclasses import dataclass


@dataclass
class Evidence:
    """One piece of retrieved data. Every tool returns a list of these."""
    id: str          # e.g. "gh-issue-12"
    source: str      # "github", later "gmail", "calendar"
    title: str
    snippet: str     # short text the LLM reads
    url: str         # link shown next to the citation
    timestamp: str   # ISO date


@dataclass
class Answer:
    text: str
    evidence: list        # numbered list the LLM saw
    cited: list           # citation numbers that point to real evidence
    bad_citations: list   # numbers the LLM made up