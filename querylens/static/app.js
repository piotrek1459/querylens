"use strict";

const $ = (id) => document.getElementById(id);
const state = { catalog: null, result: null, activeTab: "results", request: null, sequence: 0,
  toastTimer: null, modelCheck: null, reportSuite: null };
const svgNamespace = "http://www.w3.org/2000/svg";
const money = new Intl.NumberFormat("en-GB", { style: "currency", currency: "PLN", maximumFractionDigits: 2 });
const number = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 2 });
const shortNumber = new Intl.NumberFormat("en-GB", { notation: "compact", maximumFractionDigits: 1 });

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

function svgElement(tag, attributes = {}, text) {
  const node = document.createElementNS(svgNamespace, tag);
  Object.entries(attributes).forEach(([key, value]) => node.setAttribute(key, String(value)));
  if (text !== undefined) node.textContent = String(text);
  return node;
}

async function api(path, options = {}) {
  const response = await fetch(path, { ...options, headers: { "Content-Type": "application/json", ...options.headers } });
  let body;
  try { body = await response.json(); } catch { throw new Error("The server returned an unreadable response. Check the terminal and try again."); }
  if (!response.ok) {
    const error = new Error(body.error?.message || `The request failed (${response.status}).`);
    error.code = body.error?.code;
    throw error;
  }
  return body;
}

function notify(message) {
  clearTimeout(state.toastTimer);
  $("toast").textContent = message;
  $("toast").hidden = false;
  state.toastTimer = setTimeout(() => { $("toast").hidden = true; }, 3200);
}

function switchTab(name, focus = false) {
  state.activeTab = name;
  document.querySelectorAll("[data-tab]").forEach((tab) => {
    const active = tab.dataset.tab === name;
    tab.classList.toggle("active", active);
    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
    $(`${tab.dataset.tab}-panel`).hidden = !active;
    if (active && focus) tab.focus();
  });
}

function setStatus(label, kind = "") {
  $("result-status").textContent = label;
  $("result-status").className = `result-status ${kind}`.trim();
}

function message(title, detail, kind = "") {
  const box = $("status-message");
  box.replaceChildren(element("strong", "", title), document.createTextNode(detail));
  box.className = `status-message ${kind}`.trim();
  box.hidden = false;
}

function emptyState(title, detail, symbol = "⌕") {
  const wrapper = element("div", "empty-state");
  const icon = element("span", "empty-symbol", symbol);
  icon.setAttribute("aria-hidden", "true");
  wrapper.append(icon, element("h3", "", title), element("p", "", detail));
  $("result-content").replaceChildren(wrapper);
}

function setBusy(busy) {
  $("answer-card").setAttribute("aria-busy", String(busy));
  $("ask-button").disabled = busy;
  $("ask-button").classList.toggle("loading", busy);
  $("ask-button").querySelector("span").textContent = busy ? "Working…" : "Ask QueryLens";
  $("question").readOnly = busy;
  document.querySelectorAll("[data-question], [data-example]").forEach((button) => { button.disabled = busy; });
}

async function setModeDisclosure() {
  const live = $("mode").value === "ollama";
  const disclosure = $("mode-disclosure");
  state.modelCheck?.abort();
  const check = new AbortController();
  state.modelCheck = check;
  disclosure.className = "";
  disclosure.textContent = live ? "Checking Ollama…" : "Recorded examples · no model inference";
  if (!live) return;
  try {
    const info = await api("/api/model", { signal: check.signal });
    if (state.modelCheck !== check) return;
    disclosure.className = info.installed ? "available" : "unavailable";
    disclosure.textContent = info.installed ? `Ollama · ${info.model} installed` : `Missing model. Run ollama pull ${info.model}`;
  } catch (error) {
    if (state.modelCheck !== check) return;
    disclosure.className = "unavailable";
    disclosure.textContent = error.message;
  }
  if (disclosure.className === "unavailable") {
    const retry = element("button", "inline-button", "Check again");
    retry.type = "button";
    retry.addEventListener("click", setModeDisclosure);
    disclosure.append(retry);
  }
}

