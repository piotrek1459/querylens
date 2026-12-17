"use strict";

// Saved runs are read only when the comparison is opened. No question is sent to Ollama.
function showRunSummary(report, label) {
  const { passed, total, latency_p50_ms } = report.summary;
  const queries = report.outcomes.filter((item) => item.expected_status === "ok");
  const correct = queries.filter((item) => item.passed).length;
  const card = element("div", "run-card");
  card.append(element("span", "", label), element("strong", "", `${passed} / ${total} passed`),
    element("p", "", `${correct} / ${queries.length} analytics answers correct · ${number.format(latency_p50_ms / 1000)} s median`));
  return card;
}

function showAttempt(item, label) {
  const panel = element("section", "run-attempt");
  panel.append(element("h3", "", label), element("p", "", item.error || item.explanation));
  if (item.warning) panel.append(element("p", "report-note", item.warning));
  if (item.correction) {
    const first = element("details");
    first.append(element("summary", "", "One correction"), element("p", "", item.correction.error),
      element("pre", "sql-code", item.correction.sql));
    panel.append(first);
  }
  if (item.sql) panel.append(element("pre", "sql-code", item.sql));
  return panel;
}

function displayRows(rows) {
  if (!rows.length) return "No rows";
  return rows.map((row) => row.map((cell) => {
    if (cell === null) return "NULL";
    return typeof cell === "number" ? number.format(cell) : String(cell);
  }).join("  ·  ")).join("\n");
}

function compareCase(before, after) {
  const details = element("details", "run-case");
  const summary = element("summary");
  summary.append(element("span", "", after.question));
  for (const [label, attempt] of [["Before", before], ["After", after]]) {
    summary.append(element("span", attempt.passed ? "verdict pass" : "verdict fail",
      `${label} · ${attempt.passed ? "Pass" : "Fail"}`));
  }
  details.append(summary);
  if (after.expected_status === "ok") {
    const rows = element("div", "report-rows");
    for (const [label, values] of [["Expected", after.expected_rows], ["Before", before.actual_rows], ["After", after.actual_rows]]) {
      const column = element("div");
      column.append(element("strong", "", label), element("pre", "", displayRows(values)));
      rows.append(column);
    }
    details.append(rows);
  } else {
    const reason = after.expected_reason ? ` Expected reason · ${after.expected_reason.replaceAll("_", " ")}. ${after.reason_matched ? "Reason matched." : "Reason did not match."}` : "";
    details.append(element("p", "report-note", "This check passes when the model withholds SQL." + reason));
  }
  const attempts = element("div", "run-grid");
  attempts.append(showAttempt(before, "Before"), showAttempt(after, "After"));
  details.append(attempts);
  return details;
}

async function loadReports(suite) {
  state.reportSuite = suite;
  document.querySelectorAll("[data-suite]").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.suite === suite));
  });
  const content = $("report-content");
  content.textContent = "Reading saved results…";
  try {
    const [before, after] = await Promise.all(["before", "after"].map((stage) => api(`/api/reports/${suite}/${stage}`)));
    if (state.reportSuite !== suite) return;
    const prior = new Map(before.outcomes.map((item) => [item.id, item]));
    if (before.dataset_sha256 !== after.dataset_sha256 || before.model !== after.model ||
        prior.size !== after.outcomes.length || after.outcomes.some((item) => {
          const previous = prior.get(item.id);
          return previous?.question !== item.question || previous.expected_status !== item.expected_status ||
            JSON.stringify(previous.expected_rows) !== JSON.stringify(item.expected_rows);
        })) throw new Error("The saved runs use different questions, data or models.");
    const cards = element("div", "run-grid");
    cards.append(showRunSummary(before, "Before"), showRunSummary(after, "After"));
    const corrections = after.outcomes.filter((item) => item.correction).length;
    const note = element("p", "report-note",
      `${after.model} · ${corrections} automatic ${corrections === 1 ? "correction" : "corrections"} in the upgraded run. The score includes refusals. Reasons are checked separately.`);
    const cases = after.outcomes.map((item) => compareCase(prior.get(item.id), item));
    content.replaceChildren(cards, note, ...cases);
  } catch (error) {
    if (state.reportSuite === suite) content.textContent = error.message;
  }
}

function openReports() {
  $("guide-dialog").close();
  $("reports-dialog").showModal();
  loadReports("holdout");
}

$("reports-nav").addEventListener("click", openReports);
$("guide-results").addEventListener("click", openReports);
document.querySelectorAll("[data-suite]").forEach((button) => {
  button.addEventListener("click", () => loadReports(button.dataset.suite));
});
