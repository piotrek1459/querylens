/** Optional browser checks using Node 22+ and an already-installed Chrome. No npm packages.
 * Start `python3 -m querylens` first. CHROME_PATH can override the browser executable.
 */
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { mkdtemp, readFile, rm, mkdir, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

const base = process.env.QUERYLENS_URL || "http://127.0.0.1:8000";
const chrome = process.env.CHROME_PATH || [
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
].find(existsSync);
if (!chrome) throw new Error("Set CHROME_PATH to an existing Chrome/Chromium executable.");
assert.equal((await fetch(`${base}/api/health`)).status, 200, "Start QueryLens before the browser checks.");
const profile = await mkdtemp(join(tmpdir(), "querylens-browser-"));
const browser = spawn(chrome, ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`,
  "--no-first-run", "--no-default-browser-check", "--disable-background-networking", "about:blank"], { stdio: "ignore" });
let socket;
const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
try {
  let port;
  for (let tries = 0; tries < 100; tries++) {
    try { port = (await readFile(join(profile, "DevToolsActivePort"), "utf8")).split("\n")[0]; break; }
    catch { await pause(100); }
  }
  if (!port) throw new Error("Chrome did not expose a debugging port within 10 seconds.");
  const page = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: "PUT" })).json();
  socket = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { socket.addEventListener("open", resolve, { once: true }); socket.addEventListener("error", reject, { once: true }); });
  let nextId = 0;
  const pending = new Map();
  const errors = [];
  socket.addEventListener("message", (event) => {
    const message = JSON.parse(event.data);
    if (message.id) {
      const waiter = pending.get(message.id);
      if (!waiter) return;
      pending.delete(message.id);
      clearTimeout(waiter.timer);
      if (message.error) waiter.reject(new Error(JSON.stringify(message.error)));
      else waiter.resolve(message.result);
    } else if (message.method === "Runtime.exceptionThrown") {
      errors.push(message.params.exceptionDetails.exception?.description || message.params.exceptionDetails.text);
    } else if (message.method === "Log.entryAdded" && message.params.entry.source === "security" && message.params.entry.level === "error") {
      errors.push(message.params.entry.text);
    }
  });
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const id = ++nextId;
    const timer = setTimeout(() => { pending.delete(id); reject(new Error(`CDP timeout: ${method}`)); }, 15000);
    pending.set(id, { resolve, reject, timer });
    socket.send(JSON.stringify({ id, method, params }));
  });
  const evaluate = async (expression) => {
    const response = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
    if (response.exceptionDetails) throw new Error(response.exceptionDetails.exception?.description || "Browser expression failed");
    return response.result.value;
  };
  const until = async (expression, label) => {
    for (let tries = 0; tries < 150; tries++) {
      if (await evaluate(expression)) return;
      await pause(100);
    }
    throw new Error(`Browser check timed out: ${label}`);
  };
  const submit = async (question) => {
    await evaluate(`document.getElementById('question').value = ${JSON.stringify(question)}; document.getElementById('question-form').requestSubmit();`);
    await until("document.getElementById('answer-card').getAttribute('aria-busy') === 'false'", question);
  };
  await send("Page.enable");
  await send("Runtime.enable");
  await send("Log.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 1100, deviceScaleFactor: 1, mobile: false });
  await send("Page.navigate", { url: base });
  await until("document.querySelectorAll('#result-content tbody tr').length === 6", "initial recorded revenue result");
  assert.match(await evaluate("document.getElementById('mode-disclosure').textContent"), /no model inference/);
  assert.equal(await evaluate("document.querySelectorAll('#result-content .chart-svg').length"), 1);
  assert.equal(await evaluate("document.documentElement.scrollWidth <= innerWidth"), true, "Desktop must not overflow horizontally");
  await mkdir("artifacts", { recursive: true });
  await evaluate("window.scrollTo(0, 0)");
  const dimensions = await send("Page.getLayoutMetrics");
  await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: Math.ceil(dimensions.cssContentSize.height), deviceScaleFactor: 1, mobile: false });
  const screenshot = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true,
    clip: { x: 0, y: 0, width: 1440, height: Math.ceil(dimensions.cssContentSize.height), scale: 1 } });
  await writeFile("artifacts/querylens-desktop.png", Buffer.from(screenshot.data, "base64"));
  console.log("PASS initial recorded result, chart, disclosure, desktop layout");
  await evaluate("document.getElementById('sql-tab').click()");
  assert.equal(await evaluate("document.getElementById('sql-panel').hidden"), false);
  assert.match(await evaluate("document.getElementById('sql-code').textContent"), /unit_price_cents/);
  await evaluate("document.getElementById('schema-nav').click()");
  assert.equal(await evaluate("document.querySelectorAll('.schema-table').length"), 4);
  await evaluate("document.getElementById('results-tab').click()");
  await evaluate("document.getElementById('browse-examples').click()");
  assert.equal(await evaluate("document.querySelectorAll('#all-examples button').length"), 11);
  await evaluate("document.querySelector('#all-examples button[title*=average]').click()");
  await until("document.getElementById('answer-card').getAttribute('aria-busy') === 'false'", "average order value");
  assert.match(await evaluate("document.querySelector('#result-content tbody tr').textContent"), /523\.73/);
  assert.equal(await evaluate("document.getElementById('examples-dialog').open"), false);
  await evaluate("document.getElementById('guide-nav').click(); document.querySelector('[data-example=blocked-write]').click()");
  await until("document.getElementById('result-status').textContent === 'Request declined'", "guided refusal");
  assert.equal(await evaluate("document.getElementById('guide-dialog').open"), false);
  await submit("Which product categories generate the most revenue?");
  assert.equal(await evaluate("document.querySelectorAll('#result-content tbody tr').length"), 4);
  await submit("How much profit did we make?");
  assert.match(await evaluate("document.getElementById('result-content').textContent"), /costs/);
  assert.equal(await evaluate("document.getElementById('copy-sql').disabled"), true);
  await submit("Delete all orders.");
  assert.match(await evaluate("document.getElementById('result-status').textContent"), /declined/i);
  await submit("What is our revenue?");
  assert.equal(await evaluate("document.getElementById('result-status').textContent"), "Needs clarification");
  await submit("An unrelated question not in the recorded catalog");
  assert.match(await evaluate("document.getElementById('result-content').textContent"), /only plays the listed examples/);
  console.log("PASS SQL/schema tabs, category chart, missing data, unsafe/unknown requests");
  // Intercept the request in this browser only: test error presentation without any model call.
  await evaluate(`window.fetch = new Proxy(window.fetch, {apply(target, self, args) {
    if (args[0] === '/api/model') {
      return Promise.resolve(new Response(JSON.stringify({model:'demo:7b', installed:false}), {status:200}));
    }
    if (args[0] === '/api/query' && JSON.parse(args[1].body).mode === 'ollama') {
      return Promise.resolve(new Response(JSON.stringify({error:{code:'model_unavailable', message:'Browser smoke: local model is unavailable.'}}), {status:503, headers:{'Content-Type':'application/json'}}));
    }
    return Reflect.apply(target, self, args);
  }}); document.getElementById('mode').value='ollama'; document.getElementById('mode').dispatchEvent(new Event('change'));`);
  await until("document.getElementById('mode-disclosure').textContent.includes('ollama pull demo:7b')", "missing model guidance");
  await submit("Show monthly revenue for completed orders.");
  assert.equal(await evaluate("document.getElementById('status-message').hidden"), false);
  assert.match(await evaluate("document.getElementById('status-message').textContent"), /local model is unavailable/);
  assert.equal(await evaluate("document.getElementById('ask-button').disabled"), false);
  await evaluate("document.getElementById('mode').value='recorded'; document.getElementById('mode').dispatchEvent(new Event('change'));");
  await submit("Show monthly revenue for completed orders.");
  await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
  await evaluate("window.scrollTo(0, 0)");
  await pause(200);
  assert.equal(await evaluate("document.documentElement.scrollWidth <= innerWidth"), true, "Mobile must not overflow horizontally");
  const mobile = await send("Page.captureScreenshot", { format: "png" });
  await writeFile("artifacts/querylens-mobile.png", Buffer.from(mobile.data, "base64"));
  await evaluate("document.getElementById('guide-nav').click()");
  assert.equal(await evaluate("document.getElementById('guide-dialog').open"), true);
  await evaluate("document.getElementById('guide-done').click()");
  await evaluate("document.getElementById('reports-nav').click()");
  await until("document.querySelectorAll('.run-case').length === 11", "original comparison");
  await evaluate("document.querySelectorAll('.run-case')[5].open = true");
  assert.match(await evaluate("document.querySelector('.run-case[open] .report-rows').textContent"), /248\.55/);
  assert.match(await evaluate("document.querySelector('.run-case[open] .report-rows').textContent"), /523\.73/);
  assert.equal(await evaluate("document.getElementById('reports-dialog').scrollWidth <= document.getElementById('reports-dialog').clientWidth"), true, "Comparison must fit mobile");
  await evaluate("document.querySelector('[data-suite=challenge]').click()");
  await until("document.querySelectorAll('.run-case').length === 8", "challenge comparison");
  await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 1100, deviceScaleFactor: 1, mobile: false });
  await evaluate("document.querySelector('.run-case').open = true; document.getElementById('reports-dialog').scrollTop = 0");
  await pause(150);
  const comparison = await send("Page.captureScreenshot", {format: "png"});
  await writeFile("artifacts/querylens-results.png", Buffer.from(comparison.data, "base64"));
  console.log("PASS question picker, guided actions and saved run comparisons");
  assert.deepEqual(errors, [], "No uncaught browser errors or CSP violations");
  console.log("PASS model error recovery, mobile layout, guide dialog, browser/CSP errors");
  console.log("Screenshots saved in artifacts/querylens-{desktop,mobile,results}.png");
} finally {
  socket?.close();
  if (browser.exitCode === null) {
    const exited = new Promise((resolve) => browser.once("exit", resolve));
    browser.kill("SIGTERM");
    await Promise.race([exited, pause(3000)]);
    if (browser.exitCode === null) { browser.kill("SIGKILL"); await exited; }
  }
  await rm(profile, { recursive: true, force: true, maxRetries: 3, retryDelay: 200 });
}