function updateSelectedExample(question) {
  document.querySelectorAll("[data-question]").forEach((button) => {
    const selected = button.dataset.question === question;
    button.classList.toggle("selected", selected);
    button.setAttribute("aria-pressed", String(selected));
  });
}

function chooseExample(example) {
  if (state.request) return;
  $("question").value = example.question;
  updateSelectedExample(example.question);
  switchTab("results");
  runQuery();
}

function displayCatalog(catalog) {
  state.catalog = catalog;
  $("dataset-period").textContent = catalog.period || "January – June 2025";
  $("dataset-description").textContent = catalog.description;
  $("revenue-value").textContent = money.format(catalog.metrics.revenue);
  $("orders-value").textContent = number.format(catalog.metrics.completed_orders);
  $("average-value").textContent = money.format(catalog.metrics.average_order_value);
  const sidebar = $("sidebar-examples");
  const quick = $("quick-examples");
  sidebar.replaceChildren();
  quick.replaceChildren();
  const all = $("all-examples");
  all.replaceChildren();
  function addExample(parent, example, label, style) {
    const button = element("button", style, label);
    button.type = "button";
    button.dataset.question = example.question;
    button.title = example.question;
    button.addEventListener("click", () => {
      if ($("examples-dialog").open) $("examples-dialog").close();
      chooseExample(example);
    });
    parent.append(button);
  }
  const shortcuts = {
    "monthly-revenue": "Monthly revenue",
    "average-order": "Average order value",
    "category-revenue": "Revenue by category",
    "top-products": "Top products",
    "top-customers": "Top customers",
  };
  const prompts = {
    "average-order": "Average order value",
    "category-revenue": "Sales by category",
    "missing-data": "Profit",
  };
  const byId = new Map(catalog.examples.map((example) => [example.id, example]));
  for (const [id, label] of Object.entries(shortcuts)) {
    if (byId.has(id)) addExample(sidebar, byId.get(id), label, "sample-button");
  }
  for (const [id, label] of Object.entries(prompts)) {
    if (byId.has(id)) addExample(quick, byId.get(id), label, "quick-button");
  }
  for (const example of catalog.examples) addExample(all, example, example.question, "question-option");
  $("browse-examples").textContent = `All questions (${catalog.examples.length})`;
  const schema = $("schema-grid");
  schema.replaceChildren();
  catalog.tables.forEach((table) => {
    const card = element("article", "schema-table");
    const heading = element("div", "schema-table-title");
    heading.append(element("h3", "", table.name), element("p", "", table.description));
    const columns = element("ul", "schema-columns");
    table.columns.forEach((column) => {
      const item = element("li");
      item.append(element("span", "", column.name), element("span", "", column.type));
      columns.append(item);
    });
    card.append(heading, columns);
    schema.append(card);
  });
  $("business-rules").replaceChildren(...catalog.business_rules.map((rule) => element("li", "", rule)));
  updateSelectedExample($("question").value);
}

function readableColumn(column) {
  return String(column).replace(/_/g, " ").replace(/\b\w/g, (character) => character.toUpperCase()).replace(/\bPln\b/g, "PLN");
}

function formatCell(value, column) {
  if (value === null || value === undefined) return "NULL";
  if (typeof value === "number" && Number.isFinite(value)) {
    if (/_pln$/i.test(column)) return money.format(value);
    return number.format(value);
  }
  return String(value);
}

function isNumericColumn(rows, index) {
  const values = rows.map((row) => row[index]).filter((value) => value !== null && value !== undefined);
  return values.length > 0 && values.every((value) => typeof value === "number" && Number.isFinite(value));
}

