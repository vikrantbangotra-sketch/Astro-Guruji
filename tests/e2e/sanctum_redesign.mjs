/**
 * tests/e2e/sanctum_redesign.mjs
 *
 * End-to-end Playwright + WCAG 2.2 axe-core verification & optional 2x Retina
 * screenshot capture for Gajkesari's Cosmic Vedic Sanctum (Desktop + Mobile,
 * Midnight + Dawn Parchment, Living + Calm motion, Nano Banana medallions).
 */
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { chromium } from "playwright";

const BASE_URL =
  process.env.E2E_BASE_URL || process.env.BASE_URL || "http://127.0.0.1:8792";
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
  assert.equal(serious.length, 0, `${label}: serious/critical axe violations`);
}

async function checkBrokenImages(page, label) {
  const broken = await page.evaluate(() => {
    return Array.from(document.querySelectorAll("img"))
      .filter((img) => {
        const st = window.getComputedStyle(img);
        if (st.display === "none" || st.visibility === "hidden") return false;
        const rect = img.getBoundingClientRect();
        if (rect.width === 0 && rect.height === 0) return false;
        return !img.complete || img.naturalWidth === 0;
      })
      .map((img) => img.getAttribute("src"));
  });
  assert.equal(
    broken.length,
    0,
    `${label}: broken visible images: ${broken.join(", ")}`,
  );
}

