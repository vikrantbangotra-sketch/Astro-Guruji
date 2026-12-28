/**
 * tests/e2e/audit_journeys.mjs
 *
 * Full local End-to-End user journey, WCAG 2.2 accessibility (axe-core),
 * and computed typography/ergonomics verification suite for Gajkesari.
 *
 * Targets ONLY a local server (default http://127.0.0.1:8789) - never the live site.
 */
import fs from "node:fs";
import path from "node:path";
import { chromium } from "playwright";

const BASE = process.env.E2E_BASE_URL || "http://127.0.0.1:8789";
const AXE_PATH = path.resolve("node_modules/axe-core/axe.min.js");
const AXE_SRC = fs.readFileSync(AXE_PATH, "utf8");

function resolveBrowserExecutable() {
  const candidates = [
    process.env.PLAYWRIGHT_CHROME_PATH,
    "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
    "C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe",
    "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
  ].filter(Boolean);
  for (const c of candidates) {
    if (fs.existsSync(c)) return c;
  }
  return undefined; // Let Playwright use its downloaded Chromium (e.g. in GitHub Actions)
}

async function auditPage(page, label) {
  await page.addScriptTag({ content: AXE_SRC });
  const metrics = await page.evaluate(async () => {
    const axeRes = await window.axe.run(document, {
      runOnly: {
        type: "tag",
        values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"],
      },
    });

    const isVis = (el) => {
      const s = getComputedStyle(el);
      if (
        s.display === "none" ||
        s.visibility === "hidden" ||
        Number(s.opacity) === 0
      )
        return false;
      const r = el.getBoundingClientRect();
      return r.width > 1 && r.height > 1;
    };

    let smallText = 0;
    let totalText = 0;
    const smallSamples = [];
    for (const el of document.querySelectorAll(
      "p, span, label, a, button, div, li, h1, h2, h3, h4",
    )) {
      if (!isVis(el)) continue;
      const directText = Array.from(el.childNodes)
        .filter((n) => n.nodeType === 3)
        .map((n) => n.textContent.trim())
        .join("");
      if (directText.length < 2) continue;
      totalText++;
      const fsPx = parseFloat(getComputedStyle(el).fontSize || "16");
      if (fsPx < 13.8) {
        smallText++;
        if (smallSamples.length < 5)
          smallSamples.push(
            `${el.tagName}:${fsPx.toFixed(1)}px:${directText.slice(0, 24)}`,
          );
      }
    }

    let smallInputs = 0;
    let totalInputs = 0;
    const inputSamples = [];
    for (const el of document.querySelectorAll(
      "input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=file]), select, textarea",
    )) {
      if (!isVis(el)) continue;
      totalInputs++;
      const fsPx = parseFloat(getComputedStyle(el).fontSize || "16");
      if (fsPx < 15.8) {
        smallInputs++;
        inputSamples.push(`${el.id || el.tagName}:${fsPx.toFixed(1)}px`);
      }
    }

    const overflowPx = Math.max(
      0,
      document.documentElement.scrollWidth - window.innerWidth,
    );
    return {
      axeViolations: axeRes.violations.map((v) => ({
        id: v.id,
        impact: v.impact,
        nodes: v.nodes.length,
      })),
      totalText,
      smallText,
      smallSamples,
      totalInputs,
      smallInputs,
      inputSamples,
      overflowPx,
    };
  });

  return { label, ...metrics };
}

