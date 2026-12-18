const documentList = document.getElementById("documentList");
const documentsStatus = document.getElementById("documentsStatus");

function showDocumentMessage(titleText, descriptionText, retry = false) {
  const message = document.createElement("div");
  message.className = "document-empty";

  const icon = document.createElement("span");
  icon.className = "empty-glyph";
  icon.setAttribute("aria-hidden", "true");
  icon.textContent = "▤";
  const title = document.createElement("strong");
  title.textContent = titleText;
  const description = document.createElement("p");
  description.textContent = descriptionText;
  message.append(icon, title, description);

  if (retry) {
    const retryButton = document.createElement("button");
    retryButton.className = "text-link";
    retryButton.type = "button";
    retryButton.textContent = "Try again";
    retryButton.addEventListener("click", loadDocuments);
    message.append(retryButton);
  }

  documentList.replaceChildren(message);
}

function createDocumentRow(item) {
  const row = document.createElement("article");
  row.className = "document-row";
  row.dataset.documentName = item.filename || "";

  const badge = document.createElement("span");
  badge.className = "file-badge";
  badge.textContent = "PDF";

  const details = document.createElement("div");
  details.className = "document-details";
  const name = document.createElement("strong");
  name.className = "document-title";
  name.textContent = item.filename;
  const date = document.createElement("span");
  date.className = "document-date";
  date.textContent = item.uploaded_at
    ? `Uploaded ${new Date(item.uploaded_at).toLocaleDateString()}`
    : "Upload date unavailable";
  details.append(name, date);

  const actions = document.createElement("div");
  actions.className = "document-actions";
  const openLink = document.createElement("a");
  openLink.className = "btn btn-outline document-open";
  openLink.href = `/api/document-file?filename=${encodeURIComponent(item.filename)}`;
  openLink.target = "_blank";
  openLink.rel = "noopener";
  openLink.textContent = "Open PDF";

  const deleteButton = document.createElement("button");
  deleteButton.className = "document-delete";
  deleteButton.type = "button";
  deleteButton.textContent = "Delete";
  deleteButton.setAttribute("aria-label", `Delete ${item.filename}`);
  deleteButton.addEventListener("click", () => deleteDocument(item, deleteButton));

  actions.append(openLink, deleteButton);
  row.append(badge, details, actions);
  return row;
}

async function deleteDocument(item, button) {
  if (!window.confirm(`Delete "${item.filename}" from your saved documents?`)) return;

  button.disabled = true;
  try {
    const response = await fetch(`/api/documents/${item.id}`, { method: "DELETE" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Could not delete document.");

    documentsStatus.textContent = `${item.filename} was deleted.`;
    documentsStatus.className = "status ok";
    await loadDocuments();
  } catch (error) {
    documentsStatus.textContent = error.message || "Could not delete document.";
    documentsStatus.className = "status err";
    button.disabled = false;
  }
}

async function loadDocuments() {
  documentsStatus.textContent = "";
  try {
    const response = await fetch("/api/documents");
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Could not load documents.");

    if (!data.configured) {
      showDocumentMessage("Document storage is unavailable", "Connect document storage to save and view PDFs.");
      return;
    }
    if (!data.documents.length) {
      showDocumentMessage("No documents yet", "Upload a PDF to add it to your workspace.");
      return;
    }

    documentList.replaceChildren(...data.documents.map(createDocumentRow));
  } catch (error) {
    showDocumentMessage("Documents could not be loaded", error.message || "Please try again.", true);
  }
}

loadDocuments();
