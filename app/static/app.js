const statusEl = document.querySelector("#status");
const questionEl = document.querySelector("#question");
const askButton = document.querySelector("#askButton");
const sqlEditor = document.querySelector("#sqlEditor");
const runSqlButton = document.querySelector("#runSqlButton");
const reasoningEl = document.querySelector("#reasoning");
const schemaList = document.querySelector("#schemaList");
const refreshSchemaButton = document.querySelector("#refreshSchemaButton");
const resultsTable = document.querySelector("#resultsTable");
const resultMeta = document.querySelector("#resultMeta");

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload.detail || "Request failed");
  }
  return payload;
}

function setBusy(isBusy) {
  askButton.disabled = isBusy;
  runSqlButton.disabled = isBusy;
  refreshSchemaButton.disabled = isBusy;
}

function setStatus(text, ready = false) {
  statusEl.classList.toggle("ready", ready);
  statusEl.querySelector("span:last-child").textContent = text;
}

function renderSchema(tables) {
  if (!tables.length) {
    schemaList.innerHTML = '<div class="empty">No tables found</div>';
    return;
  }

  schemaList.innerHTML = tables
    .map((table) => {
      const columns = table.columns
        .map((column) => `${column.name} ${column.type}`)
        .join("<br>");
      return `
        <article class="schema-table">
          <strong>${escapeHtml(table.name)}</strong>
          <code>${columns}</code>
        </article>
      `;
    })
    .join("");
}

function renderResults(result) {
  if (!result || !result.columns.length) {
    resultsTable.innerHTML = '<tbody><tr><td class="empty">No rows returned</td></tr></tbody>';
    resultMeta.textContent = "0 rows";
    return;
  }

  const header = result.columns.map((column) => `<th>${escapeHtml(column)}</th>`).join("");
  const rows = result.rows
    .map((row) => {
      const cells = result.columns
        .map((column) => `<td>${escapeHtml(formatCell(row[column]))}</td>`)
        .join("");
      return `<tr>${cells}</tr>`;
    })
    .join("");

  resultsTable.innerHTML = `<thead><tr>${header}</tr></thead><tbody>${rows}</tbody>`;
  resultMeta.textContent = `${result.row_count} row${result.row_count === 1 ? "" : "s"}${result.truncated ? " shown, truncated" : ""}`;
}

function formatCell(value) {
  if (value === null || value === undefined) return "";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

async function loadHealth() {
  try {
    const health = await api("/api/health");
    setStatus(health.llm_enabled ? "LLM ready" : "Local mode", true);
  } catch {
    setStatus("Offline", false);
  }
}

async function loadSchema() {
  const payload = await api("/api/schema");
  renderSchema(payload.tables);
}

async function askQuestion() {
  const question = questionEl.value.trim();
  if (!question) return;

  setBusy(true);
  reasoningEl.textContent = "Drafting SQL and reading the database...";
  try {
    const payload = await api("/api/ask", {
      method: "POST",
      body: JSON.stringify({ question, execute: true }),
    });
    sqlEditor.value = payload.sql;
    reasoningEl.textContent = `${payload.reasoning} Confidence: ${payload.confidence}. Source: ${payload.source}.`;
    renderResults(payload.result);
  } catch (error) {
    reasoningEl.textContent = error.message;
  } finally {
    setBusy(false);
  }
}

async function runSql() {
  const sql = sqlEditor.value.trim();
  if (!sql) return;

  setBusy(true);
  resultMeta.textContent = "Running query";
  try {
    const payload = await api("/api/query", {
      method: "POST",
      body: JSON.stringify({ sql }),
    });
    renderResults(payload);
  } catch (error) {
    resultMeta.textContent = error.message;
  } finally {
    setBusy(false);
  }
}

askButton.addEventListener("click", askQuestion);
runSqlButton.addEventListener("click", runSql);
refreshSchemaButton.addEventListener("click", async () => {
  setBusy(true);
  try {
    await loadSchema();
  } finally {
    setBusy(false);
  }
});
questionEl.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
    askQuestion();
  }
});

loadHealth();
loadSchema().catch(() => {
  schemaList.innerHTML = '<div class="empty">Schema unavailable</div>';
});
