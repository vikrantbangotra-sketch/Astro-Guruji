/*
 * static/vendor/kundali_milan.js
 *
 * Space Age Fluidic Kundali Milan (Dr. K.S. Charak Ch. XXVII 36 Guna Ashtakoota,
 * Manglik + Parihara, True Cross Chart D1/D9 Synastry, 5 Pillar Life Together
 * Qualitative Synthesis, Tiered Easy Self Guided Steps + Verified Acharya Funnel,
 * Auto World Timezones + Visible City Warnings, Cosmic Twin-Orbit Mandala,
 * 8-Koota Star Radar Web, and Bespoke Celestial Iconography).
 *
 * Shared identically by Desktop (static/website.html) and Mobile (static/index.html).
 */
(function (global) {
  "use strict";

  const WAITLIST_KEY = "gajkesari_milan_waitlist_v1";
  let uidSeq = 0;

  function escHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function loadWaitlistOptIn() {
    try {
      return localStorage.getItem(WAITLIST_KEY) === "1";
    } catch (_) {
      return false;
    }
  }

  function saveWaitlistOptIn(val) {
    try {
      localStorage.setItem(WAITLIST_KEY, val ? "1" : "0");
    } catch (_) {}
  }

  function formatScore(n) {
    const num = Number(n || 0);
    return Number.isInteger(num) ? String(num) : num.toFixed(1);
  }

  function tierColorVar(tierKey) {
    if (tierKey === "high") return "var(--fl-lime)";
    if (tierKey === "moderate") return "var(--fl-gold)";
    return "var(--fl-accent)";
  }

  function statusBadgeClass(status) {
    if (status === "strong") return "is-good";
    if (status === "caution") return "is-warn";
    return "";
  }

  function statusBarWidth(status) {
    if (status === "strong") return 88;
    if (status === "moderate") return 62;
    return 34;
  }

  function statusBarColor(status) {
    if (status === "strong") return "linear-gradient(90deg, #b2d43f 0%, var(--fl-lime) 100%)";
    if (status === "moderate") return "linear-gradient(90deg, #d89b44 0%, var(--fl-gold) 100%)";
    return "linear-gradient(90deg, #d86d31 0%, var(--fl-accent) 100%)";
  }

  /* ==================== BESPOKE COSMIC SVG ARTWORK ==================== */

  function roleCrestSvg(role) {
    if (role === "bride") {
      return `
        <svg viewBox="0 0 44 44" width="40" height="40" aria-hidden="true" class="milan-crest-svg">
          <circle cx="22" cy="22" r="19" fill="none" stroke="currentColor" stroke-opacity="0.28" stroke-dasharray="3 3" />
          <circle cx="22" cy="22" r="14" fill="currentColor" fill-opacity="0.08" stroke="currentColor" stroke-width="1.4" />
          <path d="M25.5 13.5a8.8 8.8 0 1 0 0 17a7.1 7.1 0 1 1 0-17z" fill="currentColor" />
          <circle cx="29.5" cy="15.5" r="1.8" fill="var(--fl-accent)" />
        </svg>
      `;
    }
    return `
      <svg viewBox="0 0 44 44" width="40" height="40" aria-hidden="true" class="milan-crest-svg">
        <circle cx="22" cy="22" r="19" fill="none" stroke="currentColor" stroke-opacity="0.28" stroke-dasharray="3 3" />
        <circle cx="22" cy="22" r="14" fill="currentColor" fill-opacity="0.08" stroke="currentColor" stroke-width="1.4" />
        <path d="M22 11.5L24.5 19.5L32.5 22L24.5 24.5L22 32.5L19.5 24.5L11.5 22L19.5 19.5Z" fill="currentColor" />
        <circle cx="22" cy="22" r="2.6" fill="var(--fl-bg)" />
      </svg>
    `;
  }

  function cosmicHeaderBannerSvg() {
    return `
      <svg viewBox="0 0 64 64" width="56" height="56" aria-hidden="true" class="milan-hero-emblem">
        <circle cx="32" cy="32" r="29" fill="none" stroke="var(--fl-gold)" stroke-opacity="0.28" stroke-dasharray="4 4" class="milan-spin-slow" />
        <circle cx="24" cy="32" r="14" fill="rgba(242,198,124,0.08)" stroke="var(--fl-gold)" stroke-width="1.6" />
        <circle cx="40" cy="32" r="14" fill="rgba(238,135,68,0.10)" stroke="var(--fl-accent)" stroke-width="1.6" />
        <path d="M32 21.5L34.4 29.6L42.5 32L34.4 34.4L32 42.5L29.6 34.4L21.5 32L29.6 29.6Z" fill="var(--fl-gold)" />
        <circle cx="32" cy="32" r="2.5" fill="var(--fl-bg)" />
      </svg>
    `;
  }

  function kootaIconSvg(key) {
    const map = {
      varna: `<path d="M12 3l3.2 6.8L22 12l-6.8 2.2L12 21l-3.2-6.8L2 12l6.8-2.2z" fill="none" stroke="currentColor" stroke-width="1.7"/><circle cx="12" cy="12" r="2.2" fill="currentColor"/>`,
      vashya: `<circle cx="9" cy="12" r="5.5" fill="none" stroke="currentColor" stroke-width="1.7"/><circle cx="15" cy="12" r="5.5" fill="none" stroke="var(--fl-accent)" stroke-width="1.7"/>`,
      tara: `<polygon points="12,2.5 14.9,8.7 21.5,9.5 16.6,14.1 17.9,20.8 12,17.5 6.1,20.8 7.4,14.1 2.5,9.5 9.1,8.7" fill="none" stroke="currentColor" stroke-width="1.6"/>`,
      yoni: `<path d="M12 20c-4.5-3.2-7.5-6.4-7.5-10a4.4 4.4 0 0 1 7.5-3.1A4.4 4.4 0 0 1 19.5 10c0 3.6-3 6.8-7.5 10z" fill="none" stroke="currentColor" stroke-width="1.7"/><circle cx="12" cy="11" r="1.8" fill="var(--fl-accent)"/>`,
      graha_maitri: `<circle cx="12" cy="12" r="3.2" fill="currentColor"/><ellipse cx="12" cy="12" rx="9.5" ry="4.2" transform="rotate(-28 12 12)" fill="none" stroke="currentColor" stroke-width="1.5"/><circle cx="19.5" cy="8.2" r="1.8" fill="var(--fl-accent)"/>`,
      gana: `<polygon points="12,3.2 20.5,18.2 3.5,18.2" fill="none" stroke="currentColor" stroke-width="1.7"/><circle cx="12" cy="13.2" r="2.1" fill="var(--fl-accent)"/>`,
      bhakoot: `<circle cx="12" cy="12" r="8.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="3 2.5"/><path d="M14.5 6.8a5.8 5.8 0 1 0 0 10.4a4.6 4.6 0 1 1 0-10.4z" fill="currentColor"/>`,
      nadi: `<path d="M4 15c2.5-6 5.5-6 8 0s5.5 6 8 0" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/><path d="M4 9c2.5 6 5.5 6 8 0s5.5-6 8 0" fill="none" stroke="var(--fl-accent)" stroke-width="1.8" stroke-linecap="round"/>`,
    };
    const inner = map[key] || map.tara;
    return `<svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true">${inner}</svg>`;
  }

  function pillarIconSvg(key) {
    const map = {
      emotional: `<path d="M16 26c-5.5-3.8-9.5-7.6-9.5-12a5.5 5.5 0 0 1 9.5-3.8A5.5 5.5 0 0 1 25.5 14c0 4.4-4 8.2-9.5 12z" fill="currentColor" fill-opacity="0.16" stroke="currentColor" stroke-width="1.8"/><circle cx="16" cy="15" r="2.3" fill="var(--fl-accent)"/>`,
      communication: `<circle cx="11.5" cy="16" r="6.5" fill="none" stroke="currentColor" stroke-width="1.8"/><circle cx="20.5" cy="16" r="6.5" fill="none" stroke="var(--fl-accent)" stroke-width="1.8"/><circle cx="16" cy="16" r="2" fill="currentColor"/>`,
      prosperity: `<polygon points="16,5 26,13 22.5,25.5 9.5,25.5 6,13" fill="currentColor" fill-opacity="0.12" stroke="currentColor" stroke-width="1.7"/><circle cx="16" cy="16" r="3.2" fill="var(--fl-accent)"/>`,
      vitality: `<path d="M16 5.5L19.2 12.8L26.5 16L19.2 19.2L16 26.5L12.8 19.2L5.5 16L12.8 12.8Z" fill="currentColor" fill-opacity="0.18" stroke="currentColor" stroke-width="1.7"/><circle cx="16" cy="16" r="2.4" fill="var(--fl-accent)"/>`,
      dasa_sync: `<circle cx="16" cy="16" r="10.5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-dasharray="3.5 3"/><path d="M16 9.5v6.5l4.6 2.8" fill="none" stroke="var(--fl-accent)" stroke-width="2" stroke-linecap="round"/><circle cx="16" cy="16" r="2.2" fill="currentColor"/>`,
    };
    return `<svg viewBox="0 0 32 32" width="28" height="28" aria-hidden="true">${map[key] || map.vitality}</svg>`;
  }

  function synastryMiniSvg(kind, supportive) {
    const col = supportive ? "var(--fl-lime)" : "var(--fl-accent)";
    if (kind === "lagna") {
      return `
        <svg viewBox="0 0 56 56" width="48" height="48" aria-hidden="true" class="shrink-0">
          <rect x="10" y="10" width="36" height="36" transform="rotate(45 28 28)" fill="none" stroke="var(--fl-gold)" stroke-opacity="0.45" stroke-width="1.5"/>
          <rect x="16" y="16" width="24" height="24" fill="none" stroke="${col}" stroke-width="1.7"/>
          <circle cx="28" cy="28" r="3.5" fill="${col}"/>
        </svg>
      `;
    }
    if (kind === "d9") {
      return `
        <svg viewBox="0 0 56 56" width="48" height="48" aria-hidden="true" class="shrink-0">
          <circle cx="28" cy="28" r="21" fill="none" stroke="var(--fl-gold)" stroke-opacity="0.38" stroke-dasharray="3 3"/>
          <polygon points="28,8 45,38 11,38" fill="none" stroke="var(--fl-gold)" stroke-width="1.5"/>
          <polygon points="28,48 45,18 11,18" fill="none" stroke="${col}" stroke-width="1.5"/>
          <circle cx="28" cy="28" r="3.2" fill="${col}"/>
        </svg>
      `;
    }
    return `
      <svg viewBox="0 0 56 56" width="48" height="48" aria-hidden="true" class="shrink-0">
        <ellipse cx="28" cy="28" rx="22" ry="11" transform="rotate(-24 28 28)" fill="none" stroke="var(--fl-gold)" stroke-opacity="0.45" stroke-width="1.5"/>
        <circle cx="17" cy="31" r="6.5" fill="rgba(242,198,124,0.18)" stroke="var(--fl-gold)" stroke-width="1.7"/>
        <circle cx="39" cy="25" r="6.5" fill="rgba(238,135,68,0.18)" stroke="${col}" stroke-width="1.7"/>
        <path d="M23 29 Q28 23 33 27" fill="none" stroke="${col}" stroke-width="1.8" stroke-linecap="round"/>
      </svg>
    `;
  }

  function orbitalDialSvg(idPrefix, total, pct, ringColor) {
    const r = 84;
    const circ = 2 * Math.PI * r;
    const dashOffset = circ * (1 - pct / 100);
    const ticks = [];
    for (let i = 0; i < 24; i++) {
      const ang = (i * 15 * Math.PI) / 180;
      const r1 = i % 2 === 0 ? 99 : 102;
      const r2 = 107;
      const x1 = (115 + r1 * Math.cos(ang)).toFixed(1);
      const y1 = (115 + r1 * Math.sin(ang)).toFixed(1);
      const x2 = (115 + r2 * Math.cos(ang)).toFixed(1);
      const y2 = (115 + r2 * Math.sin(ang)).toFixed(1);
      ticks.push(`<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="var(--fl-gold)" stroke-opacity="${i % 2 === 0 ? "0.55" : "0.24"}" stroke-width="${i % 2 === 0 ? "1.6" : "1"}" />`);
    }
    return `
      <svg viewBox="0 0 230 230" width="230" height="230" role="img" aria-label="Ashtakoota cosmic score ${formatScore(total)} out of 36 Gunas" class="milan-dial-svg">
        <defs>
          <radialGradient id="${idPrefix}_halo" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stop-color="${ringColor}" stop-opacity="0.22" />
            <stop offset="70%" stop-color="${ringColor}" stop-opacity="0.05" />
            <stop offset="100%" stop-color="${ringColor}" stop-opacity="0" />
          </radialGradient>
        </defs>
        <circle cx="115" cy="115" r="108" fill="url(#${idPrefix}_halo)" />
        <g class="milan-spin-slow">${ticks.join("")}</g>
        <circle cx="115" cy="115" r="95" fill="none" stroke="var(--fl-gold)" stroke-opacity="0.22" stroke-dasharray="2 6" class="milan-spin-rev" />
        <circle cx="115" cy="115" r="${r}" fill="none" stroke="var(--fl-ring-track)" stroke-width="12" />
        <circle cx="115" cy="115" r="${r}" fill="none" stroke="${ringColor}" stroke-width="12" stroke-linecap="round"
          stroke-dasharray="${circ.toFixed(1)}" stroke-dashoffset="${dashOffset.toFixed(1)}"
          transform="rotate(-90 115 115)" class="milan-progress-arc" />
        <g class="milan-orbit-planets">
          <circle cx="115" cy="18" r="4.5" fill="var(--fl-gold)" />
          <circle cx="115" cy="212" r="4" fill="var(--fl-accent)" />
        </g>
      </svg>
    `;
  }

  function kootaRadarSvg(kootas) {
    if (!Array.isArray(kootas) || kootas.length !== 8) return "";
    const cx = 195;
    const cy = 152;
    const maxR = 96;
    const rings = [0.33, 0.66, 1.0];
    const ringPolys = rings.map((frac) => {
      const pts = kootas.map((_, i) => {
        const ang = -Math.PI / 2 + (i * 2 * Math.PI) / 8;
        return `${(cx + maxR * frac * Math.cos(ang)).toFixed(1)},${(cy + maxR * frac * Math.sin(ang)).toFixed(1)}`;
      }).join(" ");
      return `<polygon points="${pts}" fill="none" stroke="var(--fl-gold)" stroke-opacity="${frac === 1 ? "0.32" : "0.16"}" stroke-width="1" />`;
    }).join("");

    const spokes = kootas.map((_, i) => {
      const ang = -Math.PI / 2 + (i * 2 * Math.PI) / 8;
      const x2 = (cx + maxR * Math.cos(ang)).toFixed(1);
      const y2 = (cy + maxR * Math.sin(ang)).toFixed(1);
      return `<line x1="${cx}" y1="${cy}" x2="${x2}" y2="${y2}" stroke="var(--fl-gold)" stroke-opacity="0.18" stroke-width="1" />`;
    }).join("");

    const dataPts = kootas.map((k, i) => {
      const ang = -Math.PI / 2 + (i * 2 * Math.PI) / 8;
      const ratio = k.max > 0 ? Math.max(0.14, Math.min(1, Number(k.score || 0) / Number(k.max))) : 0.14;
      return {
        x: cx + maxR * ratio * Math.cos(ang),
        y: cy + maxR * ratio * Math.sin(ang),
        lx: cx + (maxR + 22) * Math.cos(ang),
        ly: cy + (maxR + 22) * Math.sin(ang),
        k,
      };
    });

    const polyStr = dataPts.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
    const dots = dataPts.map((p) => {
      const col = p.k.status === "strong" ? "var(--fl-lime)" : (p.k.status === "moderate" ? "var(--fl-gold)" : "var(--fl-accent)");
      return `<circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="4.8" fill="${col}" stroke="var(--fl-bg)" stroke-width="1.5" />`;
    }).join("");

    const labels = dataPts.map((p, i) => {
      const anchor = i === 0 || i === 4 ? "middle" : (i < 4 ? "start" : "end");
      const shortName = p.k.name === "Graha Maitri" ? "Maitri" : p.k.name;
      return `<text x="${p.lx.toFixed(1)}" y="${(p.ly + 4).toFixed(1)}" text-anchor="${anchor}" fill="var(--fl-ink)" font-size="13.5" font-weight="600" font-family="var(--fl-font-ui)">${escHtml(shortName)}</text>`;
    }).join("");

    return `
      <svg viewBox="0 0 390 306" width="100%" class="milan-radar-svg" role="img" aria-label="Ashtakoota 8 Koota celestial harmony radar chart">
        ${ringPolys}
        ${spokes}
        <polygon points="${polyStr}" fill="rgba(242,198,124,0.22)" stroke="var(--fl-gold)" stroke-width="2.2" />
        ${dots}
        ${labels}
      </svg>
    `;
  }

  const INSTANCES = [];

  function mount(hostEl, opts) {
    if (!hostEl) return null;
    const cfg = opts || {};
    const idPrefix = `km_${++uidSeq}`;
    let currentRegister = cfg.register === "shastra" ? "shastra" : "saral";
    let lastResult = null;
    let waitlistOptIn = loadWaitlistOptIn();
    let waitlistOpen = false;

    const getProfiles = typeof cfg.getProfiles === "function" ? cfg.getProfiles : () => [];
    const onAskGuru = typeof cfg.onAskGuru === "function" ? cfg.onAskGuru : () => {};
    const onConsultAcharya = typeof cfg.onConsultAcharya === "function" ? cfg.onConsultAcharya : () => {};

    hostEl.innerHTML = "";
    const root = document.createElement("div");
    root.className = "milan-root space-y-6";
    root.setAttribute("data-milan-root", "1");

    root.innerHTML = `
      <!-- Header & Find a Match (Coming Soon + Opt In Waitlist) -->
      <div class="bento-card milan-hero-shell p-6 sm:p-7 space-y-5">
        <div class="flex flex-wrap items-start justify-between gap-4">
          <div class="flex items-start gap-4 min-w-0 flex-1">
            <div class="milan-emblem-well shrink-0">${cosmicHeaderBannerSvg()}</div>
            <div class="space-y-1.5 min-w-0">
              <div class="cred-eyebrow gold">Vedic Compatibility Studio</div>
              <h2 class="cred-section-title">Kundali Milan &amp; Life Together</h2>
              <p class="milan-lead muted">
                Deterministic 36 Guna Ashtakoota (Charak Ch. XXVII), Manglik with classical Parihara rules, cross chart D1/D9 Navamsa synastry, and guided solutions for every match.
              </p>
            </div>
          </div>
          <button type="button" class="fluidic-chip milan-discovery-toggle" data-milan-discovery-btn>
            <span>Find a Match / Best Match</span>
            <span class="milan-soon-pill">Coming Soon</span>
          </button>
        </div>

        <!-- Borderless Cosmic Solar Gold & Lunar Cyan Hand Union Stage -->
        <div class="milan-cosmic-stage-host" data-milan-cosmic-stage></div>

        <!-- Honest Coming Soon + Real Opt In Waitlist Drawer (Zero Fake Profiles) -->
        <div class="milan-waitlist-panel hidden" data-milan-waitlist-panel>
          <div class="flex flex-wrap items-center justify-between gap-3">
            <div class="space-y-1 min-w-0 flex-1">
              <div class="milan-card-title gold">Discovery &amp; Best Match Criteria In Progress</div>
              <p class="milan-body-sm muted">
                Opt in profile discovery and Best Match ranking are being designed with strict privacy consent and authentic Jyotisha filters. No synthetic or demo profiles are shown.
              </p>
            </div>
            <button type="button" class="btn-ghost px-5 py-2.5 shrink-0" data-milan-waitlist-toggle>
              ${waitlistOptIn ? "Opted In for Early Access" : "Opt In to Waitlist"}
            </button>
          </div>
        </div>

        <!-- Bride (Kanya) & Groom (Vara) Role Cards + One Click Swap -->
        <form class="space-y-5" data-milan-form>
          <div class="milan-partner-grid">
            <!-- Bride Card -->
            <div class="bento-well milan-partner-card p-5 space-y-4">
              <div class="flex items-center justify-between gap-3 flex-wrap">
                <div class="flex items-center gap-2.5">
                  <span class="gold">${roleCrestSvg("bride")}</span>
                  <span class="milan-role-badge">Bride &middot; Kanya</span>
                </div>
                <div class="min-w-0">
                  <label for="${idPrefix}_b_pick" class="sr-only">Load saved profile for Bride</label>
                  <select id="${idPrefix}_b_pick" class="field-input milan-pick-select" data-milan-pick="bride">
                    <option value="">Saved profile...</option>
                  </select>
                </div>
              </div>
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                <div>
                  <label for="${idPrefix}_b_name" class="milan-field-label">Bride Name</label>
                  <input id="${idPrefix}_b_name" type="text" required placeholder="e.g. Ananya" class="field-input" data-milan-field="bride_name" />
                </div>
                <div>
                  <label for="${idPrefix}_b_city" class="milan-field-label">Birth City (Auto Time Zone)</label>
                  <input id="${idPrefix}_b_city" type="text" required value="Delhi" placeholder="e.g. Delhi, Mumbai, New York" class="field-input" data-milan-field="bride_city" />
                </div>
                <div>
                  <label for="${idPrefix}_b_date" class="milan-field-label">Birth Date</label>
                  <input id="${idPrefix}_b_date" type="date" required value="1994-05-15" class="field-input" data-milan-field="bride_date" />
                </div>
                <div>
                  <label for="${idPrefix}_b_time" class="milan-field-label">Local Birth Time</label>
                  <input id="${idPrefix}_b_time" type="time" required value="09:30" class="field-input" data-milan-field="bride_time" />
                </div>
              </div>
            </div>

            <!-- Groom Card -->
            <div class="bento-well milan-partner-card p-5 space-y-4">
              <div class="flex items-center justify-between gap-3 flex-wrap">
                <div class="flex items-center gap-2.5">
                  <span class="gold">${roleCrestSvg("groom")}</span>
                  <span class="milan-role-badge">Groom &middot; Vara</span>
                </div>
                <div class="min-w-0">
                  <label for="${idPrefix}_g_pick" class="sr-only">Load saved profile for Groom</label>
                  <select id="${idPrefix}_g_pick" class="field-input milan-pick-select" data-milan-pick="groom">
                    <option value="">Saved profile...</option>
                  </select>
                </div>
              </div>
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                <div>
                  <label for="${idPrefix}_g_name" class="milan-field-label">Groom Name</label>
                  <input id="${idPrefix}_g_name" type="text" required placeholder="e.g. Rohan" class="field-input" data-milan-field="groom_name" />
                </div>
                <div>
                  <label for="${idPrefix}_g_city" class="milan-field-label">Birth City (Auto Time Zone)</label>
                  <input id="${idPrefix}_g_city" type="text" required value="Mumbai" placeholder="e.g. Mumbai, London, Houston" class="field-input" data-milan-field="groom_city" />
                </div>
                <div>
                  <label for="${idPrefix}_g_date" class="milan-field-label">Birth Date</label>
                  <input id="${idPrefix}_g_date" type="date" required value="1992-08-18" class="field-input" data-milan-field="groom_date" />
                </div>
                <div>
                  <label for="${idPrefix}_g_time" class="milan-field-label">Local Birth Time</label>
                  <input id="${idPrefix}_g_time" type="time" required value="14:15" class="field-input" data-milan-field="groom_time" />
                </div>
              </div>
            </div>
          </div>

          <div class="flex flex-wrap items-center justify-between gap-3 pt-1">
            <button type="button" class="btn-ghost px-5 py-3" data-milan-swap>
              Swap Bride &amp; Groom
            </button>
            <button type="submit" class="btn-gold px-7 py-3.5" data-milan-submit>
              Compute 36 Guna Kundali Milan
            </button>
          </div>
          <div class="hidden milan-body-sm px-4 py-3 rounded-2xl" style="background:rgba(238,135,68,0.12);border:1px solid var(--fl-hairline-warm);color:var(--fl-accent);" data-milan-error></div>
        </form>
      </div>

      <!-- Results Mount -->
      <div class="space-y-6 hidden" data-milan-results></div>
    `;

    hostEl.appendChild(root);

    const formEl = root.querySelector("[data-milan-form]");
    const errEl = root.querySelector("[data-milan-error]");
    const resultsEl = root.querySelector("[data-milan-results]");
    const submitBtn = root.querySelector("[data-milan-submit]");
    const swapBtn = root.querySelector("[data-milan-swap]");
    const discBtn = root.querySelector("[data-milan-discovery-btn]");
    const waitPanel = root.querySelector("[data-milan-waitlist-panel]");
    const waitToggle = root.querySelector("[data-milan-waitlist-toggle]");
    const stageHost = root.querySelector("[data-milan-cosmic-stage]");
    const cosmicStage =
      stageHost && global.GajkesariMilanStage
        ? global.GajkesariMilanStage.createStage(stageHost)
        : null;

    const partnerCards = root.querySelectorAll(".milan-partner-card");
    if (cosmicStage && partnerCards.length >= 2) {
      partnerCards[0].addEventListener("mouseenter", () => cosmicStage.setHover("bride"));
      partnerCards[0].addEventListener("mouseleave", () => cosmicStage.setHover(null));
      partnerCards[1].addEventListener("mouseenter", () => cosmicStage.setHover("groom"));
      partnerCards[1].addEventListener("mouseleave", () => cosmicStage.setHover(null));
    }

    function fieldEl(key) {
      return root.querySelector(`[data-milan-field="${key}"]`);
    }

    function syncWaitlistUI() {
      if (!waitToggle) return;
      waitToggle.textContent = waitlistOptIn
        ? "Opted In for Early Access"
        : "Opt In to Waitlist";
      waitToggle.classList.toggle("is-active", waitlistOptIn);
    }
    syncWaitlistUI();

    if (discBtn && waitPanel) {
      discBtn.addEventListener("click", () => {
        waitlistOpen = !waitlistOpen;
        waitPanel.classList.toggle("hidden", !waitlistOpen);
      });
    }

    if (waitToggle) {
      waitToggle.addEventListener("click", () => {
        waitlistOptIn = !waitlistOptIn;
        saveWaitlistOptIn(waitlistOptIn);
        syncWaitlistUI();
      });
    }

    function populateProfilePickers() {
      const profiles = getProfiles() || [];
      ["bride", "groom"].forEach((role) => {
        const sel = root.querySelector(`[data-milan-pick="${role}"]`);
        if (!sel) return;
        const prev = sel.value;
        sel.innerHTML = `<option value="">Saved profile...</option>`;
        profiles.forEach((p, idx) => {
          const opt = document.createElement("option");
          opt.value = String(idx);
          const rel = p.relation ? ` (${p.relation})` : "";
          opt.textContent = `${p.name || "Profile"}${rel}`;
          sel.appendChild(opt);
        });
        if (prev && sel.querySelector(`option[value="${prev}"]`)) {
          sel.value = prev;
        }
      });
    }

    ["bride", "groom"].forEach((role) => {
      const sel = root.querySelector(`[data-milan-pick="${role}"]`);
      if (!sel) return;
      sel.addEventListener("change", () => {
        const profiles = getProfiles() || [];
        const p = profiles[Number(sel.value)];
        if (!p) return;
        if (fieldEl(`${role}_name`)) fieldEl(`${role}_name`).value = p.name || "";
        if (fieldEl(`${role}_date`) && p.date) fieldEl(`${role}_date`).value = p.date;
        if (fieldEl(`${role}_time`) && p.time) fieldEl(`${role}_time`).value = p.time;
        if (fieldEl(`${role}_city`) && p.city) fieldEl(`${role}_city`).value = p.city;
      });
    });

    if (swapBtn) {
      swapBtn.addEventListener("click", () => {
        ["name", "date", "time", "city"].forEach((f) => {
          const b = fieldEl(`bride_${f}`);
          const g = fieldEl(`groom_${f}`);
          if (b && g) {
            const tmp = b.value;
            b.value = g.value;
            g.value = tmp;
          }
        });
      });
    }

    function renderResults(res) {
      if (!resultsEl || !res || res.status !== "ok") return;
      lastResult = res;
      resultsEl.classList.remove("hidden");

      const ash = res.ashtakoota || {};
      const total = Number(ash.total || 0);
      const pct = Math.max(0, Math.min(100, Number(ash.pct || 0)));
      const ringColor = tierColorVar(ash.tier_key);
      const isShastra = currentRegister === "shastra";

      const b = res.bride || {};
      const g = res.groom || {};
      const alerts = Array.isArray(res.dosha_alerts) ? res.dosha_alerts : [];
      const pillars = Array.isArray(res.life_together) ? res.life_together : [];
      const kootas = Array.isArray(ash.kootas) ? ash.kootas : [];
      const warnings = Array.isArray(res.city_warnings) ? res.city_warnings : [];
      const sol = res.solutions_plan || {};
      const easySteps = Array.isArray(sol.easy_solutions) ? sol.easy_solutions : [];
      const diffFactors = Array.isArray(sol.difficult_factors) ? sol.difficult_factors : [];
      const cross = res.cross_synastry || {};

      const cityWarnHtml = warnings.length
        ? `
          <div class="milan-city-warning" role="alert" data-milan-city-warning>
            <div class="milan-card-title">City Lookup Notice</div>
            ${warnings.map((w) => `<div class="milan-body-sm mt-1">${escHtml(w)}</div>`).join("")}
          </div>
        `
        : "";

      const alertsHtml = alerts.length
        ? `
          <div class="bento-card milan-dosha-card p-6 sm:p-7 space-y-5">
            <div class="flex flex-wrap items-center justify-between gap-4">
              <div class="space-y-1">
                <div class="cred-eyebrow" style="color:var(--fl-accent);">Traditional Dosha Alert</div>
                <h3 class="milan-section-heading">Classical Dosha &amp; Parihara Check</h3>
              </div>
              <button type="button" class="btn-gold px-6 py-3" data-milan-acharya-cta>
                Consult a Verified Acharya &rarr;
              </button>
            </div>
            <div class="space-y-3.5">
              ${alerts.map((a) => `
                <div class="milan-dosha-row ${a.severity === "cancelled" ? "is-cancelled" : "is-alert"}">
                  <div class="flex flex-wrap items-center justify-between gap-2.5">
                    <div class="milan-card-title">${escHtml(a.title)}</div>
                    <span class="muhurat-mini-badge ${a.severity === "cancelled" ? "is-good" : "is-warn"}">${escHtml(a.status_label)}</span>
                  </div>
                  <p class="milan-body muted mt-2">${escHtml(isShastra ? a.detail_shastra : a.detail_saral)}</p>
                  ${Array.isArray(a.cancellations) && a.cancellations.length ? `
                    <div class="milan-body-sm mt-2.5" style="color:var(--fl-lime);">
                      Parihara: ${a.cancellations.map(escHtml).join(" · ")}
                    </div>
                  ` : ""}
                  ${Array.isArray(a.notes) && a.notes.length ? `
                    <div class="milan-note-line milan-body-sm mt-2.5">
                      ${a.notes.map(escHtml).join(" · ")}
                    </div>
                  ` : ""}
                </div>
              `).join("")}
            </div>
            <p class="milan-body-sm muted pt-1">${escHtml(res.remedy_policy || "")}</p>
          </div>
        `
        : `
          <div class="bento-card p-6 flex flex-wrap items-center justify-between gap-4" style="border-color:rgba(200,224,80,0.38) !important;">
            <div class="space-y-1">
              <div class="cred-eyebrow" style="color:var(--fl-lime);">Traditional Dosha Check</div>
              <div class="milan-card-title">No major Nadi, Bhakoot, Gana, or active Manglik alerts detected.</div>
            </div>
            <button type="button" class="btn-ghost px-5 py-2.5" data-milan-acharya-cta>
              Optional Acharya Review
            </button>
          </div>
        `;

      const isAcharyaTier = sol.tier === "acharya_recommended";
      const solutionsHtml = `
        <div class="bento-card milan-solutions-card ${isAcharyaTier ? "is-acharya-tier" : "is-self-tier"} p-6 sm:p-7 space-y-5" data-milan-solutions-card data-solutions-tier="${escHtml(sol.tier || "self_guided")}">
          <div class="flex flex-wrap items-start justify-between gap-4">
            <div class="space-y-1.5 min-w-0 flex-1">
              <div class="cred-eyebrow ${isAcharyaTier ? "" : "gold"}" style="${isAcharyaTier ? "color:var(--fl-accent);" : ""}">
                ${isAcharyaTier ? "Guided Solutions &middot; Acharya Review Recommended" : "Guided Solutions &middot; Ready To Apply"}
              </div>
              <h3 class="milan-section-heading">${escHtml(sol.headline || "Practical Guidance & Next Steps")}</h3>
              <p class="milan-body muted">${escHtml(sol.summary || "")}</p>
            </div>
          </div>

          ${diffFactors.length ? `
            <div class="flex flex-wrap gap-2.5" aria-label="Factors recommended for Acharya review">
              ${diffFactors.map((f) => `<span class="milan-factor-chip">${escHtml(f)}</span>`).join("")}
            </div>
          ` : ""}

          ${easySteps.length ? `
            <div class="space-y-3">
              <div class="milan-sub-eyebrow gold">Practical Everyday Steps You Can Start Today</div>
              <div class="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                ${easySteps.map((s, idx) => `
                  <div class="milan-solution-item">
                    <div class="flex items-start gap-3">
                      <span class="milan-step-orb" aria-hidden="true">${String(idx + 1).padStart(2, "0")}</span>
                      <div class="min-w-0 flex-1">
                        <div class="milan-card-title">${escHtml(s.area)}</div>
                        <p class="milan-body-sm muted mt-1">${escHtml(s.action)}</p>
                      </div>
                    </div>
                  </div>
                `).join("")}
              </div>
            </div>
          ` : ""}

          <div class="flex flex-wrap items-center justify-between gap-4 pt-3 border-t" style="border-color:var(--fl-hairline);">
            <div class="milan-body-sm muted max-w-2xl">
              ${isAcharyaTier
                ? "When two people genuinely want to build a life together, a verified Acharya reviews full Navamsa (D9), Ashtakavarga strength, and custom traditional solutions without fear or guesswork."
                : "Want extra reassurance before fixing engagement or wedding dates? A verified Acharya can confirm auspicious Muhurat timings and inspect full divisional charts."}
            </div>
            <button type="button" class="${isAcharyaTier ? "btn-gold" : "btn-ghost"} px-6 py-3 shrink-0" data-milan-acharya-cta>
              ${escHtml(sol.acharya_cta_label || "Consult a Verified Acharya")} &rarr;
            </button>
          </div>
        </div>
      `;

      const pillarsHtml = pillars.map((p) => {
        const w = statusBarWidth(p.status);
        const barBg = statusBarColor(p.status);
        const bandText = p.band || "Balanced";
        return `
          <div class="bento-card milan-pillar-card p-6 space-y-3.5">
            <div class="flex flex-wrap items-center justify-between gap-3">
              <div class="flex items-center gap-3 min-w-0">
                <div class="milan-pillar-orb gold shrink-0">${pillarIconSvg(p.key)}</div>
                <h4 class="milan-card-title">${escHtml(p.title)}</h4>
              </div>
              <span class="muhurat-mini-badge ${statusBadgeClass(p.status)}">${escHtml(bandText)}</span>
            </div>
            <div class="milan-meter-track" aria-hidden="true">
              <div class="milan-meter-fill" style="width:${w}%;background:${barBg};"></div>
            </div>
            <p class="milan-body muted">${escHtml(isShastra ? p.shastra : p.saral)}</p>
          </div>
        `;
      }).join("");

      const kootasHtml = kootas.map((k, idx) => `
        <div class="gk-yoga-card milan-koota-capsule" data-koota-card="${idx}">
          <button type="button" class="gk-yoga-trigger w-full text-left px-4 py-4 flex items-center justify-between gap-3" aria-expanded="false" data-koota-toggle="${idx}">
            <div class="flex items-center gap-3 min-w-0">
              <span class="milan-koota-orb gold shrink-0">${kootaIconSvg(k.key)}</span>
              <div class="min-w-0">
                <div class="milan-card-title">${escHtml(k.name)}</div>
                <div class="milan-body-sm muted">${escHtml(k.bride_val)} &harr; ${escHtml(k.groom_val)}</div>
              </div>
            </div>
            <div class="flex items-center gap-2 shrink-0">
              <span class="muhurat-mini-badge ${statusBadgeClass(k.status)}">${formatScore(k.score)} / ${formatScore(k.max)}</span>
            </div>
          </button>
          <div class="hidden px-5 pb-5 pt-1 milan-body muted space-y-2" data-koota-body="${idx}">
            <div>${escHtml(isShastra ? k.shastra : k.saral)}</div>
            ${isShastra ? `<div class="milan-body-sm" style="color:var(--fl-gold);">Plain view: ${escHtml(k.saral)}</div>` : `<div class="milan-body-sm" style="color:var(--fl-gold);">Shastra basis: ${escHtml(k.shastra)}</div>`}
          </div>
        </div>
      `).join("");

      const bd = b.d1_d9 || {};
      const gd = g.d1_d9 || {};
      const bDasa = b.active_dasa || {};
      const gDasa = g.active_dasa || {};

      resultsEl.innerHTML = `
        ${cityWarnHtml}

        <!-- 1. Cosmic Twin-Orbit 36 Guna Resonance Hero -->
        <div class="bento-card milan-result-hero-card p-6 sm:p-7 space-y-5">
          <div class="milan-score-hero">
            <div class="milan-ring-wrap">
              ${orbitalDialSvg(idPrefix, total, pct, ringColor)}
              <div class="milan-ring-center">
                <div class="milan-ring-num" style="color:${ringColor};">${formatScore(total)}</div>
                <div class="milan-ring-sub muted uppercase tracking-wider">/ 36 Gunas</div>
              </div>
            </div>

            <div class="space-y-4 min-w-0 flex-1">
              <div class="cred-eyebrow gold">Ashtakoota Resonance &middot; ${pct}%</div>
              <h3 class="cred-section-title">${escHtml(ash.tier || "")}</h3>
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                <div class="bento-well p-4 space-y-1.5">
                  <div class="flex items-center gap-2.5">
                    <span class="gold shrink-0">${roleCrestSvg("bride")}</span>
                    <div class="milan-sub-eyebrow gold">Bride &middot; ${escHtml(b.name)}${b.tz_label ? ` &middot; ${escHtml(b.tz_label)}` : ""}</div>
                  </div>
                  <div class="milan-card-title">${escHtml(b.moon_sign)} (${escHtml(b.moon_sign_en)})</div>
                  <div class="milan-body-sm muted">${escHtml(b.nakshatra)} Pada ${b.pada} &middot; Lagna ${escHtml(b.lagna)}</div>
                </div>
                <div class="bento-well p-4 space-y-1.5">
                  <div class="flex items-center gap-2.5">
                    <span class="gold shrink-0">${roleCrestSvg("groom")}</span>
                    <div class="milan-sub-eyebrow gold">Groom &middot; ${escHtml(g.name)}${g.tz_label ? ` &middot; ${escHtml(g.tz_label)}` : ""}</div>
                  </div>
                  <div class="milan-card-title">${escHtml(g.moon_sign)} (${escHtml(g.moon_sign_en)})</div>
                  <div class="milan-body-sm muted">${escHtml(g.nakshatra)} Pada ${g.pada} &middot; Lagna ${escHtml(g.lagna)}</div>
                </div>
              </div>
              <div class="flex flex-wrap gap-3 pt-1">
                <button type="button" class="btn-gold px-6 py-3" data-milan-guru-cta>
                  Ask Guru Ji for Deep Couple Reading
                </button>
                <button type="button" class="btn-ghost px-6 py-3" data-milan-acharya-cta>
                  Consult a Verified Acharya
                </button>
              </div>
            </div>
          </div>
        </div>

        <!-- 2. Tiered Solutions & Verified Acharya Path -->
        ${solutionsHtml}

        <!-- 3. Prominent Traditional Dosha Alert -->
        ${alertsHtml}

        <!-- 4. Instant 5 Pillar Life Together Synthesis -->
        <div class="space-y-4">
          <div class="cred-eyebrow gold">How Life Together Unfolds (5 Pillars)</div>
          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            ${pillarsHtml}
          </div>
        </div>

        <!-- 5. Cosmic 8-Koota Star Radar + Expandable Fluid Stadium Capsules -->
        <div class="space-y-4">
          <div class="cred-eyebrow gold">Ashtakoota 8 Koota Celestial Map</div>
          <div class="milan-koota-showcase">
            <div class="bento-card milan-radar-card p-5 flex flex-col items-center justify-center text-center space-y-2">
              <div class="milan-sub-eyebrow gold">Harmonic Star Signature</div>
              ${kootaRadarSvg(kootas)}
              <div class="milan-body-sm muted">Outer vertices represent full alignment across each Koota.</div>
            </div>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3.5 content-start">
              ${kootasHtml}
            </div>
          </div>
        </div>

        <!-- 6. Cross Chart D1 & D9 Navamsa Partnership Comparison -->
        <div class="bento-card p-6 sm:p-7 space-y-5">
          <div class="cred-eyebrow gold">Cross Chart D1 &amp; D9 (Navamsa) Synastry</div>
          <div class="milan-synastry-strip grid grid-cols-1 md:grid-cols-3 gap-4">
            <div class="bento-well p-4 flex items-start gap-3.5">
              ${synastryMiniSvg("lagna", cross.lagna_supportive)}
              <div class="space-y-1 min-w-0">
                <div class="milan-card-title gold">Ascendant Axis (${escHtml(cross.lagna_axis || "")})</div>
                <div class="milan-body-sm muted">${escHtml(cross.lagna_note || "")}</div>
              </div>
            </div>
            <div class="bento-well p-4 flex items-start gap-3.5">
              ${synastryMiniSvg("d9", cross.d9_axis_supportive)}
              <div class="space-y-1 min-w-0">
                <div class="milan-card-title gold">Navamsa (D9) Alignment</div>
                <div class="milan-body-sm muted">${escHtml(cross.d9_note || "")}</div>
              </div>
            </div>
            <div class="bento-well p-4 flex items-start gap-3.5">
              ${synastryMiniSvg("vm", cross.venus_mars_harmonious)}
              <div class="space-y-1 min-w-0">
                <div class="milan-card-title gold">Cross Venus &amp; Mars</div>
                <div class="milan-body-sm muted">${escHtml(cross.venus_mars_note || "")}</div>
              </div>
            </div>
          </div>

          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div class="bento-well p-5 space-y-2">
              <div class="milan-card-title gold">${escHtml(b.name)} (Bride)</div>
              <div class="milan-body">D1 7th House: ${escHtml(bd.seventh_sign)} (Lord ${escHtml(bd.seventh_lord)}, ${escHtml(bd.seventh_lord_dignity)})</div>
              <div class="milan-body-sm muted">Venus: ${escHtml(bd.venus_sign)} (${escHtml(bd.venus_dignity)}) &middot; Jupiter: ${escHtml(bd.jupiter_sign)}</div>
              <div class="milan-body-sm muted">D9 Navamsa: Lagna ${escHtml(bd.d9_lagna)} &middot; D9 7th Lord ${escHtml(bd.d9_seventh_lord || "")} (${escHtml(bd.d9_seventh_lord_dignity || "")})</div>
              <div class="milan-body-sm muted">Active Dasa: ${escHtml(bDasa.mahadasa || "")} MD${bDasa.mahadasa_end ? ` until ${escHtml(bDasa.mahadasa_end)}` : ""} &middot; ${escHtml(bDasa.antardasa || "")} AD</div>
            </div>
            <div class="bento-well p-5 space-y-2">
              <div class="milan-card-title gold">${escHtml(g.name)} (Groom)</div>
              <div class="milan-body">D1 7th House: ${escHtml(gd.seventh_sign)} (Lord ${escHtml(gd.seventh_lord)}, ${escHtml(gd.seventh_lord_dignity)})</div>
              <div class="milan-body-sm muted">Venus: ${escHtml(gd.venus_sign)} (${escHtml(gd.venus_dignity)}) &middot; Jupiter: ${escHtml(gd.jupiter_sign)}</div>
              <div class="milan-body-sm muted">D9 Navamsa: Lagna ${escHtml(gd.d9_lagna)} &middot; D9 7th Lord ${escHtml(gd.d9_seventh_lord || "")} (${escHtml(gd.d9_seventh_lord_dignity || "")})</div>
              <div class="milan-body-sm muted">Active Dasa: ${escHtml(gDasa.mahadasa || "")} MD${gDasa.mahadasa_end ? ` until ${escHtml(gDasa.mahadasa_end)}` : ""} &middot; ${escHtml(gDasa.antardasa || "")} AD</div>
            </div>
          </div>
          <div class="milan-body-sm muted space-y-1.5 pt-1">
            <div>Classical Source: ${escHtml(ash.source_text || "Dr. K.S. Charak, Elements of Vedic Astrology (Ch. XXVII)")}</div>
            <div>${escHtml(res.disclaimer || "")}</div>
          </div>
        </div>
      `;

      resultsEl.querySelectorAll("[data-koota-toggle]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const idx = btn.getAttribute("data-koota-toggle");
          const body = resultsEl.querySelector(`[data-koota-body="${idx}"]`);
          const card = resultsEl.querySelector(`[data-koota-card="${idx}"]`);
          if (!body) return;
          const opening = body.classList.contains("hidden");
          body.classList.toggle("hidden", !opening);
          btn.setAttribute("aria-expanded", opening ? "true" : "false");
          if (card) card.classList.toggle("is-open", opening);
        });
      });

      const guruBtn = resultsEl.querySelector("[data-milan-guru-cta]");
      if (guruBtn) {
        guruBtn.addEventListener("click", () => {
          const prompt =
            `Give a balanced couple compatibility reading for ${b.name} (Bride, ${b.moon_sign} / ${b.nakshatra}) and ` +
            `${g.name} (Groom, ${g.moon_sign} / ${g.nakshatra}): Ashtakoota ${formatScore(total)}/36 (${ash.tier}). ` +
            (alerts.length
              ? `Dosha notes: ${alerts.map((a) => `${a.title} (${a.status_label})`).join(", ")}. `
              : "No major Dosha alerts. ") +
            `Explain how their daily life, communication, and current Dasa (${bDasa.mahadasa} vs ${gDasa.mahadasa}) work together.`;
          onAskGuru(prompt, res);
        });
      }

      resultsEl.querySelectorAll("[data-milan-acharya-cta]").forEach((btn) => {
        btn.addEventListener("click", () => {
          onConsultAcharya(res.acharya_prefill || "", res);
        });
      });
    }

    if (formEl) {
      formEl.addEventListener("submit", async (e) => {
        e.preventDefault();
        if (errEl) errEl.classList.add("hidden");
        // Omit hardcoded tz so the backend resolves each partner's exact historical/DST city time zone automatically!
        const payload = {
          bride: {
            name: (fieldEl("bride_name")?.value || "Bride").trim(),
            date: fieldEl("bride_date")?.value || "",
            time: fieldEl("bride_time")?.value || "",
            city: (fieldEl("bride_city")?.value || "Delhi").trim(),
          },
          groom: {
            name: (fieldEl("groom_name")?.value || "Groom").trim(),
            date: fieldEl("groom_date")?.value || "",
            time: fieldEl("groom_time")?.value || "",
            city: (fieldEl("groom_city")?.value || "Delhi").trim(),
          },
        };
        if (submitBtn) {
          submitBtn.disabled = true;
          submitBtn.textContent = "Computing 36 Gunas...";
        }
        try {
          const resp = await fetch("/api/matchmaking", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
          });
          const data = await resp.json();
          if (!resp.ok || data.error) {
            throw new Error(data.error || "Unable to compute Kundali Milan.");
          }
          if (cosmicStage && data.ashtakoota) {
            cosmicStage.triggerUnion(Number(data.ashtakoota.total || 18) / 36);
          }
          renderResults(data);
        } catch (err) {
          if (errEl) {
            errEl.textContent = err && err.message ? err.message : "Could not compute match.";
            errEl.classList.remove("hidden");
          }
        } finally {
          if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.textContent = "Compute 36 Guna Kundali Milan";
          }
        }
      });
    }

    populateProfilePickers();

    const ctrl = {
      setRegister(reg) {
        currentRegister = reg === "shastra" ? "shastra" : "saral";
        if (lastResult) renderResults(lastResult);
      },
      refreshProfiles: populateProfilePickers,
      getLastResult: () => lastResult,
    };
    INSTANCES.push(ctrl);
    return ctrl;
  }

  function setRegisterAll(reg) {
    INSTANCES.forEach((inst) => inst.setRegister(reg));
  }

  function refreshProfilesAll() {
    INSTANCES.forEach((inst) => inst.refreshProfiles());
  }

  global.GajkesariMilan = {
    mount,
    setRegisterAll,
    refreshProfilesAll,
  };
})(window);
