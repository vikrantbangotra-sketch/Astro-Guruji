/**
 * static/vendor/muhurat_elastic_clock.js
 *
 * Signature Space-Age Muhurat Timeline Component for Gajkesari (Post-Critic Remediated):
 *  - Idle State (pin.it/5w2eqyHxY): Constantly rotating borderless 3D hollow stardust
 *    sphere with transparent breathing equator and CTA pill cleanly below the rim.
 *  - Expanded State (pin.it/296Z4fZk5): True GSAP Flip morph (shared data-flip-id
 *    time/label handoff + DrawSVGPlugin spine/arc reveal + hidden-orb pause) into a
 *    zero-thrash Elastic Vertical Time Scrubber (pre-built SVG ticks, rAF pointer
 *    coalescing, velocity-coupled Gaussian bulge, GPU translate3d knob/glow/readout)
 *    paired with a visible, userSpaceOnUse-gradient 24-hour celestial clock dial.
 */
(function (global) {
  "use strict";

  const DEFAULT_TIMELINE = [
    { start: 0, end: 5.5, score: 34, tone: "neutral", label: "Quiet Rest Hours", hora: "Saturn" },
    { start: 5.5, end: 7.2, score: 78, tone: "auspicious", label: "Brahma Muhurta", hora: "Jupiter" },
    { start: 7.2, end: 9.5, score: 82, tone: "auspicious", label: "Amrit · Morning Flow", hora: "Sun" },
    { start: 9.5, end: 11.9, score: 66, tone: "neutral", label: "Shubha · Steady Work", hora: "Mercury" },
    { start: 11.9, end: 12.8, score: 94, tone: "auspicious", label: "Abhijit Muhurta", hora: "Jupiter" },
    { start: 12.8, end: 14.3, score: 22, tone: "avoid", label: "Rahu Kaal · Avoid Starts", hora: "Saturn" },
    { start: 14.3, end: 17.5, score: 74, tone: "auspicious", label: "Labha · Productive Window", hora: "Venus" },
    { start: 17.5, end: 20.5, score: 62, tone: "neutral", label: "Sandhya · Calm Reflection", hora: "Moon" },
    { start: 20.5, end: 24.0, score: 36, tone: "neutral", label: "Night Rest Hours", hora: "Mars" },
  ];

  let uidSeq = 0;

  function isDawn() {
    return document.documentElement.getAttribute("data-sanctum-theme") === "dawn";
  }

  function isCalm() {
    if (document.documentElement.getAttribute("data-motion") === "calm") return true;
    return Boolean(
      global.matchMedia &&
        global.matchMedia("(prefers-reduced-motion: reduce)").matches,
    );
  }

  function slotForHour(timeline, hr) {
    const h = ((hr % 24) + 24) % 24;
    for (const seg of timeline) {
      if (h >= seg.start && h < seg.end) return seg;
    }
    return timeline[timeline.length - 1];
  }

  function toneColors(tone, dawn) {
    if (dawn) {
      if (tone === "auspicious") {
        return {
          hex: "#2B6B2E",
          handEnd: "#1F5022",
          glow: "rgba(43, 107, 46, 0.24)",
          badge: "Auspicious",
        };
      }
      if (tone === "avoid") {
        return {
          hex: "#B54114",
          handEnd: "#8F2F0B",
          glow: "rgba(181, 65, 20, 0.24)",
          badge: "Rahu / Caution",
        };
      }
      return {
        hex: "#8A560E",
        handEnd: "#683F07",
        glow: "rgba(138, 86, 14, 0.22)",
        badge: "Neutral",
      };
    }
    if (tone === "auspicious") {
      return {
        hex: "#C8E050",
        handEnd: "#F5F9D2",
        glow: "rgba(190, 224, 78, 0.44)",
        badge: "Auspicious",
      };
    }
    if (tone === "avoid") {
      return {
        hex: "#EE8744",
        handEnd: "#FFD4AD",
        glow: "rgba(238, 135, 68, 0.44)",
        badge: "Rahu / Caution",
      };
    }
    return {
      hex: "#F0CF68",
      handEnd: "#FFF5D6",
      glow: "rgba(240, 207, 104, 0.40)",
      badge: "Neutral",
    };
  }

  function formatHour(hr) {
    const totalMin = Math.round((((hr % 24) + 24) % 24) * 60) % 1440;
    const h = Math.floor(totalMin / 60);
    const m = totalMin % 60;
    return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
  }

  function mount(hostEl, opts) {
    if (!hostEl) return { expand() {}, collapse() {}, setHour() {}, destroy() {} };
    const timeline = (opts && opts.timeline) || DEFAULT_TIMELINE;
    let currentHour =
      opts && typeof opts.initialHour === "number" ? opts.initialHour : 12.25;
    let expanded = Boolean(opts && opts.startExpanded);
    let orbCtrl = null;
    const instanceId = ++uidSeq;
    const gradId = `mDialHandGrad_${instanceId}`;
    const glowFilterId = `mDialHandGlow_${instanceId}`;

    hostEl.innerHTML = "";
    const root = document.createElement("div");
    root.className = "muhurat-morph-root";
    root.setAttribute("data-muhurat-clock-root", "1");
    root.dataset.mode = expanded ? "clock" : "orb";

    // ----- 1. AMBIENT CONSTANTLY ROTATING STARDUST SPHERE (pin.it/5w2eqyHxY) -----
    // Paired cleanly side-by-side with Live Window Highlights so zero horizontal space is wasted!
    const orbStage = document.createElement("div");
    orbStage.className = "muhurat-orb-stage";
    orbStage.innerHTML = `
      <button type="button" class="muhurat-orb-trigger" title="Open interactive 24 hour moving Muhurat clock">
        <div class="muhurat-orb-visual">
          <canvas class="muhurat-orb-canvas" width="270" height="270" aria-hidden="true"></canvas>
          <div class="muhurat-orb-center">
            <span class="muhurat-orb-eyebrow">LIVE MUHURAT</span>
            <span class="muhurat-orb-time" data-orb-time data-flip-id="muhurat-time-${instanceId}">12:15</span>
            <span class="muhurat-orb-label" data-orb-label data-flip-id="muhurat-label-${instanceId}">Abhijit Muhurta</span>
          </div>
        </div>
      </button>
      <div class="muhurat-orb-summary">
        <div class="muhurat-summary-eyebrow">CURRENT CELESTIAL WINDOW</div>
        <div class="muhurat-summary-title" data-orb-summary-title>Abhijit Muhurta &middot; Peak Clarity</div>
        <div class="muhurat-summary-meta" data-orb-summary-meta>11:54 to 12:48 &middot; Jupiter Hora &middot; Ideal for important decisions and new starts.</div>
        <div class="muhurat-summary-pills">
          <span class="muhurat-mini-badge is-good">Brahma 05:30</span>
          <span class="muhurat-mini-badge is-warn">Rahu Kaal 12:48</span>
          <span class="muhurat-mini-badge is-good">Labha 14:18</span>
        </div>
        <div>
          <button type="button" class="muhurat-orb-cta" data-orb-open-btn>Open 24h Elastic Moving Clock &rarr;</button>
        </div>
      </div>
    `;

    // ----- 2. EXPANDED ELASTIC VERTICAL SCRUBBER + MOVING CLOCK (pin.it/296Z4fZk5) -----
    // Dial SVG uses 264x264 viewBox (center 132,132) so 00/06/12/18 labels at r=118 have 14px margin.
    // Hand uses gradientUnits="userSpaceOnUse" so strictly vertical lines render crisply in Chromium!
    const clockStage = document.createElement("div");
    clockStage.className = "muhurat-clock-stage";
    clockStage.innerHTML = `
      <div class="muhurat-clock-topbar">
        <div class="muhurat-preset-row">
          <button type="button" class="fluidic-chip" data-preset="6.25">Brahma</button>
          <button type="button" class="fluidic-chip" data-preset="12.25">Abhijit</button>
          <button type="button" class="fluidic-chip" data-preset="13.4">Rahu Kaal</button>
          <button type="button" class="fluidic-chip" data-preset="16.0">Labha</button>
        </div>
        <button type="button" class="fluidic-chip muhurat-collapse-btn" title="Return to ambient stardust sphere">Orb View</button>
      </div>

      <div class="muhurat-elastic-grid">
        <!-- Left: Elastic Bowed Liquid Spine Scrubber (pin.it/296Z4fZk5) -->
        <div class="muhurat-scrubber-wrap" tabindex="0" role="slider" aria-label="Scrub 24 hour Muhurat time" aria-valuemin="0" aria-valuemax="24" aria-valuenow="12.25">
          <div class="muhurat-glow-blob" data-glow-blob aria-hidden="true"></div>
          <svg class="muhurat-spine-svg" viewBox="0 0 130 240" width="130" height="240" preserveAspectRatio="none" aria-hidden="true">
            <g data-ruler-ticks></g>
            <path data-elastic-spine fill="none" stroke="var(--fl-lime)" stroke-width="1.8" stroke-linecap="round" />
          </svg>
          <div class="muhurat-knob" data-scrubber-knob aria-hidden="true">
            <span class="muhurat-knob-arrows">&#9650;<br/>&#9660;</span>
          </div>
          <div class="muhurat-floating-readout" data-floating-readout>
            <div class="muhurat-big-time" data-big-time data-flip-id="muhurat-time-${instanceId}">12:15</div>
            <div class="muhurat-big-meta" data-big-meta data-flip-id="muhurat-label-${instanceId}">Abhijit Muhurta &middot; Jupiter Hora</div>
          </div>
        </div>

        <!-- Right: Paired Moving 24-Hour Celestial Clock Dial -->
        <div class="muhurat-dial-wrap">
          <svg class="muhurat-dial-svg" viewBox="0 0 264 264" width="216" height="216" role="img" aria-label="24 hour moving celestial Muhurat dial">
            <defs>
              <linearGradient id="${gradId}" gradientUnits="userSpaceOnUse" x1="132" y1="88" x2="132" y2="34">
                <stop offset="0%" stop-color="#C8E050" stop-opacity="0.35" data-hand-stop0 />
                <stop offset="100%" stop-color="#FFF9E6" stop-opacity="1" data-hand-stop1 />
              </linearGradient>
              <filter id="${glowFilterId}" x="-40%" y="-40%" width="180%" height="180%">
                <feGaussianBlur stdDeviation="2.4" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
            </defs>
            <circle cx="132" cy="132" r="102" fill="none" stroke="var(--fl-ring-track)" stroke-width="1" />
            <circle cx="132" cy="132" r="88" fill="none" stroke="var(--fl-ring-track)" stroke-width="11" />
            <circle cx="132" cy="132" r="52" fill="none" stroke="var(--fl-ring-track)" stroke-width="0.9" stroke-dasharray="2 5" />
            <g data-dial-arcs></g>
            <g data-dial-ticks></g>
            <g data-dial-hand filter="url(#${glowFilterId})">
              <!-- Outer luminous needle shaft spans r=48..95 so center readout is never obstructed -->
              <line x1="132" y1="86" x2="132" y2="37" stroke="url(#${gradId})" stroke-width="2.6" stroke-linecap="round" data-hand-shaft />
              <!-- Subtle counter-balance marker on opposite inner edge -->
              <circle cx="132" cy="86" r="2.2" fill="#C8E050" opacity="0.85" data-hand-base />
              <!-- Luminous orbital beacon seated right on the favorability ring -->
              <circle cx="132" cy="44" r="5.5" fill="var(--fl-bg)" stroke="#C8E050" stroke-width="2.4" data-hand-orb />
              <circle cx="132" cy="44" r="2.1" fill="#FFFDF4" data-hand-core />
            </g>
            <!-- Centered live readout inside dial -->
            <text x="132" y="130" text-anchor="middle" fill="var(--fl-ink)" font-size="22" font-weight="300" letter-spacing="0.8" data-dial-time>12:15</text>
            <text x="132" y="150" text-anchor="middle" fill="#C8E050" font-size="10.5" font-weight="700" letter-spacing="1.4" data-dial-badge>AUSPICIOUS</text>
          </svg>
        </div>
      </div>
    `;

    root.appendChild(orbStage);
    root.appendChild(clockStage);
    hostEl.appendChild(root);

    const ns = "http://www.w3.org/2000/svg";
    const dialArcsG = clockStage.querySelector("[data-dial-arcs]");
    const dialTicksG = clockStage.querySelector("[data-dial-ticks]");
    const dialArcPaths = [];
    const dialTickMeta = [];

    function polar(cx, cy, r, deg) {
      const rad = ((deg - 90) * Math.PI) / 180;
      return [cx + r * Math.cos(rad), cy + r * Math.sin(rad)];
    }

    // Build static dial favorability arcs (r=88, centered at 132,132)
    timeline.forEach((seg) => {
      const a0 = (seg.start / 24) * 360;
      const a1 = (seg.end / 24) * 360;
      const [x1, y1] = polar(132, 132, 88, a0);
      const [x2, y2] = polar(132, 132, 88, a1);
      const large = a1 - a0 > 180 ? 1 : 0;
      const p = document.createElementNS(ns, "path");
      p.setAttribute(
        "d",
        `M ${x1.toFixed(1)} ${y1.toFixed(1)} A 88 88 0 ${large} 1 ${x2.toFixed(1)} ${y2.toFixed(1)}`,
      );
      p.setAttribute("fill", "none");
      p.setAttribute("stroke-width", "10");
      p.setAttribute("stroke-linecap", "butt");
      dialArcsG.appendChild(p);
      dialArcPaths.push({ el: p, tone: seg.tone });
    });

    // Build 24 dial hour ticks + unclipped cardinal 00/06/12/18 labels at r=118
    for (let h = 0; h < 24; h++) {
      const deg = (h / 24) * 360;
      const isMajor = h % 6 === 0;
      const [x1, y1] = polar(132, 132, isMajor ? 98 : 100.5, deg);
      const [x2, y2] = polar(132, 132, 106, deg);
      const ln = document.createElementNS(ns, "line");
      ln.setAttribute("x1", x1.toFixed(1));
      ln.setAttribute("y1", y1.toFixed(1));
      ln.setAttribute("x2", x2.toFixed(1));
      ln.setAttribute("y2", y2.toFixed(1));
      ln.setAttribute("stroke-width", isMajor ? "1.6" : "1");
      dialTicksG.appendChild(ln);
      let labelEl = null;
      if (isMajor) {
        const [tx, ty] = polar(132, 132, 118, deg);
        const txt = document.createElementNS(ns, "text");
        txt.setAttribute("x", tx.toFixed(1));
        txt.setAttribute("y", (ty + 3.8).toFixed(1));
        txt.setAttribute("text-anchor", "middle");
        txt.setAttribute("font-size", "11");
        txt.setAttribute("font-weight", "600");
        txt.textContent = String(h).padStart(2, "0");
        dialTicksG.appendChild(txt);
        labelEl = txt;
      }
      dialTickMeta.push({ line: ln, label: labelEl, isMajor });
    }

    function paintDialTheme() {
      const dawn = isDawn();
      dialArcPaths.forEach(({ el, tone }) => {
        const tc = toneColors(tone, dawn);
        el.setAttribute("stroke", tc.hex);
        el.setAttribute(
          "stroke-opacity",
          tone === "avoid" ? (dawn ? "0.84" : "0.78") : tone === "auspicious" ? (dawn ? "0.84" : "0.82") : dawn ? "0.42" : "0.34",
        );
      });
      dialTickMeta.forEach(({ line, label, isMajor }) => {
        line.setAttribute(
          "stroke",
          isMajor
            ? dawn
              ? "rgba(138, 86, 14, 0.85)"
              : "rgba(245, 214, 138, 0.88)"
            : dawn
              ? "rgba(43, 35, 26, 0.34)"
              : "rgba(218, 226, 244, 0.36)",
        );
        if (label) {
          label.setAttribute("fill", dawn ? "#3A3129" : "#D4DCEF");
        }
      });
    }
    paintDialTheme();

    // Mount constantly rotating 3D stardust sphere
    if (global.GajkesariWebGL && global.GajkesariWebGL.mountMuhuratStardustOrb) {
      orbCtrl = global.GajkesariWebGL.mountMuhuratStardustOrb(
        orbStage.querySelector(".muhurat-orb-canvas"),
        { tone: slotForHour(timeline, currentHour).tone },
      );
      if (expanded && orbCtrl.pause) orbCtrl.pause();
    }

    // Grab cached DOM refs
    const scrubberWrap = clockStage.querySelector(".muhurat-scrubber-wrap");
    const ticksG = clockStage.querySelector("[data-ruler-ticks]");
    const spinePath = clockStage.querySelector("[data-elastic-spine]");
    const knobEl = clockStage.querySelector("[data-scrubber-knob]");
    const glowBlob = clockStage.querySelector("[data-glow-blob]");
    const readoutEl = clockStage.querySelector("[data-floating-readout]");
    const bigTimeEl = clockStage.querySelector("[data-big-time]");
    const bigMetaEl = clockStage.querySelector("[data-big-meta]");
    const dialHand = clockStage.querySelector("[data-dial-hand]");
    const handStop0 = clockStage.querySelector("[data-hand-stop0]");
    const handStop1 = clockStage.querySelector("[data-hand-stop1]");
    const handBase = clockStage.querySelector("[data-hand-base]");
    const handOrb = clockStage.querySelector("[data-hand-orb]");
    const handCore = clockStage.querySelector("[data-hand-core]");
    const dialTimeEl = clockStage.querySelector("[data-dial-time]");
    const dialBadge = clockStage.querySelector("[data-dial-badge]");
    const orbTimeEl = orbStage.querySelector("[data-orb-time]");
    const orbLabelEl = orbStage.querySelector("[data-orb-label]");
    const orbSumTitle = orbStage.querySelector("[data-orb-summary-title]");
    const orbSumMeta = orbStage.querySelector("[data-orb-summary-meta]");
    const presetBtns = Array.from(clockStage.querySelectorAll("[data-preset]"));

    const H = 240;
    const PAD_Y = 18;
    const SPINE_X = 88; // Base spine X; apex at 88 - 28 = 60 -> 4px clearance to knob left rim (64)!

    // Pre-build 25 ruler tick SVG nodes ONCE (ZERO innerHTML thrashing during drag!)
    const rulerNodes = [];
    for (let i = 0; i <= 24; i++) {
      const ty = PAD_Y + (i / 24) * (H - PAD_Y * 2);
      const isMajor = i % 4 === 0;
      const ln = document.createElementNS(ns, "line");
      ln.setAttribute("x1", isMajor ? "36" : "42");
      ln.setAttribute("y1", ty.toFixed(1));
      ln.setAttribute("x2", "52");
      ln.setAttribute("y2", ty.toFixed(1));
      ln.setAttribute("stroke-width", isMajor ? "1.6" : "1.1");
      ticksG.appendChild(ln);
      let txt = null;
      if (isMajor) {
        txt = document.createElementNS(ns, "text");
        txt.setAttribute("x", "28");
        txt.setAttribute("y", (ty + 3.8).toFixed(1));
        txt.setAttribute("text-anchor", "end");
        txt.setAttribute("font-size", "11");
        txt.setAttribute("font-weight", "600");
        txt.textContent = String(i).padStart(2, "0");
        ticksG.appendChild(txt);
      }
      rulerNodes.push({ y: ty, isMajor, line: ln, text: txt });
    }

    // Create gsap.quickTo for smooth non-conflicting dial hand rotation
    let dialRotateTo = null;
    if (global.gsap) {
      global.gsap.set(dialHand, { svgOrigin: "132 132", rotation: (currentHour / 24) * 360 });
      dialRotateTo = global.gsap.quickTo(dialHand, "rotation", {
        duration: 0.24,
        ease: "power3.out",
        svgOrigin: "132 132",
      });
    }

    let extraBulge = 0;
    let relaxRaf = 0;

    function buildSpinePath(cy, bulge) {
      const sigma = 27;
      const pts = [];
      for (let y = 8; y <= H - 8; y += 3) {
        const dy = y - cy;
        const bend = bulge * Math.exp(-(dy * dy) / (2 * sigma * sigma));
        pts.push(`${(SPINE_X - bend).toFixed(1)},${y}`);
      }
      return `M ${pts.join(" L ")}`;
    }

    function renderAtHour(hr, animateDial, bulgeOverride) {
      currentHour = Math.max(0, Math.min(1439 / 60, hr));
      const dawn = isDawn();
      const frac = currentHour / 24;
      const cy = PAD_Y + frac * (H - PAD_Y * 2);
      const seg = slotForHour(timeline, currentHour);
      const col = toneColors(seg.tone, dawn);
      const bulge = typeof bulgeOverride === "number" ? bulgeOverride : 28 + extraBulge;

      // Update Gaussian concave bowed spine
      spinePath.setAttribute("d", buildSpinePath(cy, bulge));
      spinePath.setAttribute("stroke", col.hex);

      // Update pre-built ruler ticks with WCAG-AA floor opacity (>= 0.54)
      for (let i = 0; i < rulerNodes.length; i++) {
        const node = rulerNodes[i];
        const dist = Math.abs(node.y - cy);
        const prox = Math.max(0.54, 1 - dist / 140);
        if (dist < 14) {
          node.line.setAttribute("stroke", col.hex);
          node.line.setAttribute("stroke-opacity", "1");
        } else {
          node.line.setAttribute(
            "stroke",
            dawn ? "#4A3F35" : "#CBD5EC",
          );
          node.line.setAttribute("stroke-opacity", (prox * (dawn ? 0.78 : 0.76)).toFixed(2));
        }
        if (node.text) {
          if (dist < 24) {
            node.text.setAttribute("fill", dawn ? "#14192B" : "#FFFFFF");
            node.text.setAttribute("fill-opacity", "1");
          } else {
            node.text.setAttribute("fill", dawn ? "#433A31" : "#CBD4E8");
            node.text.setAttribute("fill-opacity", Math.max(0.62, prox * 0.92).toFixed(2));
          }
        }
      }

      // GPU-only translate3d positioning mapped accurately to live responsive scrubber height
      const wrapH = scrubberWrap.clientHeight || H;
      const cyPx = (cy / H) * wrapH;
      knobEl.style.transform = `translate3d(-50%, ${cyPx.toFixed(1)}px, 0) translateY(-50%)`;
      knobEl.style.borderColor = col.hex;
      glowBlob.style.transform = `translate3d(-50%, ${cyPx.toFixed(1)}px, 0) translateY(-50%)`;
      glowBlob.style.background = `radial-gradient(circle, ${col.glow} 0%, rgba(0,0,0,0) 70%)`;

      const clampedY = Math.max(34, Math.min(wrapH - 36, cyPx));
      readoutEl.style.transform = `translate3d(0, ${clampedY.toFixed(1)}px, 0) translateY(-50%)`;

      const reg = opts && opts.register === "shastra" ? "shastra" : "saral";
      const displayLabel = reg === "shastra" ? (seg.shastraLabel || seg.label) : (seg.saralLabel || seg.label);
      const displayMeta = reg === "shastra"
        ? (seg.shastraMeta || `${displayLabel} · ${seg.hora} Hora`)
        : (seg.saralMeta || `${displayLabel} · ${col.badge}`);
      const displayNote = reg === "shastra" ? seg.shastraNote : seg.saralNote;

      const formatted = formatHour(currentHour);
      bigTimeEl.textContent = formatted;
      bigTimeEl.style.color = col.hex;
      bigMetaEl.textContent = displayMeta;

      // Sync orb readout & particle tint
      orbTimeEl.textContent = formatted;
      orbLabelEl.textContent = displayLabel;
      orbLabelEl.style.color = col.hex;
      if (orbSumTitle) orbSumTitle.textContent = `${displayLabel} · ${col.badge}`;
      if (orbSumMeta) {
        orbSumMeta.textContent = displayNote
          ? `${formatHour(seg.start)} to ${formatHour(seg.end)} · ${displayNote}`
          : `${formatHour(seg.start)} to ${formatHour(seg.end)} · ${seg.hora} Hora · Click the sphere or button to scrub all 24 hours.`;
      }
      if (orbCtrl) orbCtrl.setTone(seg.tone);

      // Sync dial hand gradient colors + smooth quickTo rotation
      handStop0.setAttribute("stop-color", col.hex);
      handStop1.setAttribute("stop-color", col.handEnd);
      handBase.setAttribute("fill", col.hex);
      handOrb.setAttribute("stroke", col.hex);
      handCore.setAttribute("fill", dawn ? col.handEnd : "#FFFDF4");

      const deg = (currentHour / 24) * 360;
      if (dialRotateTo && animateDial && !isCalm()) {
        dialRotateTo(deg);
      } else if (global.gsap) {
        global.gsap.set(dialHand, { svgOrigin: "132 132", rotation: deg });
      } else {
        dialHand.setAttribute("transform", `rotate(${deg.toFixed(1)} 132 132)`);
      }

      dialTimeEl.textContent = formatted;
      dialBadge.textContent = col.badge.toUpperCase();
      dialBadge.setAttribute("fill", col.hex);
      scrubberWrap.setAttribute("aria-valuenow", currentHour.toFixed(2));

      // Highlight nearest preset pill (live query supports dynamic presets from mountFromApi)
      const activePresets = root.querySelectorAll("[data-preset]");
      activePresets.forEach((btn) => {
        const p = parseFloat(btn.getAttribute("data-preset"));
        btn.classList.toggle("is-active-chip", Math.abs(p - currentHour) < 0.45);
      });

      if (opts && typeof opts.onHourChange === "function") {
        opts.onHourChange(currentHour, seg);
      }
    }

    // rAF-coalesced pointer drag with velocity-coupled liquid membrane overshoot
    let dragging = false;
    let pendingClientY = null;
    let dragRaf = 0;
    let lastClientY = 0;

    function relaxBulge() {
      if (Math.abs(extraBulge) < 0.15) {
        extraBulge = 0;
        renderAtHour(currentHour, false, 28);
        relaxRaf = 0;
        return;
      }
      extraBulge *= 0.82;
      renderAtHour(currentHour, false, 28 + extraBulge);
      relaxRaf = requestAnimationFrame(relaxBulge);
    }

    function applyClientY(clientY) {
      const rect = scrubberWrap.getBoundingClientRect();
      const y = clientY - rect.top;
      const padPx = (PAD_Y / H) * rect.height;
      const frac = Math.max(0, Math.min(1, (y - padPx) / Math.max(1, rect.height - padPx * 2)));
      const dy = Math.abs(clientY - lastClientY);
      lastClientY = clientY;
      extraBulge = Math.min(7, dy * 0.35);
      renderAtHour(frac * 24, true);
    }

    scrubberWrap.addEventListener("pointerdown", (e) => {
      dragging = true;
      lastClientY = e.clientY;
      if (relaxRaf) {
        cancelAnimationFrame(relaxRaf);
        relaxRaf = 0;
      }
      scrubberWrap.setPointerCapture(e.pointerId);
      applyClientY(e.clientY);
    });

    scrubberWrap.addEventListener("pointermove", (e) => {
      if (!dragging) return;
      pendingClientY = e.clientY;
      if (!dragRaf) {
        dragRaf = requestAnimationFrame(() => {
          dragRaf = 0;
          if (pendingClientY !== null) {
            applyClientY(pendingClientY);
            pendingClientY = null;
          }
        });
      }
    });

    function endDrag() {
      if (!dragging) return;
      dragging = false;
      if (extraBulge > 0.15 && !isCalm()) {
        relaxRaf = requestAnimationFrame(relaxBulge);
      } else {
        extraBulge = 0;
        renderAtHour(currentHour, false, 28);
      }
    }
    scrubberWrap.addEventListener("pointerup", endDrag);
    scrubberWrap.addEventListener("pointercancel", endDrag);

    scrubberWrap.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown" || e.key === "ArrowRight") {
        e.preventDefault();
        renderAtHour(currentHour + 0.5, true);
      } else if (e.key === "ArrowUp" || e.key === "ArrowLeft") {
        e.preventDefault();
        renderAtHour(currentHour - 0.5, true);
      }
    });

    presetBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        const target = parseFloat(btn.getAttribute("data-preset"));
        if (global.gsap && !isCalm()) {
          const proxy = { h: currentHour };
          global.gsap.to(proxy, {
            h: target,
            duration: 0.62,
            ease: "elastic.out(1, 0.72)",
            onUpdate: () => renderAtHour(proxy.h, true),
          });
        } else {
          renderAtHour(target, true);
        }
      });
    });

    // True GSAP Flip morph + DrawSVGPlugin spine/arc reveal + hidden orb pause/resume
    function setExpanded(next) {
      if (expanded === next) return;
      const calm = isCalm();

      if (global.gsap && global.Flip && !calm) {
        global.gsap.registerPlugin(global.Flip);
        if (global.DrawSVGPlugin) global.gsap.registerPlugin(global.DrawSVGPlugin);

        const flipTargets = [orbTimeEl, orbLabelEl, bigTimeEl, bigMetaEl, root];
        const state = global.Flip.getState(flipTargets);

        if (next && orbCtrl && orbCtrl.setScatter) {
          orbCtrl.setScatter(1);
        }

        expanded = next;
        root.dataset.mode = expanded ? "clock" : "orb";

        if (expanded) {
          if (orbCtrl && orbCtrl.pause) orbCtrl.pause();
          renderAtHour(currentHour, false);
        } else {
          if (orbCtrl && orbCtrl.resume) orbCtrl.resume();
        }

        global.Flip.from(state, {
          targets: flipTargets,
          duration: 0.56,
          ease: "power3.inOut",
          scale: true,
          nested: true,
          prune: true,
        });

        if (expanded && global.DrawSVGPlugin) {
          global.gsap.fromTo(
            spinePath,
            { drawSVG: "50% 50%" },
            { drawSVG: "0% 100%", duration: 0.52, ease: "power2.out" },
          );
          global.gsap.fromTo(
            dialArcPaths.map((a) => a.el),
            { drawSVG: "0%" },
            { drawSVG: "100%", duration: 0.52, stagger: 0.03, ease: "power2.out" },
          );
        }
      } else {
        expanded = next;
        root.dataset.mode = expanded ? "clock" : "orb";
        if (expanded) {
          if (orbCtrl && orbCtrl.pause) orbCtrl.pause();
          renderAtHour(currentHour, false);
        } else if (orbCtrl && orbCtrl.resume) {
          orbCtrl.resume();
        }
      }
    }

    const orbTrigger = orbStage.querySelector(".muhurat-orb-trigger");
    const orbOpenBtn = orbStage.querySelector("[data-orb-open-btn]");
    if (orbTrigger) orbTrigger.addEventListener("click", () => setExpanded(true));
    if (orbOpenBtn) orbOpenBtn.addEventListener("click", () => setExpanded(true));
    clockStage
      .querySelector(".muhurat-collapse-btn")
      .addEventListener("click", () => setExpanded(false));

    // React cleanly to Dawn Parchment <-> Midnight theme toggles & viewport resizes
    const themeObs = new MutationObserver(() => {
      paintDialTheme();
      renderAtHour(currentHour, false);
    });
    themeObs.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-sanctum-theme"],
    });
    const onResize = () => {
      renderAtHour(currentHour, false);
      if (!expanded && orbCtrl) orbCtrl.refresh();
    };
    window.addEventListener("resize", onResize, { passive: true });

    renderAtHour(currentHour, false);

    return {
      expand: () => setExpanded(true),
      collapse: () => setExpanded(false),
      setHour: (h) => renderAtHour(h, true),
      refresh: () => {
        paintDialTheme();
        renderAtHour(currentHour, false);
        if (!expanded && orbCtrl) orbCtrl.refresh();
      },
      destroy: () => {
        themeObs.disconnect();
        window.removeEventListener("resize", onResize);
        if (dragRaf) cancelAnimationFrame(dragRaf);
        if (relaxRaf) cancelAnimationFrame(relaxRaf);
        if (orbCtrl) orbCtrl.destroy();
      },
    };
  }

  const REST_STORAGE_KEY = "gajkesari_rest_hours_v1";

  function loadRestPrefs() {
    try {
      const raw = JSON.parse(localStorage.getItem(REST_STORAGE_KEY) || "null");
      if (raw && typeof raw.start === "string" && typeof raw.end === "string") {
        return { start: raw.start, end: raw.end };
      }
    } catch (_) {}
    return { start: "22:00", end: "06:30" };
  }

  function saveRestPrefs(start, end) {
    try {
      localStorage.setItem(REST_STORAGE_KEY, JSON.stringify({ start, end }));
    } catch (_) {}
  }

  function hhmmToMin(str, fallback) {
    const m = String(str || "").match(/(\d{1,2}):(\d{2})/);
    if (!m) return fallback;
    return Math.max(0, Math.min(1439, parseInt(m[1], 10) * 60 + parseInt(m[2], 10)));
  }

  function isMinInRest(min, startMin, endMin) {
    if (startMin === endMin) return false;
    if (startMin > endMin) return min >= startMin || min < endMin;
    return min >= startMin && min < endMin;
  }

  function parseClockHour(str, fallback) {
    if (typeof str === "number" && Number.isFinite(str)) return str;
    const m = String(str || "").match(/(\d{1,2}):(\d{2})/);
    if (!m) return fallback;
    return Math.max(0, Math.min(1439 / 60, parseInt(m[1], 10) + parseInt(m[2], 10) / 60));
  }

  function buildTimelineFromApi(apiData, restPrefs) {
    if (!apiData || apiData.error) return null;
    const tlObj = apiData.timeline_24h && !Array.isArray(apiData.timeline_24h)
      ? apiData.timeline_24h
      : null;
    const rawSlots =
      (tlObj && Array.isArray(tlObj.slots) && tlObj.slots) ||
      (Array.isArray(apiData.timeline_24h) && apiData.timeline_24h) ||
      (Array.isArray(apiData.timeline_slots) && apiData.timeline_slots) ||
      (Array.isArray(apiData.slots) && apiData.slots) ||
      [];

    if (rawSlots.length < 4) return null;

    const rp = restPrefs || loadRestPrefs();
    const restStart = hhmmToMin(rp.start, 1320);
    const restEnd = hhmmToMin(rp.end, 390);
    const actMode = (tlObj && tlObj.activity_mode) || "daytime";
    const stepMin = rawSlots.length > 1 && typeof rawSlots[0].min === "number" && typeof rawSlots[1].min === "number"
      ? Math.max(1, rawSlots[1].min - rawSlots[0].min)
      : Math.round(1440 / rawSlots.length);

    const merged = [];
    for (let i = 0; i < rawSlots.length; i++) {
      const s = rawSlots[i] || {};
      const startMin = typeof s.min === "number"
        ? s.min
        : Math.round(parseClockHour(s.start_hour ?? s.start ?? s.time, i * (24 / rawSlots.length)) * 60);
      const endMin = Math.min(1440, startMin + stepMin);
      const f = s.flags || {};
      const isRest =
        actMode !== "always_active" &&
        !(actMode === "brahma_focus" && f.brahma) &&
        isMinInRest(startMin, restStart, restEnd);

      const rawPct = Number(s.raw_pct ?? s.score ?? s.favourability ?? 55);
      const pctRound = Math.round(rawPct);
      const verdict = String(s.verdict || s.tone || "").toLowerCase();
      const hora = s.hora || s.hora_lord || "Sun";

      let tone = "neutral";
      let flag = "normal";
      let shastraLabel = `${hora} Hora`;
      let shastraMeta = `${hora} Hora · ${pctRound}% Panchanga strength`;
      let shastraNote = `Computed ${hora} Hora window (${pctRound}% strength). Suitable for routine affairs.`;
      let saralLabel = "Balanced Everyday Window";
      let saralMeta = `Steady pace · ${pctRound}% comfort`;
      let saralNote = "Routine work, follow ups, and steady planning go smoothly here.";

      if (f.rahu) {
        tone = "avoid";
        flag = "rahu";
        shastraLabel = "Rahu Kaal";
        shastraMeta = `Rahu Kaal · ${hora} Hora · Avoid Arambha`;
        shastraNote = `Rahu Kaal (${pctRound}% strength). Classical texts advise deferring fresh auspicious commencements.`;
        saralLabel = "Caution Window (Rahu Kaal)";
        saralMeta = "Pause fresh starts · routine tasks OK";
        saralNote = "Best kept for continuing existing work rather than launching brand new commitments.";
      } else if (f.yama) {
        tone = "avoid";
        flag = "yama";
        shastraLabel = "Yamaganda Kaal";
        shastraMeta = `Yamaganda · ${hora} Hora · Caution`;
        shastraNote = `Yamaganda period (${pctRound}% strength). Avoid major new beginnings and sign offs.`;
        saralLabel = "Caution Window";
        saralMeta = "Slow down · avoid big new starts";
        saralNote = "A quieter caution pocket; finish ongoing tasks instead of starting high stakes initiatives.";
      } else if (f.vishti || verdict === "avoid") {
        tone = "avoid";
        flag = f.vishti ? "vishti" : "avoid";
        shastraLabel = f.vishti ? "Vishti / Bhadra Karana" : "Inauspicious Window";
        shastraMeta = `${shastraLabel} · ${hora} Hora · ${pctRound}%`;
        shastraNote = f.vishti
          ? `Vishti (Bhadra) Karana active (${pctRound}% strength). Classical Muhurta avoids auspicious launches.`
          : `Low composite Muhurta score (${pctRound}%) during ${hora} Hora.`;
        saralLabel = "Pause & Review Window";
        saralMeta = "Hold major launches · review instead";
        saralNote = "Use this time to review details or wrap up pending items rather than starting something new.";
      } else if (isRest) {
        tone = "neutral";
        flag = "rest";
        shastraLabel = "Rest Hours (Nisha)";
        shastraMeta = `Rest Hours · ${hora} Hora · ${pctRound}%`;
        shastraNote = `Dimmed per your saved rest schedule (${hora} Hora, ${pctRound}% computed strength).`;
        saralLabel = "Quiet Rest Hours";
        saralMeta = `Unwinding & rest · ${pctRound}%`;
        saralNote = "Your saved rest hours are dimmed for daytime decisions.";
      } else if (f.abhijit) {
        tone = "auspicious";
        flag = "abhijit";
        shastraLabel = "Abhijit Muhurta";
        shastraMeta = `Abhijit Muhurta · ${hora} Hora · ${pctRound}%`;
        shastraNote = `Midday Abhijit Muhurta (${pctRound}% strength, ${hora} Hora). Traditionally prized for decisive beginnings.`;
        saralLabel = "Peak Midday Window";
        saralMeta = `Clear & supportive · ${pctRound}%`;
        saralNote = "One of the brightest midday pockets for important calls, decisions, and fresh starts.";
      } else if (f.brahma) {
        tone = "auspicious";
        flag = "brahma";
        shastraLabel = "Brahma Muhurta";
        shastraMeta = `Brahma Muhurta · ${hora} Hora · ${pctRound}%`;
        shastraNote = `Pre dawn Brahma Muhurta (${pctRound}% strength). Sattvic window for study, meditation, and sankalpa.`;
        saralLabel = "Pre Dawn Clarity Window";
        saralMeta = `Study, focus & planning · ${pctRound}%`;
        saralNote = "Peaceful early morning clarity ideal for study, reflection, and focused creative work.";
      } else if (rawPct >= 60 || verdict.includes("auspicious") || verdict.includes("favorable")) {
        tone = "auspicious";
        flag = "auspicious";
        shastraLabel = `Shubha · ${hora} Hora`;
        shastraMeta = `${hora} Hora · ${pctRound}% Panchanga strength`;
        shastraNote = `Favorable Panchanga alignment (${pctRound}% strength) under ${hora} Hora.`;
        saralLabel = "Supportive Window";
        saralMeta = `Smooth flow · ${pctRound}% clarity`;
        saralNote = "A constructive window for meetings, agreements, travel, and steady progress.";
      } else {
        tone = "neutral";
        flag = f.gulika ? "gulika" : "normal";
        shastraLabel = f.gulika ? "Gulika Kaal" : `Madhyama · ${hora} Hora`;
        shastraMeta = `${shastraLabel} · ${pctRound}%`;
        shastraNote = f.gulika
          ? `Gulika Kaal active (${pctRound}% strength). Neutral for routine continuity.`
          : `Moderate Panchanga score (${pctRound}%) during ${hora} Hora.`;
        saralLabel = "Balanced Everyday Window";
        saralMeta = `Steady pace · ${pctRound}%`;
        saralNote = "Balanced energy suited for everyday work, follow ups, and steady execution.";
      }

      if (isRest && tone === "avoid") {
        shastraNote += " (Within your saved rest hours.)";
        saralNote += " (Within your saved rest hours.)";
      }

      const startHr = startMin / 60;
      const endHr = endMin / 60;
      const prev = merged[merged.length - 1];
      if (
        prev &&
        prev.tone === tone &&
        prev.flag === flag &&
        prev.shastraLabel === shastraLabel &&
        prev.hora === hora &&
        Math.round(prev.score) === pctRound &&
        Boolean(prev.isRest) === Boolean(isRest) &&
        Math.abs(prev.end - startHr) < 0.02
      ) {
        prev.end = endHr;
      } else {
        merged.push({
          start: startHr,
          end: endHr,
          score: pctRound,
          isRest: Boolean(isRest),
          tone,
          flag,
          label: shastraLabel,
          shastraLabel,
          shastraMeta,
          shastraNote,
          saralLabel,
          saralMeta,
          saralNote,
          hora,
        });
      }
    }
    return merged.length ? merged : null;
  }

  function mountFromApi(hostEl, apiData, opts) {
    if (!hostEl) return { expand() {}, collapse() {}, setHour() {}, destroy() {} };
    if (hostEl._gkElasticCtrl && hostEl._gkElasticCtrl.destroy) {
      hostEl._gkElasticCtrl.destroy();
    }

    const tlObj = apiData && apiData.timeline_24h && !Array.isArray(apiData.timeline_24h)
      ? apiData.timeline_24h
      : null;
    const lm = (tlObj && tlObj.landmarks) || {};
    let restPrefs = loadRestPrefs();
    const timeline = buildTimelineFromApi(apiData, restPrefs);

    // Deterministic guardrail: never substitute demo timeline when live API data is missing or errored
    if (!timeline || !timeline.length) {
      hostEl.innerHTML = "";
      const notice = document.createElement("div");
      notice.className = "muhurat-unavailable text-sm py-4";
      notice.style.color = "var(--fl-muted)";
      notice.textContent =
        apiData && apiData.error
          ? `Computed Muhurat timeline unavailable: ${apiData.error}`
          : "Computed 24 hour Muhurat timeline unavailable for this query. Please verify city and date.";
      hostEl.appendChild(notice);
      hostEl._gkElasticCtrl = { expand() {}, collapse() {}, setHour() {}, destroy() {} };
      return hostEl._gkElasticCtrl;
    }

    // Initialize at exact requested city query time (timeline_24h.now_min / 60)
    const nowHour =
      tlObj && typeof tlObj.now_min === "number"
        ? Math.max(0, Math.min(1439 / 60, tlObj.now_min / 60))
        : (apiData && apiData.right_now && apiData.right_now.start)
          ? parseClockHour(apiData.right_now.start, 12.0)
          : 12.0;

    // Align minute-precision landmark jumps with the actual computed segment boundary,
    // while preserving backend-selected next_best_min verbatim.
    function resolveLandmarkHour(flagName, lmMin) {
      const targetHr = Math.max(0, Math.min(1439 / 60, lmMin / 60));
      if (flagName === "next_best") return targetHr;
      const directSeg = slotForHour(timeline, targetHr);
      if (directSeg && directSeg.flag === flagName) return targetHr;
      const match = timeline.find((s) => s.flag === flagName);
      if (match) {
        return Math.min(match.end - 0.02, Math.max(match.start + 0.02, targetHr));
      }
      return targetHr;
    }

    const resetBtn = document.createElement("button");
    resetBtn.type = "button";
    resetBtn.className = "fluidic-chip hidden";
    resetBtn.textContent = "Reset to Now";

    const ctrl = mount(hostEl, {
      timeline,
      initialHour: nowHour,
      register: opts && opts.register === "shastra" ? "shastra" : "saral",
      startExpanded: Boolean(opts && opts.startExpanded),
      onHourChange(hr) {
        resetBtn.classList.toggle("hidden", Math.abs(hr - nowHour) < 0.08);
      },
    });

    // Build dynamic preset buttons strictly from the selected day's computed landmarks!
    const dynamicPresets = [];
    if (typeof lm.brahma_start_min === "number") {
      dynamicPresets.push({
        label: "Brahma",
        displayHour: lm.brahma_start_min / 60,
        hour: resolveLandmarkHour("brahma", lm.brahma_start_min),
        cls: "is-good",
      });
    }
    if (typeof lm.abhijit_start_min === "number") {
      dynamicPresets.push({
        label: "Abhijit",
        displayHour: lm.abhijit_start_min / 60,
        hour: resolveLandmarkHour("abhijit", lm.abhijit_start_min),
        cls: "is-good",
      });
    }
    if (typeof lm.rahu_start_min === "number") {
      dynamicPresets.push({
        label: "Rahu Kaal",
        displayHour: lm.rahu_start_min / 60,
        hour: resolveLandmarkHour("rahu", lm.rahu_start_min),
        cls: "is-warn",
      });
    }
    if (typeof lm.next_best_min === "number") {
      dynamicPresets.push({
        label: "Next Best",
        displayHour: lm.next_best_min / 60,
        hour: resolveLandmarkHour("next_best", lm.next_best_min),
        cls: "is-good",
      });
    }

    const presetRow = hostEl.querySelector(".muhurat-preset-row");

    function jumpToHour(hr) {
      ctrl.expand();
      ctrl.setHour(hr);
    }

    resetBtn.addEventListener("click", () => {
      ctrl.setHour(nowHour);
    });

    if (presetRow) {
      presetRow.innerHTML = "";
      dynamicPresets.forEach((p) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "fluidic-chip";
        b.setAttribute("data-preset", p.hour.toFixed(3));
        b.textContent = p.label;
        b.addEventListener("click", () => jumpToHour(p.hour));
        presetRow.appendChild(b);
      });
      presetRow.appendChild(resetBtn);
    }

    // Wire Orb summary badges to exact live day landmarks
    const pillsWrap = hostEl.querySelector(".muhurat-summary-pills");
    if (pillsWrap) {
      pillsWrap.innerHTML = "";
      dynamicPresets.forEach((p) => {
        const sp = document.createElement("span");
        sp.className = `muhurat-mini-badge ${p.cls}`;
        sp.textContent = `${p.label} ${formatHour(p.displayHour)}`;
        pillsWrap.appendChild(sp);
      });
      const rn = (apiData && apiData.right_now) || {};
      if (rn.hora_lord && opts && opts.register === "shastra") {
        const sp = document.createElement("span");
        sp.className = "muhurat-mini-badge";
        sp.textContent = `${rn.hora_lord} Hora`;
        pillsWrap.appendChild(sp);
      }
      if (opts && opts.hasNatalChart && typeof opts.onTogglePersonal === "function") {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = `fluidic-chip ${opts.usePersonal ? "is-active-chip" : ""}`.trim();
        btn.style.minHeight = "40px";
        btn.style.padding = "6px 14px";
        btn.style.fontSize = "0.875rem";
        btn.textContent = opts.usePersonal ? "Personal Moon: ON" : "General Sky";
        btn.addEventListener("click", () => opts.onTogglePersonal(!opts.usePersonal));
        pillsWrap.appendChild(btn);
      }
    }

    // Preserve user's saved Rest Hours preferences (gajkesari_rest_hours_v1)
    const rootEl = hostEl.querySelector(".muhurat-morph-root");
    const clockTopbar = hostEl.querySelector(".muhurat-clock-topbar");
    if (rootEl && clockTopbar) {
      // Lift the single canonical landmark jump bar above orb & clock so 1-click jumps work in both modes
      rootEl.insertBefore(clockTopbar, rootEl.firstChild);
      clockTopbar.style.marginBottom = "10px";
    }
    if (rootEl) {
      const restBar = document.createElement("div");
      restBar.className = "flex flex-wrap items-center justify-between gap-2 pt-2 text-xs";
      restBar.style.borderTop = "1px solid var(--fl-hairline)";
      restBar.style.marginTop = "8px";
      restBar.style.color = "var(--fl-muted)";
      const lbl = document.createElement("span");
      lbl.textContent = "Rest Hours (dimmed for daytime tasks)";
      const inputsWrap = document.createElement("div");
      inputsWrap.className = "flex items-center gap-2";

      const inStart = document.createElement("input");
      inStart.type = "time";
      inStart.value = restPrefs.start;
      inStart.setAttribute("aria-label", "Rest hours start");
      inStart.className = "fluidic-chip";
      inStart.style.minHeight = "40px";
      inStart.style.padding = "4px 12px";

      const sep = document.createElement("span");
      sep.textContent = "to";

      const inEnd = document.createElement("input");
      inEnd.type = "time";
      inEnd.value = restPrefs.end;
      inEnd.setAttribute("aria-label", "Rest hours end");
      inEnd.className = "fluidic-chip";
      inEnd.style.minHeight = "40px";
      inEnd.style.padding = "4px 12px";

      const onRestChange = () => {
        saveRestPrefs(inStart.value || "22:00", inEnd.value || "06:30");
        mountFromApi(hostEl, apiData, Object.assign({}, opts, { startExpanded: rootEl.dataset.mode === "clock" }));
      };
      inStart.addEventListener("change", onRestChange);
      inEnd.addEventListener("change", onRestChange);

      inputsWrap.appendChild(inStart);
      inputsWrap.appendChild(sep);
      inputsWrap.appendChild(inEnd);
      restBar.appendChild(lbl);
      restBar.appendChild(inputsWrap);
      rootEl.appendChild(restBar);
    }

    hostEl._gkElasticCtrl = ctrl;
    return ctrl;
  }

  function mountCompactOrb(hostEl, apiData, opts) {
    if (!hostEl) return { destroy() {} };
    if (hostEl._gkCompactCtrl && hostEl._gkCompactCtrl.destroy) {
      hostEl._gkCompactCtrl.destroy();
    }

    const tlObj =
      apiData && apiData.timeline_24h && !Array.isArray(apiData.timeline_24h)
        ? apiData.timeline_24h
        : null;
    const lm = (tlObj && tlObj.landmarks) || {};
    const timeline = buildTimelineFromApi(apiData, loadRestPrefs());

    hostEl.innerHTML = "";
    if (!timeline || !timeline.length) {
      const msg = document.createElement("div");
      msg.className = "bento-card p-5 text-sm muted";
      msg.textContent = "Live Muhurat stardust orb unavailable for this query.";
      hostEl.appendChild(msg);
      hostEl._gkCompactCtrl = { destroy() {} };
      return hostEl._gkCompactCtrl;
    }

    const nowHour =
      tlObj && typeof tlObj.now_min === "number"
        ? Math.max(0, Math.min(1439 / 60, tlObj.now_min / 60))
        : 12.0;
    const seg = slotForHour(timeline, nowHour);
    const reg = opts && opts.register === "shastra" ? "shastra" : "saral";
    const dawn = isDawn();
    const col = toneColors(seg.tone, dawn);
    const toneCls =
      seg.tone === "auspicious"
        ? "is-tone-auspicious"
        : seg.tone === "avoid"
          ? "is-tone-avoid"
          : "is-tone-neutral";
    const displayLabel =
      reg === "shastra" ? seg.shastraLabel || seg.label : seg.saralLabel || seg.label;
    const displayNote =
      reg === "shastra" ? seg.shastraNote || seg.shastraMeta : seg.saralNote || seg.saralMeta;
    const onOpen = opts && typeof opts.onOpen === "function" ? opts.onOpen : () => {};

    // Strictly ONE <button> inside mountCompactOrb (Playwright strict-mode contract)
    const card = document.createElement("div");
    card.className = "bento-card muhurat-compact-card";
    card.innerHTML = `
      <div class="muhurat-compact-layout">
        <div class="muhurat-compact-orb-wrap" style="cursor:pointer;" title="Open 24 hour moving Muhurat clock" data-compact-orb-hit>
          <canvas class="muhurat-compact-canvas" width="176" height="176" aria-hidden="true"></canvas>
          <div class="muhurat-orb-center">
            <span class="muhurat-orb-eyebrow">LIVE NOW</span>
            <span class="muhurat-compact-time">${formatHour(nowHour)}</span>
            <span class="muhurat-compact-badge ${toneCls}">${col.badge}</span>
          </div>
        </div>
        <div class="muhurat-compact-info">
          <div class="muhurat-summary-eyebrow">LIVE CELESTIAL MUHURAT</div>
          <div class="muhurat-compact-title">${displayLabel}</div>
          <div class="muhurat-compact-note">${displayNote || ""}</div>
          <div class="muhurat-summary-pills" data-compact-pills></div>
          <div class="pt-1">
            <button type="button" class="muhurat-orb-cta" data-compact-open>Open 24h Moving Clock &rarr;</button>
          </div>
        </div>
      </div>
    `;
    hostEl.appendChild(card);

    const pillsWrap = card.querySelector("[data-compact-pills]");
    if (pillsWrap) {
      const items = [];
      if (typeof lm.abhijit_start_min === "number") {
        items.push({ text: `Abhijit ${formatHour(lm.abhijit_start_min / 60)}`, cls: "is-good" });
      }
      if (typeof lm.rahu_start_min === "number") {
        items.push({ text: `Rahu ${formatHour(lm.rahu_start_min / 60)}`, cls: "is-warn" });
      }
      if (typeof lm.brahma_start_min === "number") {
        items.push({ text: `Brahma ${formatHour(lm.brahma_start_min / 60)}`, cls: "is-good" });
      }
      items.forEach((it) => {
        const sp = document.createElement("span");
        sp.className = `muhurat-mini-badge ${it.cls}`;
        sp.textContent = it.text;
        pillsWrap.appendChild(sp);
      });
    }

    const orbHit = card.querySelector("[data-compact-orb-hit]");
    const openBtn = card.querySelector("[data-compact-open]");
    if (orbHit) orbHit.addEventListener("click", onOpen);
    if (openBtn) openBtn.addEventListener("click", onOpen);

    let orbCtrl = null;
    if (global.GajkesariWebGL && global.GajkesariWebGL.mountMuhuratStardustOrb) {
      orbCtrl = global.GajkesariWebGL.mountMuhuratStardustOrb(
        card.querySelector(".muhurat-compact-canvas"),
        { tone: seg.tone },
      );
    }

    // React cleanly when Midnight <-> Dawn theme toggles
    const themeObs = new MutationObserver(() => {
      if (orbCtrl && orbCtrl.refresh) orbCtrl.refresh();
    });
    themeObs.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-sanctum-theme"],
    });

    const handle = {
      destroy() {
        themeObs.disconnect();
        if (orbCtrl && orbCtrl.destroy) orbCtrl.destroy();
      },
    };
    hostEl._gkCompactCtrl = handle;
    return handle;
  }

  global.GajkesariElasticMuhurat = {
    mount,
    mountFromApi,
    mountCompactOrb,
    buildTimelineFromApi,
    DEFAULT_TIMELINE,
  };
})(window);
