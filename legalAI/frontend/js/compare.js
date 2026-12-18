const form = document.getElementById("compareForm");
const fileA = document.getElementById("fileA"), fileB = document.getElementById("fileB");
const nameA = document.getElementById("nameA"), nameB = document.getElementById("nameB");
const button = document.getElementById("compareBtn"), statusEl = document.getElementById("compareStatus");
const results = document.getElementById("compareResults"), matchedList = document.getElementById("matchedList");
const changeSummary = document.getElementById("changeSummary");
const onlyA = document.getElementById("onlyA"), onlyB = document.getElementById("onlyB");
const MAX_PDF_SIZE_BYTES = 20 * 1000 * 1000;
fileA.addEventListener("change", () => { nameA.textContent = fileA.files.length ? fileA.files[0].name : "No file selected"; });
fileB.addEventListener("change", () => { nameB.textContent = fileB.files.length ? fileB.files[0].name : "No file selected"; });
function sourceCard(clause, label) {
  const card = document.createElement("article"); card.className = "compare-source";
  const title = document.createElement("strong"); title.textContent = (clause.clause_id ? clause.clause_id + " - " : "") + label + " - page " + clause.page;
  const text = document.createElement("p"); text.textContent = clause.text; card.append(title, text);
  if (clause.possible_ocr_issue) {
    const badge = document.createElement("span"); badge.className = "severity ocr-warning";
    badge.textContent = "Possible OCR issue"; card.appendChild(badge);
    const note = document.createElement("p"); note.className = "ocr-warning-note";
    note.textContent = "OCR confidence is low or unavailable. Check this text on the source PDF page.";
    card.appendChild(note);
  }
  return card;
}
function unmatched(target, list, label) {
  if (!list.length) { const note = document.createElement("p"); note.textContent = "No unmatched sections found."; target.appendChild(note); return; }
  list.forEach((item) => target.appendChild(sourceCard(item, label)));
}
form.addEventListener("submit", async (event) => {
  event.preventDefault(); if (!fileA.files[0] || !fileB.files[0]) return;
  const oversized = [fileA.files[0], fileB.files[0]].find((file) => file.size > MAX_PDF_SIZE_BYTES);
  if (oversized) {
    statusEl.textContent = oversized.name + " is larger than 20 MB. Choose a smaller PDF.";
    statusEl.className = "status err";
    return;
  }
  button.disabled = true; statusEl.textContent = "Reading and comparing both PDFs. Scanned pages may take longer...";
  statusEl.className = "status"; results.hidden = true;
  matchedList.replaceChildren(); onlyA.replaceChildren(); onlyB.replaceChildren();
  const body = new FormData(); body.append("file_a", fileA.files[0]); body.append("file_b", fileB.files[0]);
  try {
    const response = await fetch("/api/compare-selection", {method: "POST", body});
    const data = await response.json(); if (!response.ok) throw new Error(data.detail || "Comparison failed.");
    const comparisonRows = data.comparisons || [];
    const addedRows = data.only_in_b || [];
    const removedRows = data.only_in_a || [];
    const possibleOcrCount = comparisonRows.filter((item) => item.status === "Possible OCR issue").length
      + addedRows.filter((item) => item.possible_ocr_issue).length
      + removedRows.filter((item) => item.possible_ocr_issue).length;
    const modifiedCount = comparisonRows.length - comparisonRows.filter((item) => item.status === "Possible OCR issue").length;
    changeSummary.textContent = modifiedCount + " modified, " + possibleOcrCount + " possible OCR issues, "
      + addedRows.length + " added to Document B, " + removedRows.length + " removed from Document B.";
    (data.comparisons || []).forEach((item) => {
      const card = document.createElement("article"); card.className = "comparison-card";
      const row = document.createElement("div"); row.className = "comparison-title";
      const title = document.createElement("h4"); title.textContent = item.topic || "Related section";
      const badge = document.createElement("span"); badge.className = item.status === "Possible OCR issue" ? "severity ocr-warning" : "severity"; badge.textContent = item.status || "Compared"; row.append(title, badge);
      const explanation = document.createElement("p"); explanation.textContent = item.difference || "Review both excerpts.";
      const excerpts = document.createElement("div"); excerpts.className = "compare-excerpts";
      excerpts.append(sourceCard(item.document_a, data.filename_a || "Document A"), sourceCard(item.document_b, data.filename_b || "Document B"));
      card.append(row, explanation, excerpts); matchedList.appendChild(card);
    });
    if (!(data.comparisons || []).length) { const note = document.createElement("p"); note.textContent = "No modified clauses were found; additions or removals, if any, are listed below."; matchedList.appendChild(note); }
    unmatched(onlyA, data.only_in_a || [], data.filename_a || "Document A");
    unmatched(onlyB, data.only_in_b || [], data.filename_b || "Document B");
    results.hidden = false; statusEl.textContent = "Comparison complete. Documents were processed in memory, not saved in ChromaDB.";
    statusEl.className = "status ok";
  } catch (error) { statusEl.textContent = error.message || "Comparison failed."; statusEl.className = "status err"; }
  finally { button.disabled = false; }
});