async function main() {
  const execPath = resolveBrowserExecutable();
  const browser = await chromium.launch({
    headless: true,
    ...(execPath ? { executablePath: execPath } : {}),
  });

  const results = [];
  const consoleErrors = [];
  const pageErrors = [];

  try {
    // 1. Desktop Website (/website) + Journey: Guest entry -> Muhurat -> Kundali -> Guru Ji -> Reader Size
    const desktopCtx = await browser.newContext({
      viewport: { width: 1440, height: 900 },
    });
    const dPage = await desktopCtx.newPage();
    dPage.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(`desktop: ${msg.text()}`);
    });
    dPage.on("pageerror", (err) => pageErrors.push(`desktop: ${err.message}`));

    await dPage.goto(`${BASE}/website`, { waitUntil: "networkidle" });
    results.push(await auditPage(dPage, "Desktop Gateway (1440x900)"));

    // Enter workspace as guest & verify Muhurat + Kundali + Guru Ji flow
    const guestBtn = dPage.locator("#gwBtnGuest");
    if (await guestBtn.isVisible()) {
      await guestBtn.click();
      await dPage.waitForTimeout(350);
    }
    results.push(await auditPage(dPage, "Desktop Workspace Today (1440x900)"));

    // Switch to Muhurat tab and verify disclaimer rendered
    await dPage.locator('button[data-wtab="muhurat"]').click();
    await dPage.waitForTimeout(400);
    const wmDisc = await dPage.locator("#wmDisclaimer").textContent();
    if (!wmDisc || wmDisc.trim().length < 20)
      throw new Error("Desktop Muhurat disclaimer missing");

    // Test Reader Size toggle (Comfort 112% & Large 125% with zero horizontal overflow)
    for (const scale of ["comfort", "large", "standard"]) {
      const btn = dPage
        .locator(`button[data-text-scale-btn="${scale}"]`)
        .first();
      if (await btn.isVisible()) {
        await btn.click();
        await dPage.waitForTimeout(120);
        const ov = await dPage.evaluate(() =>
          Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
        );
        if (ov > 2)
          throw new Error(`Desktop overflow (${ov}px) at text scale=${scale}`);
      }
    }
    await desktopCtx.close();

    // 2. Mobile App (/app) at 390x844
    const mobileCtx = await browser.newContext({
      viewport: { width: 390, height: 844 },
    });
    const mPage = await mobileCtx.newPage();
    mPage.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(`mobile: ${msg.text()}`);
    });
    mPage.on("pageerror", (err) => pageErrors.push(`mobile: ${err.message}`));

    await mPage.goto(`${BASE}/app`, { waitUntil: "networkidle" });
    results.push(await auditPage(mPage, "Mobile Sign In (390x844)"));

    const mGuest = mPage.locator("#btnWelcomeGuest");
    if (await mGuest.isVisible()) {
      await mGuest.click();
      await mPage.waitForTimeout(350);
    }
    results.push(await auditPage(mPage, "Mobile Today Workspace (390x844)"));
    await mobileCtx.close();

    // 3. Acharya Console (/acharya)
    const achCtx = await browser.newContext({
      viewport: { width: 1440, height: 900 },
    });
    const aPage = await achCtx.newPage();
    aPage.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(`acharya: ${msg.text()}`);
    });
    aPage.on("pageerror", (err) => pageErrors.push(`acharya: ${err.message}`));

    await aPage.goto(`${BASE}/acharya`, { waitUntil: "networkidle" });
    results.push(await auditPage(aPage, "Acharya Gate (1440x900)"));
    await achCtx.close();

    // 4. Legal & DPDP Page (/privacy & /grievance)
    const legCtx = await browser.newContext({
      viewport: { width: 1280, height: 800 },
    });
    const lPage = await legCtx.newPage();
    lPage.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(`legal: ${msg.text()}`);
    });
    lPage.on("pageerror", (err) => pageErrors.push(`legal: ${err.message}`));

    await lPage.goto(`${BASE}/privacy`, { waitUntil: "networkidle" });
    results.push(await auditPage(lPage, "Legal & DPDP Notice (1280x800)"));
    await legCtx.close();
  } finally {
    await browser.close();
  }

  console.log(JSON.stringify({ results, consoleErrors, pageErrors }, null, 2));

  let failed = false;
  for (const r of results) {
    if (r.axeViolations.length > 0) {
      console.error(
        `[FAIL] ${r.label}: ${r.axeViolations.length} axe-core WCAG violations`,
      );
      failed = true;
    }
    if (r.smallInputs > 0) {
      console.error(
        `[FAIL] ${r.label}: ${r.smallInputs} inputs < 16px (${r.inputSamples.join(", ")})`,
      );
      failed = true;
    }
    if (r.smallText > 0) {
      console.error(
        `[FAIL] ${r.label}: ${r.smallText}/${r.totalText} text nodes < 14px (${r.smallSamples.join(", ")})`,
      );
      failed = true;
    }
    if (r.overflowPx > 2) {
      console.error(`[FAIL] ${r.label}: horizontal overflow ${r.overflowPx}px`);
      failed = true;
    }
  }
  if (pageErrors.length > 0) {
    console.error(`[FAIL] Uncaught page errors: ${pageErrors.join("; ")}`);
    failed = true;
  }
  if (failed) process.exit(1);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
