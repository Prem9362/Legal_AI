const summary = sessionStorage.getItem("contractSummary");
const content = document.getElementById("summaryContent");
content.textContent = summary || "No summary is available. Return to the contract page and summarize an uploaded PDF.";
