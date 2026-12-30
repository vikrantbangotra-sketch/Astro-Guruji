/**
 * tests/e2e/kundali_clarity.mjs
 *
 * End-to-end Playwright + axe-core verification and visual screenshot capture
 * for Gajkesari's beginner-friendly Kundali Clarity upgrade (Desktop + Mobile).
 *
 * Usage:
 *   BASE_URL=http://127.0.0.1:8789 SHOT_DIR=<dir> node tests/e2e/kundali_clarity.mjs
 */
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { chromium } from "playwright";

const BASE_URL =
  process.env.E2E_BASE_URL || process.env.BASE_URL || "http://127.0.0.1:8789";
const SHOT_DIR = process.env.SHOT_DIR || "";
const AXE_SRC = fs.readFileSync(
  path.resolve("node_modules/axe-core/axe.min.js"),
  "utf8",
);

if (SHOT_DIR) fs.mkdirSync(SHOT_DIR, { recursive: true });

function resolveBrowserExecutable() {
  const candidates = [
    process.env.PLAYWRIGHT_CHROME_PATH,
    "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
    "C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe",
    "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
  ].filter(Boolean);
  return candidates.find((c) => fs.existsSync(c));
}

async function checkAxe(page, label) {
  await page.addScriptTag({ content: AXE_SRC });
  const results = await page.evaluate(async () => {
    return window.axe.run(document, {
      runOnly: {
        type: "tag",
        values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"],
      },
    });
  });
  const serious = results.violations.filter((v) =>
    ["critical", "serious"].includes(v.impact),
  );
  if (serious.length) {
    console.error(`[AXE FAIL] ${label}:`, JSON.stringify(serious, null, 2));
  }
  assert.equal(
    serious.length,
    0,
    `${label}: unexpected serious/critical axe violations`,
  );
}

