async function loadDocuments() {
  const list = document.getElementById("documentList");
  const status = document.getElementById("documentsStatus");
  try {
    const response = await fetch("/api/documents");
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Could not load documents.");
    if (!data.configured) {
      list.textContent = "PostgreSQL is not configured. Configure it to save and list uploaded PDFs.";
      return;
    }
    if (!data.documents.length) {
      list.textContent = "No documents have been uploaded yet.";
      return;
    }
    list.replaceChildren();
    for (const item of data.documents) {
      const row = document.createElement("p");
      const link = document.createElement("a");
      link.href = `/api/document-file?filename=${encodeURIComponent(item.filename)}`;
      link.textContent = item.filename;
      link.target = "_blank";
      row.append(link, document.createTextNode(` · ${item.uploaded_at || "Date unavailable"}`));
      list.append(row);
    }
  } catch (error) {
    status.textContent = error.message;
    status.className = "status err";
  }
}
loadDocuments();

