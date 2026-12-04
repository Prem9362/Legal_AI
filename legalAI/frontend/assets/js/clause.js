const clauseForm = document.getElementById("clauseForm");
const clauseName = document.getElementById("clauseName");
const searchBtn = document.getElementById("clauseSearchBtn");
const statusEl = document.getElementById("clauseStatus");
const results = document.getElementById("clauseResults");
const briefEl = document.getElementById("clauseBrief");
const sourcesEl = document.getElementById("clauseSources");

clauseForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const clause = clauseName.value.trim();
  if (!clause) return;

  searchBtn.disabled = true;
  statusEl.textContent = "Searching the uploaded contract...";
  statusEl.className = "status";
  results.hidden = true;
  sourcesEl.replaceChildren();

  try {
    const response = await fetch("/api/clause", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ clause })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Clause search failed.");

    briefEl.textContent = data.brief;
    (data.chunks || []).forEach((text) => {
      const source = document.createElement("div");
      source.className = "clause-source";
      source.textContent = text;
      sourcesEl.appendChild(source);
    });
    results.hidden = false;
    statusEl.textContent = "Search complete.";
    statusEl.className = "status ok";
  } catch (error) {
    statusEl.textContent = error.message || "Clause search failed.";
    statusEl.className = "status err";
  } finally {
    searchBtn.disabled = false;
  }
});
