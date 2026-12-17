const form = document.getElementById("flagsForm");
const perspective = document.getElementById("perspective");
const reviewBtn = document.getElementById("reviewBtn");
const statusEl = document.getElementById("flagsStatus");
const results = document.getElementById("flagsResults");
const list = document.getElementById("flagsList");
const valuesPanel = document.getElementById("valuesPanel");
const valuesEl = document.getElementById("keyValues");
const emailPanel = document.getElementById("emailReportPanel");
const emailForm = document.getElementById("emailReportForm");
const emailRecipient = document.getElementById("reportRecipient");
const emailButton = document.getElementById("emailReportBtn");
const emailStatus = document.getElementById("emailReportStatus");
let currentReport = null;

fetch("/api/auth/me")
  .then((response) => response.ok ? response.json() : null)
  .then((data) => {
    if (data?.user?.email && !emailRecipient.value) emailRecipient.value = data.user.email;
  })
  .catch(() => {});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  reviewBtn.disabled = true;
  statusEl.textContent = "Reviewing the contract. This may take a little while...";
  statusEl.className = "status";
  results.hidden = true;
  valuesPanel.hidden = true;
  list.replaceChildren();

  try {
    const response = await fetch("/api/flags", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ perspective: perspective.value })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Issue review failed.");
    currentReport = data;
    emailPanel.hidden = false;
    emailStatus.textContent = "";

    const labels = { High: "High priority", Medium: "Medium priority", Low: "Low priority" };
    (data.flags || []).forEach((flag) => {
      const card = document.createElement("article");
      card.className = "flag-card " + String(flag.severity || "Low").toLowerCase();

      const title = document.createElement("h4");
      title.textContent = flag.title;
      card.appendChild(title);

      const badge = document.createElement("span");
      badge.className = "severity";
      badge.textContent = labels[flag.severity] || "Low priority";
      card.appendChild(badge);

      const reason = document.createElement("p");
      reason.textContent = flag.reason;
      card.appendChild(reason);

      const evidenceLabel = document.createElement("strong");
      evidenceLabel.textContent = flag.category === "Missing clause" ? "Checklist result" : "Contract evidence";
      card.appendChild(evidenceLabel);

      const evidence = document.createElement("blockquote");
      evidence.textContent = flag.evidence;
      card.appendChild(evidence);

      if (flag.page && data.pdf_saved) {
        const pageLink = document.createElement("a");
        pageLink.href = "/api/document-highlight?filename=" + encodeURIComponent(data.filename) + "&page=" + flag.page + "&quote=" + encodeURIComponent(flag.evidence) + "#page=" + flag.page;
        pageLink.target = "_blank";
        pageLink.rel = "noopener";
        pageLink.textContent = "Open contract page " + flag.page;
        card.appendChild(pageLink);
      } else if (flag.page) {
        const pageNote = document.createElement("p");
        pageNote.className = "page-note";
        pageNote.textContent = "Source page " + flag.page + " (original PDF was not saved to PostgreSQL).";
        card.appendChild(pageNote);
      }

      list.appendChild(card);
    });

    valuesEl.textContent = JSON.stringify(data.key_values || {}, null, 2);
    valuesPanel.hidden = false;
    results.hidden = false;

    if (data.saved) {
      statusEl.textContent = "Review complete. Findings were saved to PostgreSQL.";
      statusEl.className = "status ok";
    } else {
      statusEl.textContent = "Review complete. PostgreSQL is not configured, so findings were not saved.";
      statusEl.className = "status";
    }

    if ((data.flags || []).length === 0) {
      const none = document.createElement("p");
      none.textContent = "No potential issues were identified in the reviewed text.";
      list.appendChild(none);
    }
  } catch (error) {
    statusEl.textContent = error.message || "Issue review failed.";
    statusEl.className = "status err";
  } finally {
    reviewBtn.disabled = false;
  }
});

emailForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!currentReport) return;
  emailButton.disabled = true;
  emailStatus.textContent = "Sending the report...";
  emailStatus.className = "status";

  try {
    const response = await fetch("/api/flags/email-report", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        recipient: emailRecipient.value.trim(),
        perspective: perspective.value,
        flags: currentReport.flags || []
      })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Email could not be sent.");
    emailStatus.textContent = data.message || "Report sent.";
    emailStatus.className = "status ok";
  } catch (error) {
    emailStatus.textContent = error.message || "Email could not be sent.";
    emailStatus.className = "status err";
  } finally {
    emailButton.disabled = false;
  }
});
