const form = document.getElementById("ask-form");
const btn = document.getElementById("ask-btn");
const statusEl = document.getElementById("status");
const results = document.getElementById("results");
const answerEl = document.getElementById("answer");
const warningEl = document.getElementById("warning");
const evidenceEl = document.getElementById("evidence");
const evCount = document.getElementById("ev-count");
const planPanel = document.getElementById("plan-panel");
const planEl = document.getElementById("plan");
const planNote = document.getElementById("plan-note");
const memoryNote = document.getElementById("memory-note");
const repoInput = document.getElementById("repo");
const questionInput = document.getElementById("question");
const historyPanel = document.getElementById("history-panel");
const historyEl = document.getElementById("history");

// Text from GitHub, Gmail and the LLM is untrusted, so escape it before putting it in HTML
function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text ?? "";
  return div.innerHTML;
}

function safeUrl(url) {
  return typeof url === "string" && url.startsWith("https://") ? url : "#";
}

// Escape, then turn bullets, **bold**, `code`, new lines and [3] citations into HTML
function renderAnswer(text, evidence) {
  let html = escapeHtml(text);
  html = html.replace(/^\s*[*-] /gm, "• ");
  html = html.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  html = html.replace(/`([^`]+)`/g, "<code>$1</code>");
  html = html.replace(/\[(\d+)\]/g, (match, n) => {
    const i = Number(n);
    if (i < 1 || i > evidence.length) return match;
    return `<a class="cite" href="#ev-${i}" data-n="${i}">[${i}]</a>`;
  });
  return html.replace(/\n/g, "<br>");
}

function renderEvidence(evidence, cited) {
  evCount.textContent = `(${evidence.length})`;
  evidenceEl.innerHTML = evidence.map((e, idx) => {
    const n = idx + 1;
    const isCited = cited.includes(n);
    const linkText = e.source === "gmail" ? "Open in Gmail" : "Open on GitHub";
    return `
      <details class="ev-item ${isCited ? "cited" : ""}" id="ev-${n}">
        <summary><span class="num">[${n}]</span>${escapeHtml(e.title)}</summary>
        <div class="ev-body">
          <p class="ev-meta">${escapeHtml(e.source)} · ${escapeHtml(e.timestamp)}</p>
          <pre>${escapeHtml(e.snippet)}</pre>
          <a href="${safeUrl(e.url)}" target="_blank" rel="noopener">${linkText}</a>
        </div>
      </details>`;
  }).join("");
}

// Shows the sub-questions the agent made and which tool it picked for each
function renderPlan(steps, usedFallback) {
  planEl.innerHTML = steps.map((s) => {
    const result = s.error
      ? `<span class="tool-error">failed: ${escapeHtml(s.error)}</span>`
      : `<span class="tool-found">${s.found} found</span>`;
    return `<li>${escapeHtml(s.question)}<span class="tool-chip">${escapeHtml(s.tool)}</span>${result}</li>`;
  }).join("");
  planNote.hidden = !usedFallback;
  planNote.textContent = "The planner's reply couldn't be read, so every tool was used.";
  planPanel.hidden = false;
}

// Tells the user which earlier answers the agent remembered
function renderMemory(memories) {
  if (!memories || !memories.length) {
    memoryNote.hidden = true;
    return;
  }
  const list = memories.map((m) => `"${m.question}"`).join(", ");
  memoryNote.textContent = `Remembered ${memories.length} earlier question(s) about this repo: ${list}`;
  memoryNote.hidden = false;
}

// Loads past questions for the repo; clicking one puts it back in the question box
async function loadHistory(repo) {
  if (!/^[\w.-]+\/[\w.-]+$/.test(repo)) {
    historyPanel.hidden = true;
    return;
  }
  try {
    const res = await fetch(`/api/history?repo=${encodeURIComponent(repo)}`);
    if (!res.ok) return;
    const { history } = await res.json();
    historyEl.innerHTML = history
      .map((h) => `<li><button type="button" title="${escapeHtml(h.created_at)}">${escapeHtml(h.question)}</button></li>`)
      .join("");
    historyPanel.hidden = history.length === 0;
  } catch {
    historyPanel.hidden = true;
  }
}

historyEl.addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  questionInput.value = button.textContent;
  questionInput.focus();
});

repoInput.addEventListener("change", () => loadHistory(repoInput.value.trim()));
loadHistory(repoInput.value.trim());

// Clicking [3] in the answer opens evidence 3 and highlights it
answerEl.addEventListener("click", (event) => {
  const link = event.target.closest("a.cite");
  if (!link) return;
  event.preventDefault();
  const item = document.getElementById(`ev-${link.dataset.n}`);
  item.open = true;
  item.scrollIntoView({ behavior: "smooth", block: "center" });
  item.classList.add("flash");
  setTimeout(() => item.classList.remove("flash"), 1200);
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const repo = repoInput.value.trim();
  const question = questionInput.value.trim();

  btn.disabled = true;
  statusEl.className = "";
  statusEl.textContent = "Planning, fetching data and writing the answer...";
  planPanel.hidden = true;
  results.hidden = true;

  try {
    const res = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ repo, question }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Something went wrong");

    renderPlan(data.plan, data.plan_fallback);
    renderMemory(data.memories_used);
    answerEl.innerHTML = renderAnswer(data.answer, data.evidence);
    renderEvidence(data.evidence, data.cited);

    if (data.bad_citations.length) {
      warningEl.hidden = false;
      warningEl.textContent = `The model cited evidence that doesn't exist: ${data.bad_citations.join(", ")}`;
    } else {
      warningEl.hidden = true;
    }

    results.hidden = false;
    statusEl.textContent = "";
    loadHistory(repo);
  } catch (err) {
    statusEl.className = "error";
    statusEl.textContent = err.message;
  } finally {
    btn.disabled = false;
  }
});