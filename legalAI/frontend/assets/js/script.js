
    // All backend routes start with /api (see main.py)
    const API = "/api";
    const chatHistory = [];
    let currentPdfUrl = "";

    const fileInput = document.getElementById("pdfFile");
    const drop = document.getElementById("drop");
    const fileName = document.getElementById("fileName");
    const uploadBtn = document.getElementById("uploadBtn");
    const summaryBtn = document.getElementById("summaryBtn");
        const findClauseBtn = document.getElementById("findClauseBtn");
    const flagsBtn = document.getElementById("flagsBtn");
    const statusEl = document.getElementById("status");
    const savedDocumentSelect = document.getElementById("savedDocumentSelect");
    const useSavedDocumentBtn = document.getElementById("useSavedDocumentBtn");
    const messages = document.getElementById("messages");
    const askForm = document.getElementById("askForm");
    const questionInput = document.getElementById("question");
    const askBtn = document.getElementById("askBtn");
    const chips = document.getElementById("chips");
    /* ---------- choose / drag a file ---------- */
    fileInput.addEventListener("change", showFileName);

    drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("over"); });
    drop.addEventListener("dragleave", () => drop.classList.remove("over"));
    drop.addEventListener("drop", (e) => {
      e.preventDefault();
      drop.classList.remove("over");
      fileInput.files = e.dataTransfer.files;
      showFileName();
    });

    function showFileName() {
      const file = fileInput.files[0];
      if (file) {
        fileName.textContent = file.name;
        fileName.hidden = false;
        uploadBtn.disabled = false;
        uploadBtn.textContent = "Upload & analyse";
        if (currentPdfUrl.startsWith("blob:")) URL.revokeObjectURL(currentPdfUrl);
        currentPdfUrl = URL.createObjectURL(file);
      }
    }

    function setStatus(text, type = "") {
      statusEl.textContent = text;
      statusEl.className = "status " + type;
    }

    savedDocumentSelect.addEventListener("change", () => {
      useSavedDocumentBtn.disabled = !savedDocumentSelect.value;
    });

    useSavedDocumentBtn.addEventListener("click", selectSavedDocument);


    const MAX_PDF_SIZE_BYTES = 20 * 1000 * 1000;

    /* ---------- upload PDF  ->  POST /api/upload ---------- */
    uploadBtn.addEventListener("click", async () => {
      const file = fileInput.files[0];
      if (!file) { setStatus("Choose a PDF first.", "err"); return; }
      if (file.size > MAX_PDF_SIZE_BYTES) {
        setStatus("This PDF is larger than 20 MB. Choose a smaller PDF.", "err");
        return;
      }

      const formData = new FormData();
      formData.append("file", file);            // "file" matches main.py

      uploadBtn.disabled = true;
      summaryBtn.disabled = true;
      findClauseBtn.disabled = true;
      flagsBtn.disabled = true;
      setStatus("Reading and indexing your document...");

      try {
        const res = await fetch(API + "/upload", { method: "POST", body: formData });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Upload failed.");

        fileInput.value = "";
        activateDocument(data, "Done! I've indexed " + data.filename + ". What would you like to know?");
        loadIndexedDocuments(data.document_id).catch(() => {});
      } catch (e) {
        setStatus(e.message || "Upload failed. Check the server terminal.", "err");
      }
      uploadBtn.disabled = !fileInput.files[0];
    });


    /* ---------- ask a question  ->  POST /api/ask ---------- */
    askForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const question = questionInput.value.trim();
      if (!question) return;

      addMessage("user", question);
      questionInput.value = "";

      const loading = addMessage("bot", "Reviewing the document…");

      try {
        const res = await fetch(API + "/ask", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question: question, history: chatHistory.slice(-10) })     // "question" matches main.py
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Upload failed.");

        const answer = cleanAssistantAnswer(data.answer);
        const answerBubble = loading.querySelector(".bubble");
        answerBubble.replaceChildren();
        renderCitations(answerBubble, answer);
        chatHistory.push({ role: "user", content: question }, { role: "assistant", content: answer });
        addSources(loading, data.chunks);
      } catch (e) {
        loading.querySelector(".bubble").textContent =
          e.message || "Something went wrong. Check the server terminal.";
      }
      scrollDown();
    });


    /* ---------- suggestion chips ---------- */
    chips.addEventListener("click", (e) => {
      if (e.target.tagName !== "BUTTON" || questionInput.disabled) return;
      questionInput.value = e.target.textContent;
      askForm.requestSubmit();
    });


    /* ---------- helpers ---------- */
    function cleanAssistantAnswer(text) {
      return String(text || "")
        .replace(/\*\*([^*]+)\*\*/g, "$1")
        .replace(/__([^_]+)__/g, "$1")
        .replace(/(?<!\w)\*([^*]+)\*(?!\w)/g, "$1")
        .replace(/`{1,3}/g, "")
        .replace(/^#{1,6}\s+/gm, "")
        .replace(/^\s*[-+•]\s+/gm, "")
        .replace(/\n{3,}/g, "\n\n")
        .trim();
    }

    function addMessage(who, text) {
      const msg = document.createElement("div");
      msg.className = "msg " + who;

      const bubble = document.createElement("div");
      bubble.className = "bubble";
      renderCitations(bubble, text);

      msg.appendChild(bubble);
      messages.appendChild(msg);
      scrollDown();
      return msg;
    }

    function renderCitations(bubble, text) {
      const pattern = /\[Page\s+(\d+)\]/g;
      let cursor = 0;
      let match;
      while ((match = pattern.exec(text)) !== null) {
        bubble.append(document.createTextNode(text.slice(cursor, match.index)));
        const page = match[1];
        const citation = document.createElement("a");
        citation.className = "citation";
        citation.href = currentPdfUrl ? `${currentPdfUrl}#page=${page}` : "#";
        citation.target = "_blank";
        citation.rel = "noopener";
        citation.textContent = match[0];
        bubble.append(citation);
        cursor = pattern.lastIndex;
      }
      bubble.append(document.createTextNode(text.slice(cursor)));
    }

    function addSources(msg, chunks) {
      if (!chunks || chunks.length === 0) return;

      const details = document.createElement("details");
      const summary = document.createElement("summary");
      summary.textContent = "View sources (" + chunks.length + ")";
      details.appendChild(summary);

      chunks.forEach((c) => {
        const div = document.createElement("div");
        div.className = "chunk";
        div.textContent = c;
        details.appendChild(div);
      });
      msg.appendChild(details);
    }

    function scrollDown() {
      messages.scrollTop = messages.scrollHeight;
    }

    // ---------- upcoming functionality ----------
    // Add new features' JS below (clause lookup, summary, flags, comparison)
  
