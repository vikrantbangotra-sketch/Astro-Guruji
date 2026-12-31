/*
 * static/vendor/kundali_formation.js
 *
 * Once-Per-Session 3D Perspective-Tilted Golden Zodiac Astrolabe Formation Ritual.
 * Inspired by Pin 4 (6opB5KHS1):
 *   - 35-45 deg oblique 3D tilted golden celestial wheel floating over burnished gold nebula
 *     with cyan star pinpoints, blazing 16-ray solar core, rotating zodiac glyph band,
 *     and 12 radial Bhava spokes that lock planetary nodes and flatten smoothly into the chart.
 *   - Strictly gated by sessionStorage ("gajkesari_kundali_formed_v1"): plays ONCE per browser
 *     session on first entry to Kundali, never repeating on subsequent tab clicks.
 *   - Respects prefers-reduced-motion and provides an immediate 44px+ Skip button.
 */
(function (global) {
  "use strict";

  const SESSION_KEY = "gajkesari_kundali_formed_v1";
  const ZODIAC_GLYPHS = ["♈", "♉", "♊", "♋", "♌", "♍", "♎", "♏", "♐", "♑", "♒", "♓"];

  function hasSeenIntro() {
    try {
      return sessionStorage.getItem(SESSION_KEY) === "1";
    } catch (_) {
      return false;
    }
  }

  function markIntroSeen() {
    try {
      sessionStorage.setItem(SESSION_KEY, "1");
    } catch (_) {}
  }

  function prefersReducedMotion() {
    try {
      return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
    } catch (_) {
      return false;
    }
  }

  function buildAstrolabeSvg(chart) {
    const spokes = [];
    const glyphs = [];
    const ticks = [];
    for (let i = 0; i < 12; i++) {
      const ang = ((i * 30 - 90) * Math.PI) / 180;
      const x1 = (200 + 52 * Math.cos(ang)).toFixed(1);
      const y1 = (200 + 52 * Math.sin(ang)).toFixed(1);
      const x2 = (200 + 178 * Math.cos(ang)).toFixed(1);
      const y2 = (200 + 178 * Math.sin(ang)).toFixed(1);
      spokes.push(`<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="url(#kfGoldGrad)" stroke-opacity="0.58" stroke-width="1.2" />`);

      const gAng = (((i * 30 + 15) - 90) * Math.PI) / 180;
      const gx = (200 + 148 * Math.cos(gAng)).toFixed(1);
      const gy = (200 + 148 * Math.sin(gAng) + 5).toFixed(1);
      glyphs.push(`<text x="${gx}" y="${gy}" text-anchor="middle" fill="#fde68a" font-size="16" font-family="serif" opacity="0.92">${ZODIAC_GLYPHS[i]}</text>`);
    }
    for (let j = 0; j < 72; j++) {
      const ang = ((j * 5) * Math.PI) / 180;
      const r1 = j % 6 === 0 ? 170 : 174;
      const x1 = (200 + r1 * Math.cos(ang)).toFixed(1);
      const y1 = (200 + r1 * Math.sin(ang)).toFixed(1);
      const x2 = (200 + 182 * Math.cos(ang)).toFixed(1);
      const y2 = (200 + 182 * Math.sin(ang)).toFixed(1);
      ticks.push(`<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="#fbbf24" stroke-opacity="${j % 6 === 0 ? "0.7" : "0.28"}" stroke-width="${j % 6 === 0 ? "1.3" : "0.8"}" />`);
    }

    // Place actual planetary star nodes from active chart (or canonical default constellation)
    const planets = (chart && Array.isArray(chart.planets) && chart.planets.length)
      ? chart.planets.slice(0, 7)
      : [
          { body: "Sun", house: 1 },
          { body: "Moon", house: 4 },
          { body: "Jupiter", house: 7 },
          { body: "Venus", house: 10 },
          { body: "Saturn", house: 11 },
        ];

    const nodeCoords = planets.map((p, idx) => {
      const h = Number(p.house || ((idx * 2) % 12) + 1);
      const ang = (((h - 1) * 30 + 12 + idx * 4) - 90) * (Math.PI / 180);
      const r = 82 + (idx % 3) * 18;
      return {
        x: 200 + r * Math.cos(ang),
        y: 200 + r * Math.sin(ang),
        cyan: idx % 2 === 1,
      };
    });

    const constLines = nodeCoords.slice(0, -1).map((n, i) => {
      const nxt = nodeCoords[i + 1];
      return `<line x1="${n.x.toFixed(1)}" y1="${n.y.toFixed(1)}" x2="${nxt.x.toFixed(1)}" y2="${nxt.y.toFixed(1)}" stroke="#67e8f9" stroke-opacity="0.45" stroke-width="1" stroke-dasharray="3 3" />`;
    }).join("");

    const starDots = nodeCoords.map((n) => `
      <circle cx="${n.x.toFixed(1)}" cy="${n.y.toFixed(1)}" r="4.5" fill="${n.cyan ? "#67e8f9" : "#fff08a"}" />
      <circle cx="${n.x.toFixed(1)}" cy="${n.y.toFixed(1)}" r="9" fill="${n.cyan ? "#67e8f9" : "#f59e0b"}" opacity="0.22" />
    `).join("");

    // Blazing 16-ray solar core
    const rays = [];
    for (let r = 0; r < 16; r++) {
      const ang = (r * 22.5 * Math.PI) / 180;
      const len = r % 2 === 0 ? 44 : 30;
      rays.push(`<line x1="200" y1="200" x2="${(200 + len * Math.cos(ang)).toFixed(1)}" y2="${(200 + len * Math.sin(ang)).toFixed(1)}" stroke="#fff08a" stroke-opacity="${r % 2 === 0 ? "0.95" : "0.62"}" stroke-width="${r % 2 === 0 ? "2" : "1.2"}" stroke-linecap="round" />`);
    }

    return `
      <svg viewBox="0 0 400 400" class="kf-astrolabe-svg" aria-hidden="true">
        <defs>
          <radialGradient id="kfSunCore" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stop-color="#ffffff" stop-opacity="1" />
            <stop offset="32%" stop-color="#fff08a" stop-opacity="0.92" />
            <stop offset="68%" stop-color="#f59e0b" stop-opacity="0.42" />
            <stop offset="100%" stop-color="#d97706" stop-opacity="0" />
          </radialGradient>
          <linearGradient id="kfGoldGrad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stop-color="#fde68a" />
            <stop offset="50%" stop-color="#f59e0b" />
            <stop offset="100%" stop-color="#b45309" />
          </linearGradient>
        </defs>
        <g class="kf-wheel-spin">
          <circle cx="200" cy="200" r="182" fill="none" stroke="url(#kfGoldGrad)" stroke-width="2" stroke-opacity="0.82" />
          <circle cx="200" cy="200" r="168" fill="none" stroke="#fbbf24" stroke-width="1" stroke-opacity="0.42" />
          <circle cx="200" cy="200" r="126" fill="none" stroke="url(#kfGoldGrad)" stroke-width="1.5" stroke-opacity="0.65" />
          <circle cx="200" cy="200" r="64" fill="none" stroke="#f59e0b" stroke-width="1.2" stroke-opacity="0.52" stroke-dasharray="4 4" />
          ${ticks.join("")}
          ${spokes.join("")}
          ${glyphs.join("")}
        </g>
        <g class="kf-constellation-lock">
          ${constLines}
          ${starDots}
        </g>
        <circle cx="200" cy="200" r="52" fill="url(#kfSunCore)" />
        <g class="kf-sun-rays">${rays.join("")}</g>
        <circle cx="200" cy="200" r="11" fill="#ffffff" />
      </svg>
    `;
  }

  let activeTimer = null;

  function maybePlayOnce(containerEl, chart, onComplete) {
    if (!containerEl) return false;
    if (hasSeenIntro() || prefersReducedMotion()) {
      markIntroSeen();
      if (typeof onComplete === "function") onComplete();
      return false;
    }
    if (containerEl.querySelector("[data-kundali-formation]")) return true;

    markIntroSeen();

    const prevPos = window.getComputedStyle(containerEl).position;
    if (prevPos === "static") containerEl.style.position = "relative";

    const overlay = document.createElement("div");
    overlay.className = "kf-formation-overlay";
    overlay.setAttribute("data-kundali-formation", "1");
    overlay.setAttribute("role", "status");
    overlay.setAttribute("aria-live", "polite");
    overlay.innerHTML = `
      <div class="kf-nebula-backdrop" aria-hidden="true"></div>
      <div class="kf-stage-3d">
        ${buildAstrolabeSvg(chart)}
      </div>
      <div class="kf-caption-bar">
        <div class="kf-status-text" data-kf-status>Casting Sidereal Ephemeris &middot; Aligning 12 Bhavas...</div>
        <button type="button" class="btn-ghost kf-skip-btn" data-kf-skip>Skip Intro</button>
      </div>
    `;
    containerEl.appendChild(overlay);

    const statusEl = overlay.querySelector("[data-kf-status]");
    const stageEl = overlay.querySelector(".kf-stage-3d");
    const skipBtn = overlay.querySelector("[data-kf-skip]");

    function finish() {
      if (activeTimer) {
        clearTimeout(activeTimer);
        activeTimer = null;
      }
      if (overlay.parentNode) {
        overlay.classList.add("is-exiting");
        setTimeout(() => {
          if (overlay.parentNode) overlay.parentNode.removeChild(overlay);
          if (typeof onComplete === "function") onComplete();
        }, 320);
      }
    }

    if (skipBtn) skipBtn.addEventListener("click", finish);

    // Phase 2: Lock planetary constellations at 1.15s
    setTimeout(() => {
      if (!overlay.parentNode) return;
      overlay.classList.add("is-locking");
      if (statusEl) statusEl.textContent = "Locking Planetary Constellations & Forming Kundali...";
    }, 1150);

    // Phase 3: Flatten 3D oblique tilt (40deg -> 0deg) smoothly into the chart at 2.05s
    setTimeout(() => {
      if (!overlay.parentNode) return;
      if (stageEl) stageEl.classList.add("is-flattening");
    }, 2050);

    // Complete & dissolve cleanly into the live North/South Indian Kundali at 2.75s
    activeTimer = setTimeout(finish, 2750);
    return true;
  }

  global.GajkesariKundaliFormation = {
    maybePlayOnce,
    hasSeenIntro,
    resetForDemo() {
      try { sessionStorage.removeItem(SESSION_KEY); } catch (_) {}
    },
  };
})(window);
