async function loadDashboard() {
  const count = document.getElementById("documentCount");
  const recent = document.getElementById("recentDocuments");
  const status = document.getElementById("dashboardStatus");
  try {
    const response = await fetch("/api/documents");
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Could not load dashboard.");
    if (!data.configured) {
      count.textContent = "—";
      status.textContent = "PostgreSQL is not configured. Saved document counts are unavailable.";
      return;
    }
    count.textContent = String(data.count);
    recent.replaceChildren();
    if (!data.documents.length) {
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 3;
      cell.className = "dashboard-empty";
      cell.textContent = "No saved uploads yet.";
      row.append(cell);
      recent.append(row);
      return;
    }
    for (const item of data.documents) {
      const row = document.createElement("tr");
      const name = document.createElement("td");
      name.className = "dashboard-document-name";
      const icon = document.createElement("span");
      icon.className = "document-icon small";
      icon.textContent = "PDF";
      const title = document.createElement("strong");
      title.textContent = item.filename;
      name.append(icon, title);
      const uploaded = document.createElement("td");
      uploaded.textContent = item.uploaded_at ? new Date(item.uploaded_at).toLocaleDateString() : "Unknown";
      const action = document.createElement("td");
      const link = document.createElement("a");
      link.className = "document-open compact";
      link.href = `/api/document-file?filename=${encodeURIComponent(item.filename)}`;
      link.target = "_blank";
      link.textContent = "Open";
      action.append(link);
      row.append(name, uploaded, action);
      recent.append(row);
    }
  } catch (error) {
    status.textContent = error.message;
    status.className = "status err";
  }
}
loadDashboard();