async function run() {
  const executablePath = resolveBrowserExecutable();
  const browser = await chromium.launch({
    headless: true,
    ...(executablePath ? { executablePath } : {}),
  });
  try {
    // ===================== 1. DESKTOP (1440x900) =====================
    const dCtx = await browser.newContext({
      viewport: { width: 1440, height: 900 },
    });
    const dPage = await dCtx.newPage();
    const dErrors = [];
    dPage.on("console", (m) => {
      if (m.type() === "error") dErrors.push(m.text());
    });
    dPage.on("pageerror", (e) => dErrors.push(String(e)));

    await dPage.goto(`${BASE_URL}/`, { waitUntil: "networkidle" });
    // Dismiss welcome gate as guest if visible
    const guestBtn = dPage.locator(
      "#gateGuestBtn, button:has-text('Skip & Explore')",
    );
    if (await guestBtn.count()) {
      await guestBtn.first().click();
      await dPage.waitForTimeout(300);
    }

    // Navigate to Kundali tab
    await dPage
      .locator("button[data-wtab='kundali'], .nav-rail-btn:has-text('Kundali')")
      .first()
      .click();
    await dPage.waitForTimeout(300);

    // Cast synthetic test chart (neutral test profile)
    await dPage.fill("#wkInName", "Ananya");
    await dPage.fill("#wkInCity", "Delhi");
    await dPage.fill("#wkInDate", "1988-05-15");
    await dPage.fill("#wkInTime", "09:30");
    await dPage.locator("#wkInlineForm button[type='submit']").click();
    await dPage.waitForSelector("#wkYogaList .gk-yoga-card", {
      timeout: 10000,
    });
    await dPage.waitForTimeout(400);

    // Verify default collapsed anti-clutter state
    const openYogasInit = await dPage
      .locator("#wkYogaList .gk-yoga-card.is-open")
      .count();
    assert.equal(
      openYogasInit,
      0,
      "Desktop: all yoga cards must start collapsed",
    );
    const guideExpandedInit = await dPage
      .locator("#wkChartGuide .gk-guide-toggle")
      .getAttribute("aria-expanded");
    assert.equal(
      guideExpandedInit,
      "false",
      "Desktop: Chart Reading Guide must start collapsed",
    );

    // Verify D1 SAV pill exists, and disappears on D9
    assert.ok(
      (await dPage.locator("#wkHousePanel button:has-text('SAV ')").count()) >=
        1,
      "Desktop: D1 House Inspector must display SAV bindus",
    );
    await dPage.selectOption("#wkVarga", "D9");
    await dPage.waitForTimeout(200);
    assert.equal(
      await dPage.locator("#wkHousePanel button:has-text('SAV ')").count(),
      0,
      "Desktop: D9 House Inspector must NOT show D1 SAV bindus",
    );
    await dPage.selectOption("#wkVarga", "D1");
    await dPage.waitForTimeout(200);

    // Verify South Indian diagonal Lagna lines exist
    await dPage.click("#wkSouth");
    await dPage.waitForTimeout(150);
    assert.ok(
      (await dPage.locator("#wkChartSvg svg line").count()) >= 2,
      "Desktop: South Indian SVG must draw diagonal Lagna corner lines",
    );
    await dPage.click("#wkNorth");
    await dPage.mouse.move(10, 10);
    await dPage.waitForTimeout(250);

    // Check overflow & axe on default clean state
    const dOverflow = await dPage.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    );
    assert.ok(dOverflow <= 1, `Desktop horizontal overflow: ${dOverflow}px`);
    await checkAxe(dPage, "Desktop Kundali default");

    if (SHOT_DIR) {
      await dPage.screenshot({
        path: path.join(SHOT_DIR, "kundali_desktop_default.png"),
        fullPage: false,
      });
    }

    // Verify single-open accordion + Chart Reading Guide + Desktop hover tooltip
    await dPage.locator("#wkYogaList .gk-yoga-trigger").first().click();
    await dPage.waitForTimeout(200);
    assert.equal(
      await dPage.locator("#wkYogaList .gk-yoga-card.is-open").count(),
      1,
      "First yoga card should open",
    );
    if ((await dPage.locator("#wkYogaList .gk-yoga-trigger").count()) >= 2) {
      await dPage.locator("#wkYogaList .gk-yoga-trigger").nth(1).click();
      await dPage.waitForTimeout(200);
      assert.equal(
        await dPage.locator("#wkYogaList .gk-yoga-card.is-open").count(),
        1,
        "Single accordion rule: only 1 open at a time",
      );
      await dPage.locator("#wkYogaList .gk-yoga-trigger").first().click();
      await dPage.waitForTimeout(200);
    }
    await dPage.locator("#wkChartGuide .gk-guide-toggle").click();
    await dPage.waitForTimeout(200);
    const savBtn = dPage
      .locator("#wkHousePanel button:has-text('SAV ')")
      .first();
    await savBtn.scrollIntoViewIfNeeded();
    await dPage.waitForTimeout(200);
    await savBtn.hover();
    await dPage
      .locator("#gkHelpHoverTooltip")
      .waitFor({ state: "visible", timeout: 4000 });
    const tipVisible = await dPage.locator("#gkHelpHoverTooltip").isVisible();
    assert.equal(
      tipVisible,
      true,
      "Desktop hover over SAV pill must display satin tooltip",
    );

    if (SHOT_DIR) {
      await dPage.screenshot({
        path: path.join(SHOT_DIR, "kundali_desktop_expanded.png"),
        fullPage: true,
      });
    }

    assert.equal(
      dErrors.length,
      0,
      `Desktop console/page errors: ${dErrors.join(" | ")}`,
    );
    await dCtx.close();

    // ===================== 2. MOBILE (390x844) =====================
    const mCtx = await browser.newContext({
      viewport: { width: 390, height: 844 },
      hasTouch: true,
      isMobile: true,
    });
    const mPage = await mCtx.newPage();
    const mErrors = [];
    mPage.on("console", (m) => {
      if (m.type() === "error") mErrors.push(m.text());
    });
    mPage.on("pageerror", (e) => mErrors.push(String(e)));

    await mPage.goto(`${BASE_URL}/app`, { waitUntil: "networkidle" });
    // Continue as Guest on mobile welcome screen if present
    const mobGuest = mPage.locator("#btnWelcomeGuest");
    if (await mobGuest.isVisible()) {
      await mobGuest.click();
      await mPage.waitForTimeout(500);
    }

    // Open Kundali tab
    await mPage.evaluate(() => {
      if (typeof window.navigateToTab === "function") {
        window.navigateToTab("kundali");
      }
    });
    await mPage.waitForSelector("#tab-kundali:not(.hidden)", { timeout: 5000 });
    await mPage.waitForTimeout(350);

    // Open mobile Kundali form if hidden and cast synthetic test chart
    if (await mPage.locator("#mobKundaliFormWrap.hidden").count()) {
      await mPage.locator("#mobBtnToggleKundaliForm").click();
      await mPage.waitForTimeout(200);
    }
    await mPage.fill("#mobKName", "Ananya");
    await mPage.fill("#mobKDate", "1988-05-15");
    await mPage.fill("#mobKTime", "09:30");
    await mPage.fill("#mobKCity", "Delhi");
    await mPage.locator("#mobKundaliForm button[type='submit']").click();
    await mPage.waitForSelector("#yogaList .gk-yoga-card", { timeout: 10000 });
    await mPage.waitForTimeout(400);

    // Verify D1 SAV present and D9 SAV absent on Mobile
    assert.ok(
      (await mPage
        .locator("#houseDetailCard button:has-text('SAV ')")
        .count()) >= 1,
      "Mobile: D1 House Inspector must show SAV bindus",
    );
    await mPage.selectOption("#vargaPicker", "D9");
    await mPage.waitForTimeout(200);
    assert.equal(
      await mPage.locator("#houseDetailCard button:has-text('SAV ')").count(),
      0,
      "Mobile: D9 House Inspector must NOT show D1 SAV bindus",
    );
    await mPage.selectOption("#vargaPicker", "D1");
    await mPage.waitForTimeout(200);

    const mOverflow = await mPage.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    );
    assert.ok(mOverflow <= 1, `Mobile horizontal overflow: ${mOverflow}px`);
    await checkAxe(mPage, "Mobile Kundali default");

    if (SHOT_DIR) {
      await mPage.locator("#houseDetailCard").scrollIntoViewIfNeeded();
      await mPage.waitForTimeout(150);
      await mPage.screenshot({
        path: path.join(SHOT_DIR, "kundali_mobile_default.png"),
        fullPage: false,
      });
    }

    // Expand first Yoga on Mobile
    await mPage
      .locator("#yogaList .gk-yoga-trigger")
      .first()
      .scrollIntoViewIfNeeded();
    await mPage.locator("#yogaList .gk-yoga-trigger").first().click();
    await mPage.waitForTimeout(250);
    assert.equal(
      await mPage.locator("#yogaList .gk-yoga-card.is-open").count(),
      1,
      "Mobile: yoga card should open",
    );
    if (SHOT_DIR) {
      await mPage
        .locator("#yogaList .gk-yoga-card.is-open .gk-yoga-detail")
        .scrollIntoViewIfNeeded();
      await mPage.waitForTimeout(150);
      await mPage.screenshot({
        path: path.join(SHOT_DIR, "kundali_mobile_expanded.png"),
        fullPage: false,
      });
    }

    // Tap SAV pill on Mobile to open calm bottom info sheet
    await mPage
      .locator("#houseDetailCard button:has-text('SAV ')")
      .first()
      .scrollIntoViewIfNeeded();
    await mPage
      .locator("#houseDetailCard button:has-text('SAV ')")
      .first()
      .click();
    await mPage.waitForTimeout(250);
    assert.equal(
      await mPage.locator("#gkHelpInfoSheet").isVisible(),
      true,
      "Mobile tap on SAV pill must open info sheet",
    );
    if (SHOT_DIR) {
      await mPage.screenshot({
        path: path.join(SHOT_DIR, "kundali_mobile_info_sheet.png"),
        fullPage: false,
      });
    }
    await mPage.locator("#gkHelpInfoSheet .gk-help-sheet-close").click();

    assert.equal(
      mErrors.length,
      0,
      `Mobile console/page errors: ${mErrors.join(" | ")}`,
    );
    await mCtx.close();

    console.log(
      "[PASS] Kundali Clarity E2E (Desktop + Mobile, axe-core WCAG 2.2, zero errors, zero overflow)",
    );
  } finally {
    await browser.close();
  }
}

run().catch((err) => {
  console.error(err);
  process.exit(1);
});