function renderTable(result) {
  const section = element("div");
  const toolbar = element("div", "table-toolbar");
  toolbar.append(element("h3", "", "Result table"), element("span", "", `${result.rows.length} ${result.rows.length === 1 ? "row" : "rows"}`));
  const wrapper = element("div", "table-wrap");
  const table = element("table");
  const caption = element("caption", "visually-hidden", `Results for: ${result.question}`);
  const head = element("thead");
  const headRow = element("tr");
  result.columns.forEach((column, index) => {
    const cell = element("th", isNumericColumn(result.rows, index) ? "numeric" : "", readableColumn(column));
    cell.scope = "col";
    headRow.append(cell);
  });
  head.append(headRow);
  const body = element("tbody");
  result.rows.forEach((row) => {
    const tr = element("tr");
    result.columns.forEach((column, index) => {
      const value = row[index];
      const td = element("td", isNumericColumn(result.rows, index) ? "numeric" : "", formatCell(value, column));
      if (value === null || value === undefined) td.classList.add("null-value");
      tr.append(td);
    });
    body.append(tr);
  });
  table.append(caption, head, body);
  wrapper.append(table);
  section.append(toolbar, wrapper);
  if (result.truncated) section.append(element("p", "truncation-note", "The result reached the 100-row display limit. Narrow your question to explore a smaller result."));
  return section;
}

function compactLabel(value, maximum = 19) {
  const label = String(value ?? "Unknown");
  if (/^\d{4}-\d{2}$/.test(label)) {
    const month = Number(label.slice(5));
    if (month >= 1 && month <= 12) return new Intl.DateTimeFormat("en", { month: "short", timeZone: "UTC" }).format(new Date(`${label}-01T00:00:00Z`));
  }
  return label.length > maximum ? `${label.slice(0, maximum - 1)}…` : label;
}

function renderChart(result) {
  const config = result.chart;
  if (!config || !["bar", "line"].includes(config.type)) return null;
  const labelIndex = result.columns.indexOf(config.label);
  const valueIndex = result.columns.indexOf(config.value);
  if (labelIndex < 0 || valueIndex < 0) return null;
  const points = result.rows.filter((row) => typeof row[valueIndex] === "number" && Number.isFinite(row[valueIndex])).slice(0, 20);
  if (points.length === 0) return null;
  const wrapper = element("div", "chart-wrap");
  const width = 620;
  const height = 288;
  const margin = { top: 22, right: 18, bottom: 43, left: 56 };
  const plotWidth = width - margin.left - margin.right;
  const plotHeight = height - margin.top - margin.bottom;
  const values = points.map((point) => point[valueIndex]);
  let low = Math.min(0, ...values);
  let high = Math.max(0, ...values);
  if (high === low) high = low + 1;
  const range = high - low;
  high += range * .13;
  if (low < 0) low -= range * .08;
  const y = (value) => margin.top + plotHeight * (1 - (value - low) / (high - low));
  const step = plotWidth / points.length;
  const x = (index) => margin.left + step * (index + .5);
  const svg = svgElement("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": `${readableColumn(config.value)} by ${readableColumn(config.label)}. Exact values are in the result table below.`, class: "chart-svg" });
  const title = svgElement("title", {}, `${readableColumn(config.value)} by ${readableColumn(config.label)}`);
  svg.append(title);
  const defs = svgElement("defs");
  const gradient = svgElement("linearGradient", { id: "chart-fill", x1: "0", y1: "0", x2: "0", y2: "1" });
  gradient.append(svgElement("stop", { offset: "0%", "stop-color": "#a38ae9", "stop-opacity": ".20" }), svgElement("stop", { offset: "100%", "stop-color": "#a38ae9", "stop-opacity": ".015" }));
  defs.append(gradient);
  svg.append(defs);
  for (let index = 0; index <= 4; index += 1) {
    const value = low + (high - low) * index / 4;
    const lineY = y(value);
    svg.append(svgElement("line", { x1: margin.left, x2: width - margin.right, y1: lineY, y2: lineY, class: "grid-line" }));
    svg.append(svgElement("text", { x: margin.left - 12, y: lineY + 3, "text-anchor": "end" }, shortNumber.format(value)));
  }
  if (low < 0) svg.append(svgElement("line", { x1: margin.left, x2: width - margin.right, y1: y(0), y2: y(0), stroke: "#d6ddea", "stroke-width": "1" }));
  const labelInterval = Math.max(1, Math.ceil(points.length / 6));
  points.forEach((point, index) => {
    if (index % labelInterval === 0) svg.append(svgElement("text", { x: x(index), y: height - 14, "text-anchor": "middle" }, compactLabel(point[labelIndex], Math.max(6, Math.floor(step * labelInterval / 8)))));
  });
  if (config.type === "line") {
    const path = points.map((point, index) => `${index === 0 ? "M" : "L"} ${x(index)} ${y(point[valueIndex])}`).join(" ");
    const area = `${path} L ${x(points.length - 1)} ${y(0)} L ${x(0)} ${y(0)} Z`;
    svg.append(svgElement("path", { d: area, fill: "url(#chart-fill)" }), svgElement("path", { d: path, class: "data-line" }));
    points.forEach((point, index) => {
      const dot = svgElement("circle", { cx: x(index), cy: y(point[valueIndex]), r: 4.2, class: "data-dot" });
      dot.append(svgElement("title", {}, `${point[labelIndex]}: ${formatCell(point[valueIndex], config.value)}`));
      svg.append(dot);
    });
  } else {
    const barWidth = Math.min(66, step * .56);
    points.forEach((point, index) => {
      const value = point[valueIndex];
      const barHeight = Math.abs(y(value) - y(0));
      const bar = svgElement("rect", { x: x(index) - barWidth / 2, y: Math.min(y(value), y(0)), width: barWidth, height: Math.max(barHeight, value === 0 ? 1 : 0), rx: 4, class: "bar" });
      bar.append(svgElement("title", {}, `${point[labelIndex]}: ${formatCell(value, config.value)}`));
      svg.append(bar);
    });
  }
  wrapper.append(svg);
  if (result.rows.length > points.length) wrapper.append(element("p", "chart-note", `Showing ${points.length} numeric points. The table contains all returned rows.`));
  return wrapper;
}

