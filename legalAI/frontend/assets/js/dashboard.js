async function loadDashboard() {
  const count = document.getElementById("documentCount");
  const recent = document.getElementById("recentDocuments");
  const status = document.getElementById("dashboardStatus");
  try {
    const response = await fetch("/api/documents");
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Could not load dashboard.");
    if (!data.configured) {
      count.textContent = "PostgreSQL is not configured.";
      recent.textContent = "Uploaded PDFs are not saved for the document library.";
      return;
    }
    count.textContent = String(data.count);
    recent.replaceChildren();
    if (!data.documents.length) {
      recent.textContent = "No saved documents yet.";
      return;
    }
    for (const item of data.documents.slice(0, 5)) {
      const row = document.createElement("p");
      row.textContent = `${item.filename} · ${item.uploaded_at || "Date unavailable"}`;
      recent.append(row);
    }
  } catch (error) {
    status.textContent = error.message;
    status.className = "status err";
  }
}
loadDashboard();
