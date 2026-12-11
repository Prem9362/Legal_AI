const form = document.getElementById("compareForm");
const documentA = document.getElementById("documentA");
const documentB = document.getElementById("documentB");
const fileA = document.getElementById("fileA");
const fileB = document.getElementById("fileB");
const button = document.getElementById("compareBtn");
const statusEl = document.getElementById("compareStatus");
const results = document.getElementById("compareResults");
const matchedList = document.getElementById("matchedList");
const changeSummary = document.getElementById("changeSummary");
const onlyA = document.getElementById("onlyA");
const onlyB = document.getElementById("onlyB");

function updateButtonState() {
  const hasOneSourceA = Boolean(documentA.value) !== Boolean(fileA.files.length);
  const hasOneSourceB = Boolean(documentB.value) !== Boolean(fileB.files.length);
  const sameSavedDocument = documentA.value && documentA.value === documentB.value;
  button.disabled = !(hasOneSourceA && hasOneSourceB) || Boolean(sameSavedDocument);
}

function connectSourceChoices(select, fileInput) {
  select.addEventListener("change", () => {
    if (select.value) fileInput.value = "";
    updateButtonState();
  });
  fileInput.addEventListener("change", () => {
    if (fileInput.files.length) select.value = "";
    updateButtonState();
  });
}

function sourceCard(clause, label, side) {
  const card = document.createElement("article");
  card.className = "compare-source" + (side ? " compare-source-" + side : "");
  const heading = document.createElement("div");
  heading.className = "compare-source-heading";
  const title = document.createElement("strong");
  title.textContent = label || "Contract";
  const reference = document.createElement("span");
  reference.textContent = (clause.clause_id ? clause.clause_id + " · " : "") + "Page " + (clause.page || "—");
  heading.append(title, reference);
  const text = document.createElement("p");
  text.textContent = clause.text || "No section text available.";
  card.append(heading, text);

  if (clause.possible_ocr_issue) {
    const badge = document.createElement("span");
    badge.className = "severity ocr-warning";
    badge.textContent = "Possible OCR issue";
    card.appendChild(badge);
    const note = document.createElement("p");
    note.className = "ocr-warning-note";
    note.textContent = "Check this wording against the source PDF page before treating it as a definite change.";
    card.appendChild(note);
  }
  return card;
}

function renderSummary(modified, possibleOcr, added, removed) {
  changeSummary.replaceChildren();
  [
    { value: modified, label: "Modified", style: "modified" },
    { value: possibleOcr, label: "Check OCR", style: "ocr" },
    { value: added, label: "Added in B", style: "added" },
    { value: removed, label: "Removed from B", style: "removed" }
  ].forEach((item) => {
    const tile = document.createElement("div");
    tile.className = "change-stat change-stat-" + item.style;
    const value = document.createElement("strong");
    value.textContent = item.value;
    const label = document.createElement("span");
    label.textContent = item.label;
    tile.append(value, label);
    changeSummary.appendChild(tile);
  });
}

function renderUnmatched(target, list, label) {
  if (!list.length) {
    const note = document.createElement("p");
    note.className = "compare-empty-note";
    note.textContent = "No unmatched sections.";
    target.appendChild(note);
    return;
  }
  list.forEach((item) => target.appendChild(sourceCard(item, label)));
}

async function loadSavedDocuments() {
  try {
    const response = await fetch("/api/documents");
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Could not load saved contracts.");
    documentA.replaceChildren();
    documentB.replaceChildren();
    const documents = data.documents || [];

    if (!data.configured || !documents.length) {
      const message = !data.configured
        ? "Saved contracts are unavailable; you can still upload a PDF for each version."
        : "No saved contracts yet; upload a PDF for each version to compare.";
      [documentA, documentB].forEach((select) => {
        select.add(new Option("No saved contracts available", ""));
        select.disabled = true;
      });
      statusEl.textContent = message;
      statusEl.className = "status";
      updateButtonState();
      return;
    }

    [documentA, documentB].forEach((select, index) => {
      select.disabled = false;
      select.add(new Option(index === 0 ? "Choose Version A…" : "Choose Version B…", ""));
      documents.forEach((item) => {
        const uploaded = item.uploaded_at
          ? new Date(item.uploaded_at).toLocaleDateString()
          : "Saved contract";
        select.add(new Option(item.filename + " · " + uploaded + " · ID " + item.id, String(item.id)));
      });
    });
    statusEl.textContent = "Choose a saved contract or upload a PDF for each version.";
    statusEl.className = "status";
    updateButtonState();
  } catch (error) {
    statusEl.textContent = error.message || "Could not load saved contracts.";
    statusEl.className = "status err";
    documentA.disabled = true;
    documentB.disabled = true;
  }
}