function renderResult(result) {
  state.result = result;
  $("status-message").hidden = true;
  $("export-button").disabled = result.status !== "ok" || result.rows.length === 0;
  $("copy-sql").disabled = !result.sql;
  $("sql-code").textContent = result.sql || (result.correction
    ? "No final SQL was returned after review." : "No SQL was executed for this request.");
  $("correction").hidden = !result.correction;
  $("correction").open = false;
  $("correction-reason").textContent = result.correction?.error || "";
  $("correction-sql").textContent = result.correction?.sql || "";
  if (result.warning) message("Check this answer.", result.warning, "warning");
  const recorded = result.mode === "recorded";
  const execution = result.sql ? "executed on SQLite" : result.correction ? "no result after correction" : "no SQL executed";
  $("query-provenance").textContent = recorded ? `Recorded example · no model inference · ${execution}` : `Live AI · ${result.model || "Ollama"} · ${execution}`;
  $("query-timing").textContent = recorded ? `${number.format(result.elapsed_ms)} ms total` :
    `${number.format(result.planning_ms / 1000)} s planning · ${number.format(result.elapsed_ms / 1000)} s total`;
  if (result.status === "refused") {
    setStatus(result.reason === "clarify" ? "Needs clarification" : "Request declined", "warning");
    $("answer-subtitle").textContent = "No results returned";
    emptyState(result.question, result.explanation, "◇");
    return;
  }
  setStatus("Read-only query", "success");
  $("answer-subtitle").textContent = `${result.rows.length} ${result.rows.length === 1 ? "row" : "rows"} returned · ${recorded ? "Recorded example" : "Live AI"}${result.correction ? " · One correction" : ""}`;
  if (result.rows.length === 0) {
    emptyState("No matching rows.", result.explanation || "The query ran successfully, but no records matched these conditions.");
    return;
  }
  const content = $("result-content");
  content.replaceChildren();
  const heading = element("div", "chart-heading");
  const headingText = element("div");
  headingText.append(element("h3", "", result.question), element("p", "", result.explanation));
  heading.append(headingText);
  const chart = renderChart(result);
  if (chart) {
    const key = element("div", "chart-key");
    key.append(element("span"), document.createTextNode(readableColumn(result.chart.value)));
    heading.append(key);
  }
  content.append(heading);
  const layout = element("div", chart && result.columns.length === 2 ? "visual-results" : "");
  if (chart) layout.append(chart);
  layout.append(renderTable(result));
  content.append(layout);
}