flagsBtn.addEventListener("click", () => {
  if (!flagsBtn.disabled) window.location.href = "/flags";
});

findClauseBtn.addEventListener("click", () => {
  if (!findClauseBtn.disabled) window.location.href = "/clauses";
});

// ---------- summarize the uploaded PDF and open the result page ----------
summaryBtn.addEventListener("click", async () => {
  summaryBtn.disabled = true;
  setStatus("Summarizing your contract...");
  try {
    const res = await fetch(API + "/summarize", { method: "POST" });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Summarization failed.");
    sessionStorage.setItem("contractSummary", data.summary);
    window.location.href = "/summary";
  } catch (e) {
    setStatus(e.message || "Summarization failed.", "err");
    summaryBtn.disabled = false;
  }
});


function activateDocument(data, welcomeMessage) {
  fileName.textContent = data.filename;
  fileName.hidden = false;
  uploadBtn.disabled = true;
  uploadBtn.textContent = "Current PDF ready";
  questionInput.disabled = false;
  askBtn.disabled = false;
  summaryBtn.disabled = false;
  findClauseBtn.disabled = false;
  flagsBtn.disabled = false;
  questionInput.placeholder = "Ask something about your contract...";
  setStatus("Ready: " + data.chunks + " sections indexed.", "ok");
  if (!currentPdfUrl && data.filename) {
    currentPdfUrl = API + "/document-file?filename=" + encodeURIComponent(data.filename);
  }
  messages.replaceChildren();
  chatHistory.length = 0;
  addMessage("bot", welcomeMessage);
  if (data.document_id) savedDocumentSelect.value = data.document_id;
}

async function loadIndexedDocuments(selectedId) {
  const response = await fetch(API + "/indexed-documents");
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || "Could not load indexed documents.");

  savedDocumentSelect.replaceChildren();
  if (!data.documents || data.documents.length === 0) {
    savedDocumentSelect.add(new Option("No indexed contracts yet", ""));
    savedDocumentSelect.disabled = true;
    useSavedDocumentBtn.disabled = true;
    return;
  }

  savedDocumentSelect.disabled = false;
  savedDocumentSelect.add(new Option("Choose a saved contract...", ""));
  data.documents.forEach((document) => {
    const date = document.indexed_at
      ? new Date(document.indexed_at).toLocaleString()
      : "Previously indexed";
    const option = new Option(document.filename + " · " + date, document.document_id);
    savedDocumentSelect.add(option);
  });
  if (selectedId) savedDocumentSelect.value = selectedId;
  useSavedDocumentBtn.disabled = !savedDocumentSelect.value;
}

async function selectSavedDocument() {
  const documentId = savedDocumentSelect.value;
  if (!documentId) return;

  useSavedDocumentBtn.disabled = true;
  setStatus("Loading the saved contract...");
  try {
    const response = await fetch(API + "/select-document", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ document_id: documentId })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Could not select that contract.");
    currentPdfUrl = data.filename
      ? API + "/document-file?filename=" + encodeURIComponent(data.filename)
      : "";
    activateDocument(data, "Selected " + data.filename + ". Its saved index is ready to use.");
  } catch (error) {
    setStatus(error.message || "Could not select that contract.", "err");
    useSavedDocumentBtn.disabled = false;
  }
}

async function restoreCurrentDocument() {
  try {
    const response = await fetch(API + "/current-document");
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Could not restore the selected document.");
    if (!data.has_document) return;

    activateDocument(
      data,
      "Your indexed document, " + data.filename + ", is ready. Choose another saved contract or upload a new PDF."
    );
  } catch (error) {
    setStatus(error.message || "Could not restore the selected document.", "err");
  }
}

async function initializeDocuments() {
  try {
    const requestedId = new URLSearchParams(window.location.search).get("document_id");
    await loadIndexedDocuments(requestedId);
    if (requestedId && savedDocumentSelect.value) await selectSavedDocument();
    else await restoreCurrentDocument();
  } catch (error) {
    setStatus(error.message || "Could not load your indexed documents.", "err");
  }
}

initializeDocuments();