async function shot(page, name) {
  if (!SHOT_DIR) return;
  await page.screenshot({
    path: path.join(SHOT_DIR, name),
    fullPage: false,
  });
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
      deviceScaleFactor: 2,
    });
    const dPage = await dCtx.newPage();
    const dErrors = [];
    dPage.on("console", (m) => {
      if (m.type() === "error") dErrors.push(m.text());
    });
    dPage.on("pageerror", (e) => dErrors.push(String(e)));

    await dPage.goto(`${BASE_URL}/`, { waitUntil: "domcontentloaded" });
    await dPage.waitForTimeout(800);
    await checkBrokenImages(dPage, "Desktop Gateway Midnight");
    await checkAxe(dPage, "Desktop Gateway Midnight");
    await shot(dPage, "sanctum_live_desktop_gateway.png");

    // Enter workspace as guest
    const guestBtn = dPage.locator("#btnGwSkip");
    if (await guestBtn.isVisible()) {
      await guestBtn.click();
      await dPage.waitForTimeout(500);
    }

    // Cast synthetic profile in Kundali so Today + Kundali have full live data
    await dPage.locator("button[data-wtab='kundali']").click();
    await dPage.waitForTimeout(300);
    await dPage.fill("#wkInName", "Ananya");
    await dPage.fill("#wkInCity", "Delhi");
    await dPage.fill("#wkInDate", "1988-05-15");
    await dPage.fill("#wkInTime", "09:30");
    await dPage.locator("#wkInlineForm button[type='submit']").click();
    await dPage.waitForSelector("#wkYogaList .gk-yoga-card", {
      timeout: 10000,
    });
    await dPage.waitForTimeout(450);

    // Ensure a house with planets is selected so Navagraha medallions render
    const planetHouse = await dPage.evaluate(() => {
      if (document.querySelector("#wkHousePanel .gk-graha-medallion")) {
        return true;
      }
      for (let h = 1; h <= 12; h++) {
        if (typeof window.pickWebHouse === "function") window.pickWebHouse(h);
        if (document.querySelector("#wkHousePanel .gk-graha-medallion")) {
          return true;
        }
      }
      return false;
    });
    assert.equal(
      planetHouse,
      true,
      "Desktop Kundali House Inspector must display Nano Banana Navagraha medallions",
    );
    await dPage.waitForTimeout(300);
    await checkBrokenImages(dPage, "Desktop Kundali Midnight");
    await checkAxe(dPage, "Desktop Kundali Midnight");
    await shot(dPage, "sanctum_live_desktop_kundali.png");

    // Today workspace (Midnight + Dawn Parchment)
    await dPage.locator("button[data-wtab='today']").click();
    await dPage.waitForTimeout(450);
    await checkBrokenImages(dPage, "Desktop Today Midnight");
    await checkAxe(dPage, "Desktop Today Midnight");
    await shot(dPage, "sanctum_live_desktop_today_midnight.png");

    // Switch to Dawn Parchment
    await dPage.locator("#webTopBar [data-sanctum-theme-toggle]").click();
    await dPage.mouse.move(10, 10);
    await dPage.waitForTimeout(350);
    await checkAxe(dPage, "Desktop Today Dawn Parchment");
    await shot(dPage, "sanctum_live_desktop_today_dawn.png");

    // Verify Calm Motion toggle and return to Living + Midnight
    await dPage.locator("#webTopBar [data-sanctum-motion-toggle]").click();
    const calmAttr = await dPage.evaluate(() =>
      document.documentElement.getAttribute("data-motion"),
    );
    assert.equal(calmAttr, "calm", "Motion toggle must switch to calm");
    await dPage.locator("#webTopBar [data-sanctum-motion-toggle]").click();
    await dPage.locator("#webTopBar [data-sanctum-theme-toggle]").click();
    await dPage.waitForTimeout(200);

    // Guru Ji Sanctum tab
    await dPage.locator("button[data-wtab='guruji']").click();
    await dPage.waitForTimeout(350);
    await checkBrokenImages(dPage, "Desktop Guru Ji Midnight");
    await checkAxe(dPage, "Desktop Guru Ji Midnight");
    await shot(dPage, "sanctum_live_desktop_guruji.png");

    const dOverflow = await dPage.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    );
    assert.ok(dOverflow <= 1, `Desktop horizontal overflow: ${dOverflow}px`);
    assert.equal(dErrors.length, 0, `Desktop errors: ${dErrors.join(" | ")}`);
    await dCtx.close();

    // ===================== 2. MOBILE (390x844) =====================
    const mCtx = await browser.newContext({
      viewport: { width: 390, height: 844 },
      deviceScaleFactor: 2,
      hasTouch: true,
      isMobile: true,
    });
    const mPage = await mCtx.newPage();
    const mErrors = [];
    mPage.on("console", (m) => {
      if (m.type() === "error") mErrors.push(m.text());
    });
    mPage.on("pageerror", (e) => mErrors.push(String(e)));

    await mPage.goto(`${BASE_URL}/app`, { waitUntil: "domcontentloaded" });
    await mPage.waitForTimeout(700);
    const mobGuest = mPage.locator("#btnWelcomeGuest");
    if (await mobGuest.isVisible()) {
      await mobGuest.click();
      await mPage.waitForTimeout(450);
    }

    // Cast chart on mobile
    await mPage.evaluate(() => window.navigateToTab("kundali"));
    await mPage.waitForTimeout(300);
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
    await mPage.waitForTimeout(450);

    const mobHasMed = await mPage.evaluate(() => {
      if (document.querySelector("#houseDetailCard .gk-graha-medallion")) {
        return true;
      }
      for (let h = 1; h <= 12; h++) {
        if (typeof window.pickHouse === "function") window.pickHouse(h);
        if (document.querySelector("#houseDetailCard .gk-graha-medallion")) {
          return true;
        }
      }
      return false;
    });
    assert.equal(
      mobHasMed,
      true,
      "Mobile Kundali House Inspector must show Nano Banana Navagraha medallions",
    );
    await mPage.locator("#houseDetailCard").scrollIntoViewIfNeeded();
    await mPage.waitForTimeout(350);
    await checkBrokenImages(mPage, "Mobile Kundali Midnight");
    await checkAxe(mPage, "Mobile Kundali Midnight");
    await shot(mPage, "sanctum_live_mobile_kundali.png");

    // Mobile Today view
    await mPage.evaluate(() => window.navigateToTab("today"));
    await mPage.waitForTimeout(450);
    await checkBrokenImages(mPage, "Mobile Today Midnight");
    await checkAxe(mPage, "Mobile Today Midnight");
    await shot(mPage, "sanctum_live_mobile_today.png");

    // Mobile Guru Ji view
    await mPage.evaluate(() => window.navigateToTab("guruji"));
    await mPage.waitForTimeout(350);
    await checkBrokenImages(mPage, "Mobile Guru Ji Midnight");
    await checkAxe(mPage, "Mobile Guru Ji Midnight");
    await shot(mPage, "sanctum_live_mobile_guruji.png");

    // Mobile Dawn Parchment check
    await mPage.evaluate(() => {
      window.GajkesariSanctum.applySanctumTheme("dawn");
      window.navigateToTab("today");
    });
    await mPage.waitForTimeout(350);
    await checkAxe(mPage, "Mobile Today Dawn Parchment");
    await shot(mPage, "sanctum_live_mobile_today_dawn.png");

    const mOverflow = await mPage.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    );
    assert.ok(mOverflow <= 1, `Mobile horizontal overflow: ${mOverflow}px`);
    assert.equal(mErrors.length, 0, `Mobile errors: ${mErrors.join(" | ")}`);
    await mCtx.close();

    console.log(
      "[PASS] Cosmic Vedic Sanctum E2E (Desktop + Mobile, Midnight + Dawn, WCAG 2.2 axe-core, 0 errors, 0 broken images, 0 overflow)",
    );
  } finally {
    await browser.close();
  }
}

run().catch((err) => {
  console.error(err);
  process.exit(1);
});
