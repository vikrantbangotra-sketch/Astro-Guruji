/*
 * static/vendor/vastu_cosmic.js
 *
 * Antique Brass 3D Faceted 8-Point Vastu Compass (inspired by pin.it/6uenz42Sw)
 * + Oversized Off-Center Kalachakra Sunburst Cosmic Background (pin.it/6naUasZ9F)
 * + Pancha Bhuta (5 Element) Zone Harmony Indicator.
 *
 * Preserves existing #wvTargetArc, #wvAvoidArc, and #wvNeedleGroup IDs cleanly.
 */
(function (global) {
  "use strict";

  const ELEMENT_DAWN_INK = {
    Air: "#1e5f1e",
    Water: "#0c5478",
    Space: "#4c2a99",
    Earth: "#6e440c",
    Fire: "#9a3412",
  };

  const ZONE_ELEMENT = {
    N: { el: "Water", col: "#67d2f5", colDawn: ELEMENT_DAWN_INK.Water, note: "Flow, opportunity & clarity" },
    NNE: { el: "Water", col: "#67d2f5", colDawn: ELEMENT_DAWN_INK.Water, note: "Vitality & recovery" },
    NE: { el: "Water", col: "#67d2f5", colDawn: ELEMENT_DAWN_INK.Water, note: "Stillness, wisdom & devotion" },
    ENE: { el: "Air", col: "#9ce07a", colDawn: ELEMENT_DAWN_INK.Air, note: "Fresh joy & social warmth" },
    E: { el: "Air", col: "#9ce07a", colDawn: ELEMENT_DAWN_INK.Air, note: "Growth, networks & morning vigor" },
    ESE: { el: "Air", col: "#9ce07a", colDawn: ELEMENT_DAWN_INK.Air, note: "Discernment & calm processing" },
    SE: { el: "Fire", col: "#f59c5b", colDawn: ELEMENT_DAWN_INK.Fire, note: "Energy, nourishment & cashflow" },
    SSE: { el: "Fire", col: "#f59c5b", colDawn: ELEMENT_DAWN_INK.Fire, note: "Confidence & purposeful action" },
    S: { el: "Fire", col: "#f59c5b", colDawn: ELEMENT_DAWN_INK.Fire, note: "Rest, poise & recognition" },
    SSW: { el: "Earth", col: "#e0b36a", colDawn: ELEMENT_DAWN_INK.Earth, note: "Letting go & light grounding" },
    SW: { el: "Earth", col: "#e0b36a", colDawn: ELEMENT_DAWN_INK.Earth, note: "Stability, mastery & family anchor" },
    WSW: { el: "Space", col: "#c4b5fd", colDawn: ELEMENT_DAWN_INK.Space, note: "Study, reflection & saving" },
    W: { el: "Space", col: "#c4b5fd", colDawn: ELEMENT_DAWN_INK.Space, note: "Gains, fulfillment & harvest" },
    WNW: { el: "Space", col: "#c4b5fd", colDawn: ELEMENT_DAWN_INK.Space, note: "Release & emotional lightness" },
    NW: { el: "Air", col: "#9ce07a", colDawn: ELEMENT_DAWN_INK.Air, note: "Support, travel & collaboration" },
    NNW: { el: "Water", col: "#67d2f5", colDawn: ELEMENT_DAWN_INK.Water, note: "Attraction & warm connection" },
  };

  function buildBrassCompassInner() {
    // 8 exterior protruding bezel spikes (cardinals longer, intercardinals sleeker)
    const spikes = [];
    for (let i = 0; i < 8; i++) {
      const ang = i * 45;
      const tipR = i % 2 === 0 ? 156 : 148;
      const baseW = i % 2 === 0 ? 10 : 7;
      spikes.push(
        `<g transform="rotate(${ang} 160 160)">` +
          `<polygon points="160,${160 - tipR} ${160 - baseW},26 160,34" fill="url(#vcBrassLit)" />` +
          `<polygon points="160,${160 - tipR} ${160 + baseW},26 160,34" fill="url(#vcBrassDark)" />` +
        `</g>`
      );
    }

    // 72 degree gear/bezel ticks
    const ticks = [];
    for (let i = 0; i < 72; i++) {
      const ang = ((i * 5) * Math.PI) / 180;
      const major = i % 18 === 0;
      const mid = i % 9 === 0;
      const r1 = major ? 106 : mid ? 110 : 114;
      const r2 = 120;
      ticks.push(
        `<line x1="${(160 + r1 * Math.sin(ang)).toFixed(1)}" y1="${(160 - r1 * Math.cos(ang)).toFixed(1)}" ` +
        `x2="${(160 + r2 * Math.sin(ang)).toFixed(1)}" y2="${(160 - r2 * Math.cos(ang)).toFixed(1)}" ` +
        `stroke="${major ? "#fbf8ec" : "#c19165"}" stroke-opacity="${major ? "0.95" : mid ? "0.68" : "0.36"}" ` +
        `stroke-width="${major ? "2" : mid ? "1.3" : "0.8"}" />`
      );
    }

    // 16 subtle Vedic zone spokes
    const spokes = [];
    for (let z = 0; z < 16; z++) {
      const ang = ((z * 22.5 + 11.25) * Math.PI) / 180;
      spokes.push(
        `<line x1="${(160 + 44 * Math.sin(ang)).toFixed(1)}" y1="${(160 - 44 * Math.cos(ang)).toFixed(1)}" ` +
        `x2="${(160 + 104 * Math.sin(ang)).toFixed(1)}" y2="${(160 - 104 * Math.cos(ang)).toFixed(1)}" ` +
        `stroke="#b79374" stroke-opacity="0.22" stroke-width="0.9" stroke-dasharray="2 3" />`
      );
    }

    // 3D Sculpted Faceted 8-Pointed Brass Compass Rose Star
    const starPoints = [];
    for (let p = 0; p < 8; p++) {
      const ang = p * 45;
      const tipR = p === 0 ? 84 : p % 2 === 0 ? 74 : 49;
      const shoulder = p % 2 === 0 ? 12 : 9;
      const litFill = p === 0 ? "#fbf8ec" : "url(#vcBrassLit)";
      const darkFill = p === 0 ? "#c82328" : "url(#vcBrassDark)";
      starPoints.push(
        `<g transform="rotate(${ang} 160 160)">` +
          `<polygon points="160,${160 - tipR} ${160 - shoulder},160 160,160" fill="${litFill}" />` +
          `<polygon points="160,${160 - tipR} ${160 + shoulder},160 160,160" fill="${darkFill}" />` +
        `</g>`
      );
    }

    return `
      <defs>
        <radialGradient id="vcSlateFace" cx="46%" cy="38%" r="62%">
          <stop offset="0%" stop-color="#2f3d40" />
          <stop offset="56%" stop-color="#182424" />
          <stop offset="100%" stop-color="#0c1517" />
        </radialGradient>
        <linearGradient id="vcBrassLit" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#fbf8ec" />
          <stop offset="48%" stop-color="#d9b98b" />
          <stop offset="100%" stop-color="#9e7246" />
        </linearGradient>
        <linearGradient id="vcBrassDark" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#6f5741" />
          <stop offset="60%" stop-color="#3c3024" />
          <stop offset="100%" stop-color="#20160d" />
        </linearGradient>
        <radialGradient id="vcCenterPin" cx="38%" cy="32%" r="68%">
          <stop offset="0%" stop-color="#fbf8ec" />
          <stop offset="55%" stop-color="#c19165" />
          <stop offset="100%" stop-color="#4e3824" />
        </radialGradient>
      </defs>

      <!-- Antique brass bail hanging rings (top/bottom axis) -->
      <circle cx="160" cy="8" r="6" fill="none" stroke="url(#vcBrassLit)" stroke-width="2.2" opacity="0.72" />
      <circle cx="160" cy="312" r="6" fill="none" stroke="url(#vcBrassLit)" stroke-width="2.2" opacity="0.72" />

      <!-- 8 exterior compass spikes -->
      ${spikes.join("")}

      <!-- Knurled outer antique bronze gear bezel -->
      <circle cx="160" cy="160" r="134" fill="url(#vcBrassDark)" stroke="url(#vcBrassLit)" stroke-width="2.6" />
      <circle cx="160" cy="160" r="127" fill="none" stroke="#c19165" stroke-opacity="0.45" stroke-width="3" stroke-dasharray="3 3" />

      <!-- Dark slate-petrol stone dial plate -->
      <circle cx="160" cy="160" r="121" fill="url(#vcSlateFace)" stroke="#6f5741" stroke-width="1.4" />
      ${spokes.join("")}
      ${ticks.join("")}

      <!-- Dynamic 16-Zone / 32-Pada Target (Jade Gold) & Avoid (Crimson Terracotta) Arcs -->
      <path id="wvTargetArc" fill="none" stroke="rgba(134, 224, 148, 0.72)" stroke-width="11" stroke-linecap="round" />
      <path id="wvAvoidArc" fill="none" stroke="rgba(224, 92, 68, 0.65)" stroke-width="11" stroke-linecap="round" />

      <!-- Inner etched bronze ring -->
      <circle cx="160" cy="160" r="92" fill="none" stroke="#c19165" stroke-opacity="0.34" stroke-width="1" />

      <!-- Serif Cardinal & Intercardinal Compass Labels -->
      <text x="160" y="54" text-anchor="middle" fill="#fbf8ec" font-family="Georgia, serif" font-size="16" font-weight="700">N</text>
      <text x="269" y="165" text-anchor="middle" fill="#ebddb2" font-family="Georgia, serif" font-size="15" font-weight="700">E</text>
      <text x="160" y="276" text-anchor="middle" fill="#ebddb2" font-family="Georgia, serif" font-size="15" font-weight="700">S</text>
      <text x="51" y="165" text-anchor="middle" fill="#ebddb2" font-family="Georgia, serif" font-size="15" font-weight="700">W</text>
      <text x="234" y="88" text-anchor="middle" fill="#e5cca6" font-family="Georgia, serif" font-size="11.5" font-weight="600">NE</text>
      <text x="234" y="238" text-anchor="middle" fill="#e5cca6" font-family="Georgia, serif" font-size="11.5" font-weight="600">SE</text>
      <text x="86" y="238" text-anchor="middle" fill="#e5cca6" font-family="Georgia, serif" font-size="11.5" font-weight="600">SW</text>
      <text x="86" y="88" text-anchor="middle" fill="#e5cca6" font-family="Georgia, serif" font-size="11.5" font-weight="600">NW</text>

      <!-- Rotating 3D Faceted 8-Point Brass Compass Rose Star + Crimson North Needle -->
      <g id="wvNeedleGroup" class="vc-needle-magnetic" transform="rotate(90 160 160)">
        ${starPoints.join("")}
        <!-- Razor-thin crimson north sweep indicator -->
        <line x1="160" y1="160" x2="160" y2="56" stroke="#e03a30" stroke-width="2.2" stroke-linecap="round" />
        <circle cx="160" cy="160" r="9.5" fill="url(#vcCenterPin)" stroke="#24180c" stroke-width="1.4" />
      </g>
    `;
  }

  function buildKalachakraBgSvg() {
    const rays = [];
    for (let i = 0; i < 32; i++) {
      const ang = (i * 11.25 * Math.PI) / 180;
      const a1 = ((i * 11.25 - 3.6) * Math.PI) / 180;
      const a2 = ((i * 11.25 + 3.6) * Math.PI) / 180;
      const rIn = 230;
      const rOut = i % 2 === 0 ? 330 : 292;
      rays.push(
        `<polygon points="${(350 + rIn * Math.cos(a1)).toFixed(1)},${(350 + rIn * Math.sin(a1)).toFixed(1)} ` +
        `${(350 + rOut * Math.cos(ang)).toFixed(1)},${(350 + rOut * Math.sin(ang)).toFixed(1)} ` +
        `${(350 + rIn * Math.cos(a2)).toFixed(1)},${(350 + rIn * Math.sin(a2)).toFixed(1)}" ` +
        `fill="#856d4c" fill-opacity="${i % 2 === 0 ? "0.24" : "0.14"}" />`
      );
    }
    const dots = [];
    for (let d = 0; d < 48; d++) {
      const ang = (d * 7.5 * Math.PI) / 180;
      dots.push(`<circle cx="${(350 + 210 * Math.cos(ang)).toFixed(1)}" cy="${(350 + 210 * Math.sin(ang)).toFixed(1)}" r="2.2" fill="#c89a56" fill-opacity="0.34" />`);
    }
    return `
      <svg viewBox="0 0 700 700" class="vastu-kala-svg" aria-hidden="true">
        <g class="vastu-kala-spin-slow">
          ${rays.join("")}
          <circle cx="350" cy="350" r="230" fill="none" stroke="#c89a56" stroke-opacity="0.22" stroke-width="2" />
          <circle cx="350" cy="350" r="186" fill="none" stroke="#856d4c" stroke-opacity="0.18" stroke-width="1.4" stroke-dasharray="4 6" />
          ${dots.join("")}
        </g>
        <g class="vastu-kala-spin-rev">
          <circle cx="350" cy="350" r="152" fill="none" stroke="#b84a32" stroke-opacity="0.18" stroke-width="1.2" />
          <line x1="350" y1="60" x2="350" y2="640" stroke="#c89a56" stroke-opacity="0.10" stroke-width="1" />
          <line x1="60" y1="350" x2="640" y2="350" stroke="#c89a56" stroke-opacity="0.10" stroke-width="1" />
        </g>
      </svg>
    `;
  }

  function mountCompass(svgEl) {
    if (!svgEl || svgEl.getAttribute("data-vc-ready") === "1") return;
    svgEl.setAttribute("viewBox", "0 0 320 320");
    svgEl.setAttribute("data-vc-ready", "1");
    svgEl.classList.add("vastu-brass-compass-svg");
    svgEl.innerHTML = buildBrassCompassInner();
  }

  function mountKalachakraBg(sectionEl) {
    if (!sectionEl || sectionEl.querySelector("[data-vastu-kala-bg]")) return;
    sectionEl.classList.add("vastu-sanctuary-section");
    const layer = document.createElement("div");
    layer.className = "vastu-kalachakra-bg";
    layer.setAttribute("data-vastu-kala-bg", "1");
    layer.setAttribute("aria-hidden", "true");
    layer.innerHTML = `
      <div class="vastu-ember-wash"></div>
      <div class="vastu-bokeh-orb is-orb-1"></div>
      <div class="vastu-bokeh-orb is-orb-2"></div>
      ${buildKalachakraBgSvg()}
    `;
    sectionEl.insertBefore(layer, sectionEl.firstChild);
  }

  function getElementMeta(zoneName) {
    const k = String(zoneName || "").trim().toUpperCase();
    return ZONE_ELEMENT[k] || { el: "Space", col: "#c4b5fd", colDawn: ELEMENT_DAWN_INK.Space, note: "Balanced directional harmony" };
  }

  function applyElementPill(el, zoneName) {
    if (!el) return null;
    const meta = getElementMeta(zoneName);
    el.textContent = meta.el;
    el.setAttribute("data-element", meta.el.toLowerCase());
    el.style.setProperty("--el-ink", meta.col);
    el.style.setProperty("--el-ink-dawn", meta.colDawn);
    el.style.color = "";
    el.style.borderColor = "";
    el.title = meta.note;
    return meta;
  }

  global.GajkesariVastuCosmic = {
    mountCompass,
    mountKalachakraBg,
    getElementMeta,
    applyElementPill,
  };
})(window);