async function runQuery({ initial = false } = {}) {
  const question = $("question").value.trim();
  if (!question) { $("question").focus(); return; }
  if (state.request) return;
  switchTab("results");
  $("correction").hidden = true;
  const sequence = ++state.sequence;
  state.request = new AbortController();
  const mode = $("mode").value;
  state.result = null;
  $("export-button").disabled = true;
  $("copy-sql").disabled = true;
  $("sql-code").textContent = "Preparing the query…";
  $("status-message").hidden = true;
  $("answer-subtitle").textContent = mode === "recorded" ? "Running the saved query." : "Ollama is generating SQL.";
  $("query-provenance").textContent = mode === "recorded" ? "Recorded example · no model inference" : "Live model inference through Ollama";
  $("query-timing").textContent = "";
  updateSelectedExample(question);
  setStatus("Working…");
  setBusy(true);
  const loader = element("div", "loading-state");
  const bars = element("div", "loading-bars");
  bars.setAttribute("aria-hidden", "true");
  bars.append(element("span"), element("span"), element("span"));
  loader.append(bars, document.createTextNode(mode === "recorded" ? "Running the SQL example…" : "Asking Ollama…"), element("p", "", mode === "recorded" ? "The result comes from the sample database." : "The first request may take longer while the model loads."));
  $("result-content").replaceChildren(loader);
  if (!initial) {
    $("answer-card").scrollIntoView({block: "start"});
    $("answer-card").focus({preventScroll: true});
  }
  const started = performance.now();
  const timer = setInterval(() => {
    if (sequence === state.sequence) setStatus(`Working · ${Math.floor((performance.now() - started) / 1000)} s`);
  }, 1000);
  try {
    const result = await api("/api/query", { method: "POST", body: JSON.stringify({ question, mode }), signal: state.request.signal });
    if (sequence !== state.sequence) return;
    renderResult(result);
  } catch (error) {
    if (error.name === "AbortError" || sequence !== state.sequence) return;
    setStatus("Could not complete", "error");
    $("answer-subtitle").textContent = "The request stopped before an answer could be shown.";
    $("sql-code").textContent = "No successful SQL result is available.";
    const blocked = error.code === "query_rejected";
    const modelError = error.code === "model_unavailable";
    if (blocked) setStatus("Query blocked", "warning");
    message(blocked ? "SQLite blocked the query." : modelError ? "Ollama could not return a plan." : "Query failed.", error.message, blocked ? "warning" : "error");
    emptyState(question, modelError ? "Check Ollama or choose Recorded examples to rehearse offline." :
      "Use the Data dictionary to narrow your question to a supported metric.", "◇");
  } finally {
    clearInterval(timer);
    if (sequence === state.sequence) {
      state.request = null;
      setBusy(false);
    }
  }
}

function csvCell(value) {
  let text = value === null || value === undefined ? "" : String(value);
  if (typeof value === "string" && /^[\s]*[=+\-@\t\r]/.test(text)) text = `'${text}`;
  return `"${text.replace(/"/g, '""')}"`;
}

