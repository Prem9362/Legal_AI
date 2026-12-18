const documentTable = document.getElementById("recentDocuments");
const dashboardStatus = document.getElementById("dashboardStatus");
const continueReview = document.getElementById("continueReview");

function showEmptyDocuments(isConfigured) {
  const sampleRow = document.createElement("tr");
  sampleRow.setAttribute("aria-label", "Sample placeholder row");
  for (let column = 0; column < 5; column += 1) {
    const cell = document.createElement("td");
    cell.textContent = "Sample";
    sampleRow.append(cell);
  }
  documentTable.append(sampleRow);

  const emptyRow = document.createElement("tr");
  const emptyCell = document.createElement("td");
  emptyCell.colSpan = 5;
  emptyCell.className = "table-empty";
  const title = document.createElement("strong");
  title.textContent = isConfigured ? "No documents yet" : "Document storage is unavailable";
  const description = document.createElement("span");
  description.textContent = isConfigured
    ? "Upload a PDF to begin your review."
    : "Connect document storage to see saved files here.";
  const uploadLink = document.createElement("a");
  uploadLink.className = "text-link";
  uploadLink.href = "/upload";
  uploadLink.textContent = "Upload a document →";
  emptyCell.append(title, description, uploadLink);
  emptyRow.append(emptyCell);
  documentTable.append(emptyRow);
  continueReview.classList.add("continue-empty");
}

function addDocumentRow(documentInfo) {
  const row = document.createElement("tr");
  row.dataset.documentName = documentInfo.filename || "";

  const nameCell = document.createElement("td");
  const badge = document.createElement("span");
  badge.className = "file-badge";
  badge.textContent = "PDF";
  const title = document.createElement("a");
  title.className = "document-title";
  title.textContent = documentInfo.filename || "Sample";
  if (documentInfo.filename) {
    title.href = `/api/document-file?filename=${encodeURIComponent(documentInfo.filename)}`;
    title.target = "_blank";
    title.rel = "noopener";
  }
  nameCell.append(badge, title);

  const typeCell = document.createElement("td");
  typeCell.textContent = "PDF";

  const statusCell = document.createElement("td");
  const status = documentInfo.status;
  if (["Ready", "Processing", "Failed"].includes(status)) {
    const statusPill = document.createElement("span");
    statusPill.className = `status-pill ${status.toLowerCase()}`;
    statusPill.textContent = status;
    statusCell.append(statusPill);
  } else {
    statusCell.textContent = "—";
  }

  const dateCell = document.createElement("td");
  dateCell.textContent = documentInfo.uploaded_at
    ? new Date(documentInfo.uploaded_at).toLocaleDateString(undefined, {
      year: "numeric", month: "short", day: "numeric",
    })
    : "—";

  const actionsCell = document.createElement("td");
  const actions = document.createElement("div");
  actions.className = "row-actions";
  [["Ask", "/upload"], ["Summary", "/summary"], ["Risks", "/flags"], ["Compare", "/compare"]]
    .forEach(([label, href]) => {
      const link = document.createElement("a");
      link.href = href;
      link.textContent = label;
      actions.append(link);
    });
  actionsCell.append(actions);
  row.append(nameCell, typeCell, statusCell, dateCell, actionsCell);
  documentTable.append(row);
}

function showContinueReview(documentInfo) {
  const link = document.createElement("a");
  link.className = "continue-document";
  link.href = documentInfo.document_id
    ? `/upload?document_id=${encodeURIComponent(documentInfo.document_id)}`
    : "/upload";
  const badge = document.createElement("span");
  badge.className = "file-badge";
  badge.textContent = "PDF";
  const title = document.createElement("span");
  title.className = "continue-title";
  title.textContent = documentInfo.filename || "Sample";
  link.append(badge, title);
  continueReview.classList.remove("continue-empty");
  continueReview.replaceChildren(link);
}

async function loadDashboard() {
  try {
    const response = await fetch("/api/documents");
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Documents could not be loaded.");

    documentTable.replaceChildren();
    if (!data.configured || !Array.isArray(data.documents) || data.documents.length === 0) {
      showEmptyDocuments(Boolean(data.configured));
      return;
    }

    data.documents.forEach(addDocumentRow);
    showContinueReview(data.documents[0]);
  } catch (error) {
    documentTable.innerHTML = '<tr><td colspan="5" class="table-empty error-state"><strong>We couldn’t load your documents.</strong><span>Please try again in a moment.</span><button class="text-link" id="retryDocuments" type="button">Try again</button></td></tr>';
    dashboardStatus.textContent = error.message;
    dashboardStatus.className = "status err";
    document.getElementById("retryDocuments").addEventListener("click", loadDashboard);
  }
}

loadDashboard();