connectSourceChoices(documentA, fileA);
connectSourceChoices(documentB, fileB);

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  updateButtonState();
  if (button.disabled) return;

  button.disabled = true;
  button.classList.add("is-loading");
  button.textContent = "Comparing versions…";
  statusEl.textContent = "Comparing the selected contracts. Scanned pages may take longer…";
  statusEl.className = "status";
  results.hidden = true;
  matchedList.replaceChildren();
  onlyA.replaceChildren();
  onlyB.replaceChildren();

  try {
    const requestBody = new FormData();
    if (documentA.value) requestBody.append("document_a_id", documentA.value);
    else requestBody.append("file_a", fileA.files[0]);
    if (documentB.value) requestBody.append("document_b_id", documentB.value);
    else requestBody.append("file_b", fileB.files[0]);

    const response = await fetch("/api/compare-selection", {
      method: "POST",
      body: requestBody
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Comparison failed.");

    const comparisonRows = data.comparisons || [];
    const addedRows = data.only_in_b || [];
    const removedRows = data.only_in_a || [];
    const possibleOcrCount = comparisonRows.filter((item) => item.status === "Possible OCR issue").length
      + addedRows.filter((item) => item.possible_ocr_issue).length
      + removedRows.filter((item) => item.possible_ocr_issue).length;
    const modifiedCount = comparisonRows.length - comparisonRows.filter((item) => item.status === "Possible OCR issue").length;
    renderSummary(modifiedCount, possibleOcrCount, addedRows.length, removedRows.length);

    comparisonRows.forEach((item) => {
      const card = document.createElement("article");
      card.className = "comparison-card";
      const titleRow = document.createElement("div");
      titleRow.className = "comparison-title";
      const title = document.createElement("h4");
      title.textContent = item.topic || "Related section";
      const badge = document.createElement("span");
      badge.className = item.status === "Possible OCR issue" ? "severity ocr-warning" : "severity";
      badge.textContent = item.status || "Modified";
      titleRow.append(title, badge);

      const explanation = document.createElement("p");
      explanation.className = "comparison-explanation";
      explanation.textContent = item.difference || "Review both excerpts.";
      const excerpts = document.createElement("div");
      excerpts.className = "compare-excerpts";
      excerpts.append(
        sourceCard(item.document_a, data.filename_a || "Version A", "a"),
        sourceCard(item.document_b, data.filename_b || "Version B", "b")
      );
      card.append(titleRow, explanation, excerpts);
      matchedList.appendChild(card);
    });

    if (!comparisonRows.length) {
      const note = document.createElement("p");
      note.className = "compare-empty-note";
      note.textContent = "No modified clauses were found. Additions and removals are listed below.";
      matchedList.appendChild(note);
    }
    renderUnmatched(onlyA, removedRows, data.filename_a || "Version A");
    renderUnmatched(onlyB, addedRows, data.filename_b || "Version B");
    results.hidden = false;
    statusEl.textContent = "Comparison complete. Review each change and its source text.";
    statusEl.className = "status ok";
  } catch (error) {
    statusEl.textContent = error.message || "Comparison failed.";
    statusEl.className = "status err";
  } finally {
    button.classList.remove("is-loading");
    button.textContent = "Compare versions →";
    updateButtonState();
  }
});

loadSavedDocuments();
