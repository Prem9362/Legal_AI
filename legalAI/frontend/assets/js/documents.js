async function loadDocuments() {
  const list = document.getElementById("documentList");
  const status = document.getElementById("documentsStatus");
  try {
    const response = await fetch("/api/documents");
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Could not load documents.");
    if (!data.configured) {
      list.textContent = "PostgreSQL is not configured. Configure it to save and list uploaded PDFs.";
      list.classList.add("document-empty");
      return;
    }
    if (!data.documents.length) {
      list.textContent = "No documents have been uploaded yet. Upload a PDF to get started.";
      list.classList.add("document-empty");
      return;
    }
    list.replaceChildren();
    for (const item of data.documents) {
      const row = document.createElement("article");
      row.className = "document-row";
      const badge = document.createElement("span");
      badge.className = "document-icon";
      badge.textContent = "PDF";
      const details = document.createElement("div");
      details.className = "document-details";
      const name = document.createElement("strong");
      name.className = "document-title";
      name.textContent = item.filename;
      const date = document.createElement("span");
      date.className = "document-date";
      date.textContent = item.uploaded_at ? `Uploaded ${new Date(item.uploaded_at).toLocaleDateString()}` : "Upload date unavailable";
      details.append(name, date);
      const link = document.createElement("a");
      link.className = "document-open";
      link.href = `/api/document-file?filename=${encodeURIComponent(item.filename)}`;
      link.target = "_blank";
      link.textContent = "Open PDF";
      const actions = document.createElement("div");
      actions.className = "document-actions";
      const deleteButton = document.createElement("button");
      deleteButton.className = "document-delete";
      deleteButton.type = "button";
      deleteButton.textContent = "Delete";
      deleteButton.setAttribute("aria-label", "Delete " + item.filename);
      deleteButton.addEventListener("click", async () => {
        if (!window.confirm('Delete "' + item.filename + '" from your saved documents?')) return;
        deleteButton.disabled = true;
        try {
          const deleteResponse = await fetch("/api/documents/" + item.id, {
            method: "DELETE"
          });
          const deleteData = await deleteResponse.json();
          if (!deleteResponse.ok) throw new Error(deleteData.detail || "Could not delete document.");
          status.textContent = item.filename + " was deleted.";
          status.className = "status ok";
          await loadDocuments();
        } catch (error) {
          status.textContent = error.message || "Could not delete document.";
          status.className = "status err";
          deleteButton.disabled = false;
        }
      });
      actions.append(link, deleteButton);
      row.append(badge, details, actions);
      list.append(row);
    }
  } catch (error) {
    status.textContent = error.message;
    status.className = "status err";
  }
}
loadDocuments();
