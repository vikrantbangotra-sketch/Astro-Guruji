import fs from "node:fs";
import path from "node:path";
import { chromium } from "playwright";

const BASE = process.env.E2E_BASE_URL || "http://127.0.0.1:8786";
const OUT_DIR = process.env.SHOT_DIR || "";
const AXE_SRC = fs.readFileSync(
  path.resolve("node_modules/axe-core/axe.min.js"),
  "utf8",
);

function resolveBrowserExecutable() {
  const candidates = [
    process.env.PLAYWRIGHT_CHROME_PATH,
    "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
    "C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe",
    "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
  ].filter(Boolean);
  return candidates.find((c) => fs.existsSync(c));
}

async function auditView(page, label) {
  await page.addScriptTag({ content: AXE_SRC });
  const m = await page.evaluate(async () => {
    const axe = await window.axe.run(document, {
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
    let smallInputs = 0;
    for (const el of document.querySelectorAll(
      "input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=file]), select, textarea",
    )) {
      if (!isVis(el)) continue;
      if (parseFloat(getComputedStyle(el).fontSize || "16") < 15.8)
        smallInputs++;
    }
    const overflowPx = Math.max(
      0,
      document.documentElement.scrollWidth - window.innerWidth,
    );
    return {
      axeViolations: axe.violations.map((v) => ({
        id: v.id,
        impact: v.impact,
        count: v.nodes.length,
      })),
      smallInputs,
      overflowPx,
    };
  });
  return { label, ...m };
}

async function main() {
  const execPath = resolveBrowserExecutable();
  const browser = await chromium.launch({
    headless: true,
    ...(execPath ? { executablePath: execPath } : {}),
  });
  const results = [];
  const errors = [];

  try {
    // 1. Desktop (1440x900)
    const dCtx = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      deviceScaleFactor: 2,
    });
    const dPage = await dCtx.newPage();
    dPage.on("console", (m) => {
      if (m.type() === "error") errors.push(`desktop console: ${m.text()}`);
    });
    dPage.on("pageerror", (e) =>
      errors.push(`desktop pageerror: ${e.message}`),
    );

    await dPage.goto(`${BASE}/website`, { waitUntil: "networkidle" });
    const guestBtn = dPage.locator("#btnGwSkip");
    if (await guestBtn.isVisible()) {
      await guestBtn.click();
      await dPage.waitForTimeout(600);
    }

    await dPage
      .locator("#webTodayMiniRibbon button")
      .waitFor({ state: "visible", timeout: 8000 });
    if (OUT_DIR)
      await dPage.screenshot({
        path: path.join(OUT_DIR, "desktop_today_mini_ribbon.png"),
        fullPage: false,
      });

    await dPage.locator("#webTodayMiniRibbon button").click();
    await dPage
      .locator("#webMuhuratClockHost [data-muhurat-clock-root]")
      .waitFor({ state: "visible", timeout: 8000 });
    await dPage.waitForTimeout(350);
    results.push(await auditView(dPage, "Desktop Muhurat 24h Clock (General)"));
    if (OUT_DIR)
      await dPage.screenshot({
        path: path.join(OUT_DIR, "desktop_muhurat_clock.png"),
        fullPage: true,
      });

    // Quick Jump -> Rahu Kaal + switch to Shastra register
    await dPage
      .locator("#webMuhuratClockHost button", { hasText: "Rahu Kaal" })
      .click();
    await dPage.waitForTimeout(200);
    const resetVisible = await dPage
      .locator("#webMuhuratClockHost button", { hasText: "Reset to Now" })
      .isVisible();
    if (!resetVisible)
      throw new Error(
        "Desktop Reset to Now button did not appear after jumping to Rahu Kaal",
      );

    // Test Desktop mouse hover tooltip on Shastra button
    await dPage.locator("#webBtnShastra").hover();
    await dPage
      .locator("#gkHelpHoverTooltip")
      .waitFor({ state: "visible", timeout: 4000 });
    const tipTxt = await dPage.locator("#gkHelpHoverTooltip").textContent();
    if (!tipTxt || !tipTxt.includes("Shastra")) {
      throw new Error(`Desktop hover tooltip missing expected text: ${tipTxt}`);
    }
    if (OUT_DIR) {
      await dPage.screenshot({
        path: path.join(OUT_DIR, "desktop_hover_tooltip.png"),
        fullPage: false,
      });
    }

    await dPage.locator("#webBtnShastra").click();
    await dPage.waitForTimeout(250);
    if (OUT_DIR)
      await dPage.screenshot({
        path: path.join(OUT_DIR, "desktop_muhurat_shastra.png"),
        fullPage: false,
      });

    // Activity switch to Study -> Brahma jump chip appears
    await dPage.locator("#wmActivity").selectOption("study");
    await dPage.waitForTimeout(500);
    const brahmaVisible = await dPage
      .locator("#webMuhuratClockHost button", { hasText: "Brahma" })
      .isVisible();
    if (!brahmaVisible)
      throw new Error(
        "Brahma Muhurta quick jump chip did not appear for Study activity",
      );

    // Rest Hours adjustment persists to localStorage
    const restStart = dPage
      .locator('#webMuhuratClockHost input[type="time"]')
      .first();
    await restStart.fill("23:00");
    await restStart.dispatchEvent("change");
    await dPage.waitForTimeout(150);
    const savedRest = await dPage.evaluate(() =>
      JSON.parse(localStorage.getItem("gajkesari_rest_hours_v1") || "{}"),
    );
    if (savedRest.start !== "23:00")
      throw new Error(
        `Expected saved rest start 23:00, got ${savedRest.start}`,
      );
    await dCtx.close();

    // 2. Mobile (390x844)
    const mCtx = await browser.newContext({
      viewport: { width: 390, height: 844 },
      deviceScaleFactor: 2,
    });
    const mPage = await mCtx.newPage();
    mPage.on("console", (m) => {
      if (m.type() === "error") errors.push(`mobile console: ${m.text()}`);
    });
    mPage.on("pageerror", (e) => errors.push(`mobile pageerror: ${e.message}`));

    await mPage.goto(`${BASE}/app`, { waitUntil: "networkidle" });
    const mGuest = mPage.locator("#btnWelcomeGuest");
    if (await mGuest.isVisible()) {
      await mGuest.click();
      await mPage.waitForTimeout(600);
    }

    await mPage
      .locator("#mobileTodayMiniRibbon button")
      .waitFor({ state: "visible", timeout: 8000 });
    if (OUT_DIR)
      await mPage.screenshot({
        path: path.join(OUT_DIR, "mobile_today_mini_ribbon.png"),
        fullPage: false,
      });

    // Test Mobile subtle 'i' info button next to Saral / Shastra
    await mPage.locator("#btnInfoRegister").click();
    await mPage
      .locator("#gkHelpInfoSheet")
      .waitFor({ state: "visible", timeout: 4000 });
    const sheetTxt = await mPage.locator("#gkHelpInfoSheet").textContent();
    if (!sheetTxt || !sheetTxt.includes("Saral vs Shastra")) {
      throw new Error(`Mobile info sheet missing expected text: ${sheetTxt}`);
    }
    if (OUT_DIR) {
      await mPage.screenshot({
        path: path.join(OUT_DIR, "mobile_info_sheet.png"),
        fullPage: false,
      });
    }
    await mPage
      .locator("#gkHelpInfoSheet button", { hasText: "Got it" })
      .click();
    await mPage
      .locator("#gkHelpInfoSheet")
      .waitFor({ state: "hidden", timeout: 3000 });

    await mPage.locator("#mobileTodayMiniRibbon button").click();
    await mPage
      .locator("#mobileMuhuratClockHost [data-muhurat-clock-root]")
      .waitFor({ state: "visible", timeout: 8000 });
    await mPage.waitForTimeout(350);
    results.push(await auditView(mPage, "Mobile Muhurat 24h Clock (390x844)"));
    if (OUT_DIR) {
      await mPage.locator("#mobileMuhuratClockHost").scrollIntoViewIfNeeded();
      await mPage.waitForTimeout(200);
      await mPage.screenshot({
        path: path.join(OUT_DIR, "mobile_muhurat_clock.png"),
        fullPage: false,
      });
    }
    await mCtx.close();
  } finally {
    await browser.close();
  }

  console.log(JSON.stringify({ results, errors }, null, 2));
  let failed = errors.length > 0;
  for (const r of results) {
    if (r.axeViolations.length > 0 || r.smallInputs > 0 || r.overflowPx > 2)
      failed = true;
  }
  if (failed) process.exit(1);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