function exportCsv() {
  const result = state.result;
  if (!result || result.status !== "ok") return;
  const lines = [result.columns, ...result.rows].map((row) => row.map(csvCell).join(",")).join("\r\n");
  const blob = new Blob(["\uFEFF", lines], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = element("a");
  link.href = url;
  link.download = "querylens-results.csv";
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  notify("Result table exported as CSV.");
}

document.querySelectorAll("[data-tab]").forEach((tab) => {
  tab.addEventListener("click", () => switchTab(tab.dataset.tab));
  tab.addEventListener("keydown", (event) => {
    const tabs = Array.from(document.querySelectorAll("[data-tab]"));
    const index = tabs.indexOf(tab);
    let target;
    if (event.key === "ArrowRight") target = (index + 1) % tabs.length;
    if (event.key === "ArrowLeft") target = (index + tabs.length - 1) % tabs.length;
    if (event.key === "Home") target = 0;
    if (event.key === "End") target = tabs.length - 1;
    if (target !== undefined) { event.preventDefault(); switchTab(tabs[target].dataset.tab, true); }
  });
});

$("question-form").addEventListener("submit", (event) => { event.preventDefault(); runQuery(); });
$("question").addEventListener("keydown", (event) => { if ((event.metaKey || event.ctrlKey) && event.key === "Enter") { event.preventDefault(); runQuery(); } });
$("question").addEventListener("input", () => updateSelectedExample($("question").value));
$("export-button").addEventListener("click", exportCsv);
$("copy-sql").addEventListener("click", async () => {
  if (!state.result?.sql) return;
  try { await navigator.clipboard.writeText(state.result.sql); notify("SQL copied to clipboard."); }
  catch { notify("Clipboard is unavailable. Select the SQL text to copy it."); }
});
$("schema-nav").addEventListener("click", () => { switchTab("schema"); $("answer-card").scrollIntoView({ behavior: "smooth", block: "start" }); $("schema-tab").focus({ preventScroll: true }); });
$("workspace-nav").addEventListener("click", () => { switchTab("results"); $("question").focus(); });
function exampleHint() {
  return $("mode").value === "ollama" ? "Each question runs live through Ollama. The first request may take longer." :
    "Recorded mode runs saved SQL on the shop database. No model inference runs.";
}
$("guide-nav").addEventListener("click", () => {
  $("guide-mode").textContent = exampleHint();
  $("guide-dialog").showModal();
});
$("browse-examples").addEventListener("click", () => {
  $("examples-intro").textContent = exampleHint();
  $("examples-dialog").showModal();
});
document.querySelectorAll("[data-close]").forEach((button) => {
  button.addEventListener("click", () => button.closest("dialog").close());
});
document.querySelectorAll("[data-example]").forEach((button) => {
  button.addEventListener("click", () => {
    const example = state.catalog?.examples.find((e) => e.id === button.dataset.example);
    $("guide-dialog").close();
    if (example) chooseExample(example);
    else notify("Questions are unavailable. Reload the page.");
  });
});
$("mode").addEventListener("change", () => {
  if (state.request) state.request.abort();
  state.sequence += 1;
  state.request = null;
  state.result = null;
  setBusy(false);
  setModeDisclosure();
  $("status-message").hidden = true;
  $("export-button").disabled = true;
  $("copy-sql").disabled = true;
  $("sql-code").textContent = "Ask a question to see its SQL.";
  $("correction").hidden = true;
  $("query-provenance").textContent = $("mode").value === "recorded" ? "Recorded examples · no model inference" : "Live model selected · Ollama required";
  $("query-timing").textContent = "";
  $("answer-subtitle").textContent = "Choose a question to begin.";
  switchTab("results");
  setStatus("Ready to explore");
  emptyState($("mode").value === "recorded" ? "Explore a recorded example." : "Ask your local AI model.", $("mode").value === "recorded" ? "Choose a sample question. Its curated SQL will run against the real sample database." : "Your question and the database schema are sent to Ollama. QueryLens validates and executes the returned SQL.");
});

async function init() {
  setModeDisclosure();
  try {
    const [catalog, health] = await Promise.all([api("/api/catalog"), api("/api/health")]);
    displayCatalog(catalog);
    if (health.mode === "ollama") { $("mode").value = "ollama"; setModeDisclosure(); }
    if (catalog.examples.length) {
      $("question").value = catalog.examples[0].question;
      if ($("mode").value === "recorded") await runQuery({initial: true});
      else emptyState("Ask your first question", `Use ${health.model || "your Ollama model"} to generate a query, then inspect the SQL and results.`);
    }
  } catch (error) {
    setStatus("Server unavailable", "error");
    message("The workspace could not load.", error.message, "error");
    emptyState("Start the QueryLens server.", "Follow the local run command in the README, then refresh this page.", "◇");
    $("sidebar-examples").replaceChildren(element("span", "sidebar-placeholder", "Start the server to load examples."));
  }
}

init();
