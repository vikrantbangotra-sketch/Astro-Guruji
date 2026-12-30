/**
 * static/vendor/muhurat_clock.js
 *
 * Shared 24-Hour Solar Muhurat Clock + Synchronized Weather-Style Favorability Wave
 * for Gajkesari Desktop (/website) and Mobile (/app).
 *
 * Features:
 *  - Civil 24h solar ring: Noon (12) top, Midnight (00) bottom, Sunrise left, Sunset right
 *  - Continuous jewel spectrum (Emerald Green -> Saffron Amber -> Coral Crimson) with ~15m Sandhi blending
 *  - Adjustable Rest Hours (default 22:00 to 06:30, persisted in localStorage) shown as dimmed dusk arc
 *    for daytime tasks, while Travel stays 24h and Study highlights Brahma Muhurta
 *  - Synchronized 24h Favorability Wave SVG with pointer, touch, and keyboard scrubbing
 *  - Quick jump chips (Now, Next Best, Abhijit, Rahu Kaal), Personal vs General toggle,
 *    and Saral / Shastra adaptive detail card
 *  - Compact clickable Mini 24h Horizon Ribbon for the Today tab
 */
(function (global) {
  "use strict";

  const REST_STORAGE_KEY = "gajkesari_rest_hours_v1";
  const SVG_NS = "http://www.w3.org/2000/svg";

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

  function hhmmToMin(hhmm, fallback) {
    const m = /^(\d{1,2}):(\d{2})$/.exec(String(hhmm || "").trim());
    if (!m) return fallback;
    const h = Math.max(0, Math.min(23, Number(m[1])));
    const mn = Math.max(0, Math.min(59, Number(m[2])));
    return h * 60 + mn;
  }

  function minToHHMM(mins) {
    const m = ((Math.round(mins) % 1440) + 1440) % 1440;
    const hh = String(Math.floor(m / 60)).padStart(2, "0");
    const mm = String(m % 60).padStart(2, "0");
    return `${hh}:${mm}`;
  }

  function isMinuteInRest(min, startMin, endMin) {
    if (startMin === endMin) return false;
    if (startMin > endMin) {
      // Crosses midnight (e.g. 22:00 -> 06:30)
      return min >= startMin || min < endMin;
    }
    return min >= startMin && min < endMin;
  }

  function lerp(a, b, t) {
    return a + (b - a) * Math.max(0, Math.min(1, t));
  }

  function rgbHex(r, g, b) {
    const toH = (v) =>
      Math.max(0, Math.min(255, Math.round(v)))
        .toString(16)
        .padStart(2, "0");
    return `#${toH(r)}${toH(g)}${toH(b)}`;
  }

  /**
   * Continuous jewel traffic spectrum for Obsidian dark mode:
   *  0..28  : Coral Crimson (#EF4444) -> Deep Orange (#F97316)
   *  28..52 : Deep Orange (#F97316)   -> Warm Saffron Amber (#F59E0B)
   *  52..72 : Warm Saffron (#F59E0B)  -> Soft Chartreuse (#84CC16)
   *  72..100: Soft Chartreuse (#84CC16) -> Luminous Emerald (#22C55E -> #34D399)
   */
  function spectrumRGB(pct) {
    const p = Math.max(0, Math.min(100, Number(pct || 0)));
    const stops = [
      [0, [239, 68, 68]],
      [28, [249, 115, 22]],
      [52, [245, 180, 38]],
      [72, [132, 204, 82]],
      [88, [34, 197, 94]],
      [100, [52, 211, 153]],
    ];
    for (let i = 0; i < stops.length - 1; i++) {
      const [p0, c0] = stops[i];
      const [p1, c1] = stops[i + 1];
      if (p >= p0 && p <= p1) {
        const t = (p - p0) / Math.max(1, p1 - p0);
        return [
          lerp(c0[0], c1[0], t),
          lerp(c0[1], c1[1], t),
          lerp(c0[2], c1[2], t),
        ];
      }
    }
    return [52, 211, 153];
  }

  function slotDisplayColor(pct, isRest) {
    const [r, g, b] = spectrumRGB(pct);
    if (!isRest) return rgbHex(r, g, b);
    // Dimmed dusk slate blend (~32% tint over #1B2336) so Rest Hours clearly differ from Red Rahu Kaal
    const dr = lerp(27, r, 0.28);
    const dg = lerp(35, g, 0.28);
    const db = lerp(54, b, 0.3);
    return rgbHex(dr, dg, db);
  }

  function classifySlot(slot, isRest) {
    if (isRest) {
      return {
        label: "Rest Hours",
        tone: "#94A3B8",
        bg: "rgba(148, 163, 184, 0.16)",
        border: "rgba(148, 163, 184, 0.42)",
        shortNote: "Off hours for waking decisions",
      };
    }
    const f = slot.flags || {};
    if (f.rahu || f.yama || f.vishti || slot.verdict === "avoid") {
      return {
        label: "Avoid",
        tone: "#FCA5A5",
        bg: "rgba(239, 68, 68, 0.16)",
        border: "rgba(239, 68, 68, 0.48)",
        shortNote: f.rahu
          ? "Rahu Kaal"
          : f.yama
            ? "Yamaganda"
            : "Vishti / Bhadra",
      };
    }
    if (slot.is_transition) {
      return {
        label: "Transition",
        tone: "#FCD34D",
        bg: "rgba(245, 180, 38, 0.16)",
        border: "rgba(245, 180, 38, 0.48)",
        shortNote: "Sandhi boundary shift",
      };
    }
    if (slot.raw_pct >= 78) {
      return {
        label: "Auspicious",
        tone: "#6EE7B7",
        bg: "rgba(34, 197, 94, 0.16)",
        border: "rgba(52, 211, 153, 0.50)",
        shortNote: f.abhijit
          ? "Abhijit Muhurta"
          : f.brahma
            ? "Brahma Muhurta"
            : `${slot.hora} Hora`,
      };
    }
    if (slot.raw_pct >= 60) {
      return {
        label: "Favorable",
        tone: "#86EFAC",
        bg: "rgba(34, 197, 94, 0.14)",
        border: "rgba(74, 222, 128, 0.42)",
        shortNote: `${slot.hora} Hora`,
      };
    }
    return {
      label: "Neutral",
      tone: "#FDE68A",
      bg: "rgba(245, 180, 38, 0.14)",
      border: "rgba(245, 180, 38, 0.40)",
      shortNote: f.gulika ? "Gulika Kaal" : `${slot.hora} Hora`,
    };
  }

  function svgEl(tag, attrs) {
    const el = document.createElementNS(SVG_NS, tag);
    if (attrs) {
      Object.entries(attrs).forEach(([k, v]) => el.setAttribute(k, String(v)));
    }
    return el;
  }

  // Solar clock geometry: 00:00 bottom (90 deg), 06:00 left (180 deg), 12:00 top (270 deg), 18:00 right (360 deg)
  function minToRad(min) {
    const deg = (min / 1440) * 360 + 90;
    return (deg * Math.PI) / 180;
  }

  function polar(cx, cy, r, min) {
    const rad = minToRad(min);
    return { x: cx + r * Math.cos(rad), y: cy + r * Math.sin(rad) };
  }

  function arcPath(cx, cy, r, startMin, endMin) {
    const p0 = polar(cx, cy, r, startMin);
    const p1 = polar(cx, cy, r, endMin);
    const span = (endMin - startMin + 1440) % 1440;
    const largeArc = span > 720 ? 1 : 0;
    return `M ${p0.x.toFixed(2)} ${p0.y.toFixed(2)} A ${r} ${r} 0 ${largeArc} 1 ${p1.x.toFixed(2)} ${p1.y.toFixed(2)}`;
  }

  function isSlotRestForMode(slot, restStartMin, restEndMin, activityMode) {
    if (activityMode === "always_active") return false;
    if (activityMode === "brahma_focus" && slot.flags && slot.flags.brahma)
      return false;
    return isMinuteInRest(slot.min, restStartMin, restEndMin);
  }

  function escapeText(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function mountWidget(container, muhuratData, options) {
    if (!container) return;
    const opts = options || {};
    const register = opts.register === "shastra" ? "shastra" : "saral";
    const hasNatalChart = Boolean(opts.hasNatalChart);
    const usePersonal = Boolean(opts.usePersonal);
    const onTogglePersonal =
      typeof opts.onTogglePersonal === "function"
        ? opts.onTogglePersonal
        : null;
    const compact = Boolean(opts.compact);

    while (container.firstChild) container.removeChild(container.firstChild);

    if (
      !muhuratData ||
      muhuratData.status !== "ok" ||
      !muhuratData.timeline_24h
    ) {
      const box = document.createElement("div");
      box.className = "rounded-2xl p-5 text-center space-y-2";
      box.style.background = "rgba(14, 19, 29, 0.72)";
      box.style.border = "1.5px solid rgba(184, 196, 214, 0.24)";
      const msg = document.createElement("p");
      msg.className = "text-sm font-medium";
      msg.style.color = "var(--ink, #F3EFE6)";
      msg.textContent =
        (muhuratData && (muhuratData.reason || muhuratData.error)) ||
        "24 hour Muhurat clock is unavailable for this selection.";
      box.appendChild(msg);
      container.appendChild(box);
      return;
    }

    const tl = muhuratData.timeline_24h;
    const slots = tl.slots || [];
    const lm = tl.landmarks || {};
    const activityMode = tl.activity_mode || "daytime";
    const nowMin = typeof tl.now_min === "number" ? tl.now_min : 720;

    let restPrefs = loadRestPrefs();
    let restStartMin = hhmmToMin(restPrefs.start, 1320);
    let restEndMin = hhmmToMin(restPrefs.end, 390);
    let selectedMin = nowMin;
    let isScrubbed = false;

    const uid = "gk24_" + Math.random().toString(36).slice(2, 8);

    const root = document.createElement("div");
    root.className = "space-y-4";
    root.setAttribute("data-muhurat-clock-root", "1");

    // 1. Header bar: Activity badge + Personal/General toggle (when chart loaded)
    const topRow = document.createElement("div");
    topRow.className = "flex flex-wrap items-center justify-between gap-2";

    const titleWrap = document.createElement("div");
    const hTitle = document.createElement("div");
    hTitle.className = "text-sm font-semibold";
    hTitle.style.color = "var(--ink, #F3EFE6)";
    hTitle.textContent = `24 Hour Solar Muhurat · ${muhuratData.activity_label || "Overall Day"}`;
    const hSub = document.createElement("div");
    hSub.className = "text-xs";
    hSub.style.color = "var(--ink-muted, #B8C4D6)";
    hSub.textContent = `${muhuratData.place || "Delhi"} · Sunrise ${lm.sunrise_str || "—"} · Sunset ${lm.sunset_str || "—"}`;
    titleWrap.appendChild(hTitle);
    titleWrap.appendChild(hSub);
    topRow.appendChild(titleWrap);

    if (hasNatalChart && onTogglePersonal) {
      const pWrap = document.createElement("div");
      pWrap.className = "inline-flex items-center gap-1 p-1 rounded-xl";
      pWrap.style.background = "rgba(14, 19, 29, 0.85)";
      pWrap.style.border = "1px solid rgba(184, 196, 214, 0.28)";
      pWrap.setAttribute("role", "group");
      pWrap.setAttribute("aria-label", "Panchang personalization mode");

      const mkBtn = (lbl, active, val) => {
        const b = document.createElement("button");
        b.type = "button";
        b.textContent = lbl;
        b.className =
          "px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer";
        b.style.minHeight = "38px";
        b.style.background = active
          ? "rgba(229, 197, 123, 0.18)"
          : "transparent";
        b.style.color = active ? "#E5C57B" : "#B8C4D6";
        b.style.border = active
          ? "1px solid rgba(229, 197, 123, 0.45)"
          : "1px solid transparent";
        b.addEventListener("click", () => onTogglePersonal(val));
        return b;
      };
      pWrap.appendChild(mkBtn("Personal", usePersonal, true));
      pWrap.appendChild(mkBtn("General", !usePersonal, false));
      topRow.appendChild(pWrap);
    }
    root.appendChild(topRow);

    // 2. Main Clock + Controls Container (spacious layout so time inputs & quick jumps never cramp)
    const clockStage = document.createElement("div");
    clockStage.className = "flex flex-col items-center gap-4";

    // Centerpiece: 24-Hour Solar Clock SVG
    const dialWrap = document.createElement("div");
    dialWrap.className = "w-full flex justify-center";

    const dialSize = compact ? 304 : 336;
    const dialBox = document.createElement("div");
    dialBox.className = "relative select-none";
    dialBox.style.width = `${dialSize}px`;
    dialBox.style.height = `${dialSize}px`;
    dialBox.style.maxWidth = "100%";
    dialBox.style.touchAction = "none";

    const clockSvg = svgEl("svg", {
      viewBox: "0 0 360 360",
      width: "100%",
      height: "100%",
      role: "slider",
      tabindex: "0",
      "aria-label":
        "24 Hour Muhurat Solar Clock. Drag or use Left and Right arrow keys to inspect any time.",
      "aria-valuemin": "0",
      "aria-valuemax": "1430",
      "aria-valuenow": String(nowMin),
      style: "display:block; cursor:pointer;",
    });

    const ringGroup = svgEl("g", {});
    const markerGroup = svgEl("g", {});
    const needleGroup = svgEl("g", {});
    clockSvg.appendChild(ringGroup);
    clockSvg.appendChild(markerGroup);
    clockSvg.appendChild(needleGroup);

    // Hollow center HTML overlay for crisp Palatino serif readout & Reset button
    const centerOverlay = document.createElement("div");
    centerOverlay.className =
      "absolute inset-0 flex flex-col items-center justify-center text-center pointer-events-none px-12";

    const centerTimeEl = document.createElement("div");
    centerTimeEl.className = "font-bold tabular-nums leading-none";
    centerTimeEl.style.fontSize = compact ? "2rem" : "2.25rem";
    centerTimeEl.style.color = "var(--ink, #F3EFE6)";

    const centerPillEl = document.createElement("div");
    centerPillEl.className =
      "mt-2 px-3 py-0.5 rounded-full text-xs font-semibold";

    const centerSubEl = document.createElement("div");
    centerSubEl.className = "mt-1.5 text-xs leading-snug";
    centerSubEl.style.color = "var(--ink-muted, #B8C4D6)";
    centerSubEl.style.maxWidth = "150px";

    const resetBtn = document.createElement("button");
    resetBtn.type = "button";
    resetBtn.className =
      "hidden mt-2 px-3 py-1 rounded-full text-xs font-medium pointer-events-auto cursor-pointer";
    resetBtn.style.background = "rgba(229, 197, 123, 0.16)";
    resetBtn.style.border = "1px solid rgba(229, 197, 123, 0.45)";
    resetBtn.style.color = "#E5C57B";
    resetBtn.textContent = "Reset to Now";

    centerOverlay.appendChild(centerTimeEl);
    centerOverlay.appendChild(centerPillEl);
    centerOverlay.appendChild(centerSubEl);
    centerOverlay.appendChild(resetBtn);

    dialBox.appendChild(clockSvg);
    dialBox.appendChild(centerOverlay);
    dialWrap.appendChild(dialBox);
    clockStage.appendChild(dialWrap);

    // Below Clock: Quick Jump Chips + Inline Rest Hours + Legend (full width, generous padding)
    const ctrlWrap = document.createElement("div");
    ctrlWrap.className = "w-full space-y-3";

    // Quick Jump Chips
    const jumpLabel = document.createElement("div");
    jumpLabel.className = "text-xs uppercase tracking-wider font-semibold";
    jumpLabel.style.color = "var(--ink-muted, #B8C4D6)";
    jumpLabel.textContent = "Quick Jump";

    const jumpGrid = document.createElement("div");
    jumpGrid.className = "flex flex-wrap gap-2";

    const jumps = [
      { key: "now", label: `Now (${minToHHMM(nowMin)})`, min: nowMin },
      {
        key: "best",
        label: `Next Best (${minToHHMM(lm.next_best_min || 720)})`,
        min: lm.next_best_min || 720,
      },
      {
        key: "abhijit",
        label: `Abhijit (${lm.abhijit_str || ""})`,
        min: Math.round(
          ((lm.abhijit_start_min || 720) + (lm.abhijit_end_min || 768)) / 2,
        ),
      },
      {
        key: "rahu",
        label: `Rahu Kaal (${lm.rahu_str || ""})`,
        min: Math.round(
          ((lm.rahu_start_min || 750) + (lm.rahu_end_min || 820)) / 2,
        ),
      },
    ];
    if (
      activityMode === "brahma_focus" &&
      typeof lm.brahma_start_min === "number"
    ) {
      jumps.splice(2, 0, {
        key: "brahma",
        label: `Brahma (${lm.brahma_str || ""})`,
        min: Math.round((lm.brahma_start_min + lm.brahma_end_min) / 2),
      });
    }

    jumps.forEach((j) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "px-3 py-2 rounded-xl text-xs font-medium cursor-pointer";
      btn.style.minHeight = "44px";
      btn.style.background = "rgba(14, 19, 29, 0.85)";
      btn.style.border = "1px solid rgba(184, 196, 214, 0.30)";
      btn.style.color = "var(--ink, #F3EFE6)";
      btn.textContent = j.label;
      btn.addEventListener("click", () => {
        isScrubbed = j.key !== "now";
        setSelectedMinute(j.min);
      });
      jumpGrid.appendChild(btn);
    });

    // Inline Adjustable Rest Hours Card
    const restCard = document.createElement("div");
    restCard.className = "rounded-xl p-3.5 space-y-2";
    restCard.style.background = "rgba(14, 19, 29, 0.72)";
    restCard.style.border = "1px solid rgba(184, 196, 214, 0.24)";

    const restHdr = document.createElement("div");
    restHdr.className = "flex items-center justify-between gap-2";
    const restTitle = document.createElement("span");
    restTitle.className = "text-xs font-semibold";
    restTitle.style.color = "var(--ink, #F3EFE6)";
    restTitle.textContent = "Your Rest Hours (Dimmed Off Hours)";
    const restModeTag = document.createElement("span");
    restModeTag.className = "text-xs";
    restModeTag.style.color = "#E5C57B";
    restModeTag.textContent =
      activityMode === "always_active"
        ? "Travel: 24h Active"
        : activityMode === "brahma_focus"
          ? "Brahma Highlighted"
          : "Daytime Activity";
    restHdr.appendChild(restTitle);
    restHdr.appendChild(restModeTag);

    const restInputsRow = document.createElement("div");
    restInputsRow.className = compact
      ? "grid grid-cols-1 sm:grid-cols-2 gap-3 items-center"
      : "grid grid-cols-2 gap-3 items-center";

    const mkTimeBox = (idSuffix, lblTxt, val) => {
      const wrap = document.createElement("div");
      const lb = document.createElement("label");
      lb.htmlFor = `${uid}_${idSuffix}`;
      lb.className = "block text-xs mb-1";
      lb.style.color = "var(--ink-muted, #B8C4D6)";
      lb.textContent = lblTxt;
      const inp = document.createElement("input");
      inp.id = `${uid}_${idSuffix}`;
      inp.type = "time";
      inp.value = val;
      inp.className = "w-full rounded-xl";
      inp.style.background = "#0B0E14";
      inp.style.color = "#F3EFE6";
      wrap.appendChild(lb);
      wrap.appendChild(inp);
      return { wrap, inp };
    };
    const rStart = mkTimeBox("restStart", "Rest Starts", restPrefs.start);
    const rEnd = mkTimeBox("restEnd", "Wake Time", restPrefs.end);
    restInputsRow.appendChild(rStart.wrap);
    restInputsRow.appendChild(rEnd.wrap);

    restCard.appendChild(restHdr);
    restCard.appendChild(restInputsRow);

    // Compact Color Legend (Multi-cue for accessibility)
    const legendRow = document.createElement("div");
    legendRow.className = "flex flex-wrap items-center gap-3 text-xs";
    legendRow.style.color = "var(--ink-muted, #B8C4D6)";
    [
      { col: "#22C55E", txt: "Auspicious" },
      { col: "#F5B426", txt: "Neutral / Transition" },
      { col: "#EF4444", txt: "Avoid (Rahu / Bhadra)" },
      { col: "#374151", txt: "Rest Hours" },
    ].forEach((lg) => {
      const item = document.createElement("span");
      item.className = "inline-flex items-center gap-1.5";
      const dot = document.createElement("span");
      dot.style.width = "10px";
      dot.style.height = "10px";
      dot.style.borderRadius = "999px";
      dot.style.background = lg.col;
      dot.style.display = "inline-block";
      item.appendChild(dot);
      item.appendChild(document.createTextNode(lg.txt));
      legendRow.appendChild(item);
    });

    ctrlWrap.appendChild(jumpLabel);
    ctrlWrap.appendChild(jumpGrid);
    ctrlWrap.appendChild(restCard);
    ctrlWrap.appendChild(legendRow);
    clockStage.appendChild(ctrlWrap);
    root.appendChild(clockStage);

    // 3. Synchronized Weather-Style 24h Favorability Wave
    const waveCard = document.createElement("div");
    waveCard.className = "rounded-2xl p-4 space-y-2";
    waveCard.style.background = "rgba(14, 19, 29, 0.78)";
    waveCard.style.border = "1px solid rgba(184, 196, 214, 0.24)";

    const waveHdr = document.createElement("div");
    waveHdr.className = "flex items-center justify-between gap-2 text-xs";
    const waveLbl = document.createElement("span");
    waveLbl.className = "font-semibold";
    waveLbl.style.color = "var(--ink, #F3EFE6)";
    waveLbl.textContent = "24 Hour Favorability Wave (Drag or Tap Any Hour)";
    const waveTimeBadge = document.createElement("span");
    waveTimeBadge.className = "tabular-nums font-semibold";
    waveTimeBadge.style.color = "#E5C57B";
    waveHdr.appendChild(waveLbl);
    waveHdr.appendChild(waveTimeBadge);

    const waveSvgWrap = document.createElement("div");
    waveSvgWrap.className = "w-full select-none";
    waveSvgWrap.style.touchAction = "none";
    const waveSvg = svgEl("svg", {
      viewBox: "0 0 600 172",
      style: "display:block; width:100%; height:auto; cursor:ew-resize;",
      "aria-label": "24 hour favorability wave scrubber",
    });
    waveSvgWrap.appendChild(waveSvg);
    waveCard.appendChild(waveHdr);
    waveCard.appendChild(waveSvgWrap);
    root.appendChild(waveCard);

    // 4. Adaptive Saral / Shastra Detail Card + Zero Fear Disclaimer
    const detailCard = document.createElement("div");
    detailCard.className = "rounded-2xl p-4 space-y-2";
    detailCard.style.background = "rgba(19, 25, 38, 0.88)";
    detailCard.style.border = "1px solid rgba(229, 197, 123, 0.28)";

    const detailTop = document.createElement("div");
    detailTop.className = "flex flex-wrap items-center justify-between gap-2";
    const detailHeading = document.createElement("div");
    detailHeading.className = "text-sm font-semibold";
    detailHeading.style.color = "var(--ink, #F3EFE6)";
    const detailScore = document.createElement("span");
    detailScore.className = "text-xs font-semibold px-2.5 py-1 rounded-full";
    detailTop.appendChild(detailHeading);
    detailTop.appendChild(detailScore);

    const detailBody = document.createElement("p");
    detailBody.className = "text-sm leading-relaxed m-0";
    detailBody.style.color = "var(--ink, #F3EFE6)";

    const detailMeta = document.createElement("div");
    detailMeta.className = "text-xs leading-relaxed";
    detailMeta.style.color = "var(--ink-muted, #B8C4D6)";

    const detailDisc = document.createElement("div");
    detailDisc.className = "text-xs pt-2";
    detailDisc.style.borderTop = "1px solid rgba(255,255,255,0.08)";
    detailDisc.style.color = "var(--ink-muted, #B8C4D6)";
    detailDisc.textContent =
      muhuratData.disclaimer ||
      "Muhurta windows reflect classical Panchanga tradition for reflective planning, never guaranteed outcomes.";

    detailCard.appendChild(detailTop);
    detailCard.appendChild(detailBody);
    detailCard.appendChild(detailMeta);
    detailCard.appendChild(detailDisc);
    root.appendChild(detailCard);

    container.appendChild(root);

    // ---- Render Functions ----
    function slotForMinute(min) {
      const m = ((Math.round(min) % 1440) + 1440) % 1440;
      const idx = Math.min(slots.length - 1, Math.max(0, Math.floor(m / 10)));
      return slots[idx] || slots[0];
    }

    function drawClockRing() {
      while (ringGroup.firstChild) ringGroup.removeChild(ringGroup.firstChild);
      while (markerGroup.firstChild)
        markerGroup.removeChild(markerGroup.firstChild);

      const cx = 180;
      const cy = 180;
      const ringR = 124;

      // Subtle obsidian backing ring
      ringGroup.appendChild(
        svgEl("circle", {
          cx,
          cy,
          r: ringR,
          fill: "none",
          stroke: "#111724",
          "stroke-width": 32,
        }),
      );

      // 144 smooth overlapping colored arc segments
      for (let i = 0; i < slots.length; i++) {
        const s = slots[i];
        const isRest = isSlotRestForMode(
          s,
          restStartMin,
          restEndMin,
          activityMode,
        );
        const col = slotDisplayColor(s.smooth_pct, isRest);
        // Overlap by 1.2 min so adjacent arcs blend seamlessly with zero seams
        const dPath = arcPath(cx, cy, ringR, s.min, (s.min + 11.2) % 1440);
        ringGroup.appendChild(
          svgEl("path", {
            d: dPath,
            fill: "none",
            stroke: col,
            "stroke-width": isRest ? 22 : 28,
            "stroke-linecap": "butt",
          }),
        );
      }

      // Inner & outer subtle hairline framing circles
      ringGroup.appendChild(
        svgEl("circle", {
          cx,
          cy,
          r: 106,
          fill: "rgba(11, 14, 20, 0.94)",
          stroke: "rgba(229, 197, 123, 0.22)",
          "stroke-width": 1.2,
        }),
      );
      ringGroup.appendChild(
        svgEl("circle", {
          cx,
          cy,
          r: 141,
          fill: "none",
          stroke: "rgba(184, 196, 214, 0.16)",
          "stroke-width": 1,
        }),
      );

      // 24 hour ticks + cardinal / even hour labels (Noon 12 top, 00 bottom, 06 left, 18 right)
      for (let h = 0; h < 24; h++) {
        const m = h * 60;
        const isMajor = h % 6 === 0;
        const pIn = polar(cx, cy, 141, m);
        const pOut = polar(cx, cy, isMajor ? 148 : 145, m);
        markerGroup.appendChild(
          svgEl("line", {
            x1: pIn.x.toFixed(1),
            y1: pIn.y.toFixed(1),
            x2: pOut.x.toFixed(1),
            y2: pOut.y.toFixed(1),
            stroke: isMajor ? "#E5C57B" : "rgba(184, 196, 214, 0.40)",
            "stroke-width": isMajor ? 2 : 1,
          }),
        );
        if (h % 2 === 0) {
          const lp = polar(cx, cy, 161, m);
          const lbl = svgEl("text", {
            x: lp.x.toFixed(1),
            y: (lp.y + 4.5).toFixed(1),
            "text-anchor": "middle",
            fill: isMajor ? "#E5C57B" : "#CBD5E1",
            "font-size": isMajor ? "14" : "12.5",
            "font-weight": isMajor ? "700" : "500",
          });
          lbl.textContent = String(h).padStart(2, "0");
          markerGroup.appendChild(lbl);
        }
      }

      // Sunrise & Sunset astronomical pins on the ring
      if (typeof lm.sunrise_min === "number") {
        const sp = polar(cx, cy, ringR, lm.sunrise_min);
        markerGroup.appendChild(
          svgEl("circle", {
            cx: sp.x,
            cy: sp.y,
            r: 6.5,
            fill: "#FDE68A",
            stroke: "#0B0E14",
            "stroke-width": 2,
          }),
        );
      }
      if (typeof lm.sunset_min === "number") {
        const ss = polar(cx, cy, ringR, lm.sunset_min);
        markerGroup.appendChild(
          svgEl("circle", {
            cx: ss.x,
            cy: ss.y,
            r: 6.5,
            fill: "#818CF8",
            stroke: "#0B0E14",
            "stroke-width": 2,
          }),
        );
      }

      // Subtle moon symbol at midpoint of Rest Hours (when dimmed)
      if (activityMode !== "always_active" && restStartMin !== restEndMin) {
        const restSpan = (restEndMin - restStartMin + 1440) % 1440;
        const restMid = (restStartMin + restSpan / 2) % 1440;
        const mp = polar(cx, cy, ringR, restMid);
        const moon = svgEl("text", {
          x: mp.x.toFixed(1),
          y: (mp.y + 4).toFixed(1),
          "text-anchor": "middle",
          fill: "#CBD5E1",
          "font-size": "13",
        });
        moon.textContent = "☾";
        markerGroup.appendChild(moon);
      }

      // Live "Now" reference dot
      const np = polar(cx, cy, 110, nowMin);
      markerGroup.appendChild(
        svgEl("circle", { cx: np.x, cy: np.y, r: 4, fill: "#E5C57B" }),
      );
    }

    function drawClockNeedle() {
      while (needleGroup.firstChild)
        needleGroup.removeChild(needleGroup.firstChild);
      const cx = 180;
      const cy = 180;
      const pInner = polar(cx, cy, 105, selectedMin);
      const pOuter = polar(cx, cy, 140, selectedMin);
      const pKnob = polar(cx, cy, 124, selectedMin);

      needleGroup.appendChild(
        svgEl("line", {
          x1: pInner.x.toFixed(1),
          y1: pInner.y.toFixed(1),
          x2: pOuter.x.toFixed(1),
          y2: pOuter.y.toFixed(1),
          stroke: "#FFFFFF",
          "stroke-width": 3,
          "stroke-linecap": "round",
        }),
      );
      needleGroup.appendChild(
        svgEl("circle", {
          cx: pKnob.x.toFixed(1),
          cy: pKnob.y.toFixed(1),
          r: 8.5,
          fill: "#0B0E14",
          stroke: "#E5C57B",
          "stroke-width": 3,
        }),
      );
    }

    let waveCursorLine = null;
    let waveCursorDot = null;
    let wavePoints = [];

    function drawWaveSvg() {
      while (waveSvg.firstChild) waveSvg.removeChild(waveSvg.firstChild);
      const W = 600;
      const padL = 18;
      const padR = 18;
      const plotW = W - padL - padR;
      const topY = 40;
      const botY = 136;
      const plotH = botY - topY;

      const defs = svgEl("defs", {});
      const gradStroke = svgEl("linearGradient", {
        id: `${uid}_waveStroke`,
        x1: "0%",
        y1: "0%",
        x2: "100%",
        y2: "0%",
      });
      const gradFill = svgEl("linearGradient", {
        id: `${uid}_waveFill`,
        x1: "0%",
        y1: "0%",
        x2: "100%",
        y2: "0%",
      });

      wavePoints = [];
      for (let i = 0; i < slots.length; i++) {
        const s = slots[i];
        const isRest = isSlotRestForMode(
          s,
          restStartMin,
          restEndMin,
          activityMode,
        );
        const effPct = isRest
          ? Math.min(26, Math.max(14, s.smooth_pct * 0.28))
          : s.smooth_pct;
        const x = padL + (i / (slots.length - 1)) * plotW;
        const y = botY - (effPct / 100) * plotH;
        const col = slotDisplayColor(s.smooth_pct, isRest);
        wavePoints.push({ x, y, col, min: s.min, effPct });

        if (i % 2 === 0 || i === slots.length - 1) {
          const offset = `${((i / (slots.length - 1)) * 100).toFixed(1)}%`;
          gradStroke.appendChild(svgEl("stop", { offset, "stop-color": col }));
          gradFill.appendChild(
            svgEl("stop", {
              offset,
              "stop-color": col,
              "stop-opacity": isRest ? "0.18" : "0.34",
            }),
          );
        }
      }
      defs.appendChild(gradStroke);
      defs.appendChild(gradFill);
      waveSvg.appendChild(defs);

      // Subtle reference horizontal lines
      [
        { pct: 75, txt: "Auspicious" },
        { pct: 48, txt: "Neutral" },
        { pct: 18, txt: "Avoid" },
      ].forEach((g) => {
        const gy = botY - (g.pct / 100) * plotH;
        waveSvg.appendChild(
          svgEl("line", {
            x1: padL,
            y1: gy.toFixed(1),
            x2: W - padR,
            y2: gy.toFixed(1),
            stroke: "rgba(184, 196, 214, 0.14)",
            "stroke-dasharray": "3 4",
          }),
        );
      });

      // Smooth curve path
      let dLine = `M ${wavePoints[0].x.toFixed(1)} ${wavePoints[0].y.toFixed(1)}`;
      for (let i = 1; i < wavePoints.length; i++) {
        const prev = wavePoints[i - 1];
        const curr = wavePoints[i];
        const midX = ((prev.x + curr.x) / 2).toFixed(1);
        const midY = ((prev.y + curr.y) / 2).toFixed(1);
        dLine += ` Q ${prev.x.toFixed(1)} ${prev.y.toFixed(1)} ${midX} ${midY}`;
      }
      const lastPt = wavePoints[wavePoints.length - 1];
      dLine += ` L ${lastPt.x.toFixed(1)} ${lastPt.y.toFixed(1)}`;

      const dFill = `${dLine} L ${lastPt.x.toFixed(1)} ${botY} L ${wavePoints[0].x.toFixed(1)} ${botY} Z`;
      waveSvg.appendChild(
        svgEl("path", { d: dFill, fill: `url(#${uid}_waveFill)` }),
      );
      waveSvg.appendChild(
        svgEl("path", {
          d: dLine,
          fill: "none",
          stroke: `url(#${uid}_waveStroke)`,
          "stroke-width": 2.8,
          "stroke-linecap": "round",
        }),
      );

      // Landmark pins along top of wave with automatic horizontal collision staggering
      const pinMarks = [
        { min: lm.sunrise_min, txt: "Sunrise", col: "#FDE68A" },
        { min: lm.abhijit_start_min, txt: "Abhijit", col: "#6EE7B7" },
        { min: lm.rahu_start_min, txt: "Rahu", col: "#FCA5A5" },
        { min: lm.sunset_min, txt: "Sunset", col: "#A5B4FC" },
      ]
        .filter((pm) => typeof pm.min === "number")
        .map((pm) => ({
          ...pm,
          px: padL + (pm.min / 1440) * plotW,
          lx: Math.max(38, Math.min(W - 38, padL + (pm.min / 1440) * plotW)),
        }))
        .sort((a, b) => a.px - b.px);

      let lastRow0X = -999;
      pinMarks.forEach((pm) => {
        const useRow1 = pm.lx - lastRow0X < 64;
        const textY = useRow1 ? 31 : 15;
        if (!useRow1) lastRow0X = pm.lx;
        waveSvg.appendChild(
          svgEl("line", {
            x1: pm.px.toFixed(1),
            y1: textY + 4,
            x2: pm.px.toFixed(1),
            y2: botY,
            stroke: pm.col,
            "stroke-opacity": "0.42",
            "stroke-width": 1,
          }),
        );
        const pt = svgEl("text", {
          x: pm.lx.toFixed(1),
          y: textY,
          "text-anchor": "middle",
          fill: pm.col,
          "font-size": "12",
          "font-weight": "600",
        });
        pt.textContent = pm.txt;
        waveSvg.appendChild(pt);
      });

      // Bottom hour labels (00, 06, 12, 18, 24)
      [0, 6, 12, 18, 24].forEach((hr) => {
        const hx = padL + (hr / 24) * plotW;
        const t = svgEl("text", {
          x: hx.toFixed(1),
          y: 158,
          "text-anchor": hr === 0 ? "start" : hr === 24 ? "end" : "middle",
          fill: "#CBD5E1",
          "font-size": "13",
        });
        t.textContent = `${String(hr === 24 ? 24 : hr).padStart(2, "0")}:00`;
        waveSvg.appendChild(t);
      });

      // Scrubber cursor line & dot
      waveCursorLine = svgEl("line", {
        x1: padL,
        y1: topY,
        x2: padL,
        y2: botY,
        stroke: "#E5C57B",
        "stroke-width": 2,
      });
      waveCursorDot = svgEl("circle", {
        cx: padL,
        cy: botY,
        r: 6.5,
        fill: "#0B0E14",
        stroke: "#E5C57B",
        "stroke-width": 2.6,
      });
      waveSvg.appendChild(waveCursorLine);
      waveSvg.appendChild(waveCursorDot);
    }

    function updateReadout() {
      const slot = slotForMinute(selectedMin);
      const isRest = isSlotRestForMode(
        slot,
        restStartMin,
        restEndMin,
        activityMode,
      );
      const cls = classifySlot(slot, isRest);
      const hhmm = minToHHMM(selectedMin);

      clockSvg.setAttribute("aria-valuenow", String(Math.round(selectedMin)));
      centerTimeEl.textContent = hhmm;
      centerPillEl.textContent = cls.label;
      centerPillEl.style.color = cls.tone;
      centerPillEl.style.background = cls.bg;
      centerPillEl.style.border = `1px solid ${cls.border}`;
      centerSubEl.textContent = cls.shortNote;
      resetBtn.classList.toggle("hidden", !isScrubbed);

      waveTimeBadge.textContent = `${hhmm} · ${cls.label}`;

      // Sync wave cursor
      if (waveCursorLine && waveCursorDot && wavePoints.length) {
        const idx = Math.min(
          wavePoints.length - 1,
          Math.max(0, Math.floor((((selectedMin % 1440) + 1440) % 1440) / 10)),
        );
        const pt = wavePoints[idx];
        waveCursorLine.setAttribute("x1", pt.x.toFixed(1));
        waveCursorLine.setAttribute("x2", pt.x.toFixed(1));
        waveCursorDot.setAttribute("cx", pt.x.toFixed(1));
        waveCursorDot.setAttribute("cy", pt.y.toFixed(1));
      }

      drawClockNeedle();

      // Update Saral / Shastra Detail Card
      detailHeading.textContent = `${hhmm} · ${cls.label}${isScrubbed ? "" : " (Right Now)"}`;
      detailScore.textContent = isRest
        ? `Rest Hours · Raw ${slot.raw_pct}/100`
        : `Favorability ${slot.smooth_pct}/100`;
      detailScore.style.color = cls.tone;
      detailScore.style.background = cls.bg;
      detailScore.style.border = `1px solid ${cls.border}`;

      const reasonsStr = (slot.reasons || []).join(", ");
      const cautionsStr = (slot.cautions || []).join(", ");
      const f = slot.flags || {};

      if (register === "saral") {
        if (isRest) {
          detailBody.textContent =
            `Inside your configured Rest Hours (${restPrefs.start} to ${restPrefs.end}). ` +
            `Important waking decisions are usually best planned during active daytime windows. ` +
            `Underlying classical reading: ${slot.hora} Hora (${slot.verdict}, ${slot.raw_pct}/100).`;
        } else if (f.rahu || f.yama || f.vishti) {
          const which = f.rahu
            ? `Rahu Kaal (${lm.rahu_str})`
            : f.yama
              ? "Yamaganda"
              : "Vishti / Bhadra Karana";
          detailBody.textContent = `Better to pause new starts during ${which}. Routine work and quiet preparation are fine; save major launches for an emerald window.`;
        } else if (slot.is_transition) {
          detailBody.textContent =
            `Transitional Sandhi zone near a timing boundary (${slot.hora} Hora). ` +
            (reasonsStr ? `Supportive factors: ${reasonsStr}. ` : "") +
            `Allow a 10 to 15 minute buffer if starting something critical.`;
        } else if (slot.raw_pct >= 60) {
          detailBody.textContent =
            `Supportive window for ${muhuratData.activity_label || "general work"}. ` +
            (reasonsStr
              ? `Backed by ${reasonsStr}.`
              : `${slot.hora} Hora supports steady momentum.`);
        } else {
          detailBody.textContent =
            `Balanced neutral window (${slot.hora} Hora). ` +
            (cautionsStr ? `Minor caution: ${cautionsStr}. ` : "") +
            `Suitable for routine tasks; check the Next Best chip for a stronger green peak.`;
        }
        detailMeta.textContent = `Panchanga: ${slot.tithi} · ${slot.nakshatra} · ${slot.hora} Hora${slot.tarabala ? ` · Personal Tarabala: ${slot.tarabala}` : ""}`;
      } else {
        const extras = [];
        if (f.rahu) extras.push(`Rahu Kaal (${lm.rahu_str})`);
        if (f.abhijit) extras.push(`Abhijit (${lm.abhijit_str})`);
        if (f.brahma) extras.push(`Brahma Muhurta (${lm.brahma_str})`);
        if (slot.tarabala)
          extras.push(
            `Tarabala: ${slot.tarabala} (${slot.tarabala_good ? "Subha" : "Caution"})`,
          );
        if (slot.chandra_good !== null)
          extras.push(
            slot.chandra_good
              ? "Chandra Shuddhi clear"
              : "Chandra Ashtama/4/12 caution",
          );
        detailBody.textContent =
          `Tithi: ${slot.tithi} · Nakshatra: ${slot.nakshatra} (Moon in ${slot.moon_sign}) · Yoga: ${slot.yoga} · Karana: ${slot.karana} · ${slot.hora} Hora.` +
          (isRest
            ? ` [Practical Rest Hours ${restPrefs.start}–${restPrefs.end} active; raw classical score ${slot.raw_pct}/100.]`
            : "");
        detailMeta.textContent =
          (extras.length ? extras.join(" · ") : "") +
          (reasonsStr
            ? (extras.length ? " | " : "") + `Strengths: ${reasonsStr}`
            : "") +
          (cautionsStr ? ` | Cautions: ${cautionsStr}` : "");
      }
    }

    function setSelectedMinute(min) {
      selectedMin = (((Math.round(min / 5) * 5) % 1440) + 1440) % 1440;
      updateReadout();
    }

    // ---- Pointer, Touch & Keyboard Scrubbing on Circular Clock ----
    function minuteFromClockEvent(ev) {
      const rect = clockSvg.getBoundingClientRect();
      const x = ev.clientX - (rect.left + rect.width / 2);
      const y = ev.clientY - (rect.top + rect.height / 2);
      let deg = (Math.atan2(y, x) * 180) / Math.PI;
      // Invert minToRad: deg = (min / 1440) * 360 + 90 => min = ((deg - 90 + 360) % 360) / 360 * 1440
      const norm = (((deg - 90) % 360) + 360) % 360;
      return (norm / 360) * 1440;
    }

    let draggingClock = false;
    clockSvg.addEventListener("pointerdown", (ev) => {
      draggingClock = true;
      isScrubbed = true;
      if (clockSvg.setPointerCapture) {
        try {
          clockSvg.setPointerCapture(ev.pointerId);
        } catch (_) {}
      }
      setSelectedMinute(minuteFromClockEvent(ev));
    });
    clockSvg.addEventListener("pointermove", (ev) => {
      if (!draggingClock) return;
      setSelectedMinute(minuteFromClockEvent(ev));
    });
    const endClockDrag = () => {
      draggingClock = false;
    };
    clockSvg.addEventListener("pointerup", endClockDrag);
    clockSvg.addEventListener("pointercancel", endClockDrag);

    clockSvg.addEventListener("keydown", (ev) => {
      if (ev.key === "ArrowRight" || ev.key === "ArrowUp") {
        ev.preventDefault();
        isScrubbed = true;
        setSelectedMinute(selectedMin + 10);
      } else if (ev.key === "ArrowLeft" || ev.key === "ArrowDown") {
        ev.preventDefault();
        isScrubbed = true;
        setSelectedMinute(selectedMin - 10);
      } else if (ev.key === "Home") {
        ev.preventDefault();
        isScrubbed = false;
        setSelectedMinute(nowMin);
      }
    });

    // ---- Pointer & Touch Scrubbing on Wave SVG ----
    function minuteFromWaveEvent(ev) {
      const rect = waveSvg.getBoundingClientRect();
      const padFracL = 18 / 600;
      const padFracR = 18 / 600;
      const rel = (ev.clientX - rect.left) / Math.max(1, rect.width);
      const frac = Math.max(
        0,
        Math.min(1, (rel - padFracL) / (1 - padFracL - padFracR)),
      );
      return frac * 1430;
    }

    let draggingWave = false;
    waveSvg.addEventListener("pointerdown", (ev) => {
      draggingWave = true;
      isScrubbed = true;
      if (waveSvg.setPointerCapture) {
        try {
          waveSvg.setPointerCapture(ev.pointerId);
        } catch (_) {}
      }
      setSelectedMinute(minuteFromWaveEvent(ev));
    });
    waveSvg.addEventListener("pointermove", (ev) => {
      if (!draggingWave) return;
      setSelectedMinute(minuteFromWaveEvent(ev));
    });
    const endWaveDrag = () => {
      draggingWave = false;
    };
    waveSvg.addEventListener("pointerup", endWaveDrag);
    waveSvg.addEventListener("pointercancel", endWaveDrag);

    resetBtn.addEventListener("click", () => {
      isScrubbed = false;
      setSelectedMinute(nowMin);
    });

    function onRestChange() {
      restPrefs = {
        start: rStart.inp.value || "22:00",
        end: rEnd.inp.value || "06:30",
      };
      restStartMin = hhmmToMin(restPrefs.start, 1320);
      restEndMin = hhmmToMin(restPrefs.end, 390);
      saveRestPrefs(restPrefs.start, restPrefs.end);
      drawClockRing();
      drawWaveSvg();
      updateReadout();
    }
    rStart.inp.addEventListener("change", onRestChange);
    rEnd.inp.addEventListener("change", onRestChange);

    // Initial render
    drawClockRing();
    drawWaveSvg();
    updateReadout();
  }

  /**
   * Compact read-only Mini 24h Horizon Ribbon for the Today tab (Desktop & Mobile).
   * Clicking anywhere opens the full 24h Muhurat Clock tab.
   */
  function renderMiniRibbon(container, muhuratData, onOpenMuhurat) {
    if (!container) return;
    while (container.firstChild) container.removeChild(container.firstChild);
    if (
      !muhuratData ||
      muhuratData.status !== "ok" ||
      !muhuratData.timeline_24h
    )
      return;

    const tl = muhuratData.timeline_24h;
    const slots = tl.slots || [];
    const lm = tl.landmarks || {};
    const nowMin = typeof tl.now_min === "number" ? tl.now_min : 720;
    const activityMode = tl.activity_mode || "daytime";
    const restPrefs = loadRestPrefs();
    const restStartMin = hhmmToMin(restPrefs.start, 1320);
    const restEndMin = hhmmToMin(restPrefs.end, 390);

    const nowIdx = Math.min(
      slots.length - 1,
      Math.max(0, Math.floor(nowMin / 10)),
    );
    const nowSlot = slots[nowIdx] || slots[0];
    const nowIsRest = isSlotRestForMode(
      nowSlot,
      restStartMin,
      restEndMin,
      activityMode,
    );
    const cls = classifySlot(nowSlot, nowIsRest);

    const card = document.createElement("button");
    card.type = "button";
    card.className =
      "w-full text-left rounded-2xl p-4 space-y-2.5 cursor-pointer";
    card.style.background = "rgba(14, 19, 29, 0.78)";
    card.style.border = "1px solid rgba(229, 197, 123, 0.28)";
    card.style.color = "var(--ink, #F3EFE6)";
    if (typeof onOpenMuhurat === "function") {
      card.addEventListener("click", onOpenMuhurat);
    }

    const head = document.createElement("div");
    head.className = "flex items-center justify-between gap-2";
    const left = document.createElement("div");
    left.className = "text-xs font-semibold uppercase tracking-wider";
    left.style.color = "#E5C57B";
    left.textContent = "24 Hour Muhurat Spectrum";
    const right = document.createElement("span");
    right.className = "text-xs font-semibold px-2.5 py-0.5 rounded-full";
    right.style.color = cls.tone;
    right.style.background = cls.bg;
    right.style.border = `1px solid ${cls.border}`;
    right.textContent = `Now: ${cls.label}`;
    head.appendChild(left);
    head.appendChild(right);

    const barWrap = document.createElement("div");
    barWrap.className = "relative w-full rounded-full overflow-hidden";
    barWrap.style.height = "16px";
    barWrap.style.border = "1px solid rgba(255,255,255,0.12)";

    // Build smooth horizontal CSS linear-gradient across 24 hours
    const stops = [];
    for (let i = 0; i < slots.length; i += 2) {
      const s = slots[i];
      const isR = isSlotRestForMode(s, restStartMin, restEndMin, activityMode);
      const col = slotDisplayColor(s.smooth_pct, isR);
      const pctPos = ((i / (slots.length - 1)) * 100).toFixed(1);
      stops.push(`${col} ${pctPos}%`);
    }
    barWrap.style.background = `linear-gradient(90deg, ${stops.join(", ")})`;

    // Live Now indicator pin
    const pin = document.createElement("span");
    pin.style.position = "absolute";
    pin.style.top = "1px";
    pin.style.bottom = "1px";
    pin.style.left = `calc(${((nowMin / 1440) * 100).toFixed(1)}% - 3px)`;
    pin.style.width = "6px";
    pin.style.borderRadius = "999px";
    pin.style.background = "#FFFFFF";
    pin.style.boxShadow = "0 0 8px rgba(255,255,255,0.9)";
    barWrap.appendChild(pin);

    const foot = document.createElement("div");
    foot.className = "flex items-center justify-between text-xs";
    foot.style.color = "var(--ink-muted, #B8C4D6)";
    const fLeft = document.createElement("span");
    fLeft.textContent = `00:00 · Sunrise ${lm.sunrise_str || "—"} · 12:00 · Sunset ${lm.sunset_str || "—"}`;
    const fRight = document.createElement("span");
    fRight.style.color = "#E5C57B";
    fRight.style.fontWeight = "600";
    fRight.textContent = "Open 24h Clock →";
    foot.appendChild(fLeft);
    foot.appendChild(fRight);

    card.appendChild(head);
    card.appendChild(barWrap);
    card.appendChild(foot);
    container.appendChild(card);
  }

  global.GajkesariMuhuratClock = {
    mount: mountWidget,
    renderMiniRibbon,
    loadRestPrefs,
    saveRestPrefs,
    slotDisplayColor,
    isMinuteInRest,
  };
})(window);
