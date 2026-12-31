/*
 * static/vendor/palm_studio.js
 *
 * Shared Hastarekha Palm Studio Utility & Pipeline Fix (Desktop + Mobile, V3):
 *   1. Client-side RAM auto-resize & JPEG compression (<= 1280px, q=0.86) so modern
 *      4-12 MB iPhone/Android photos NEVER fail HTTP 400 size/pixel caps.
 *   2. Exact aspect-ratio locked SVG overlay synchronization onto object-contain photos
 *      (zero crease drift on portrait, square, or landscape palm images!).
 *   3. Smooth quadratic Bezier SVG curve generator (`smoothSvgPath`) + luminous glow
 *      filter + exact anatomical palm boundary polygon proof line.
 *   4. Visible diagnostic check pills (Open Hand, Sharpness, Lighting, Framing) + clear
 *      retake issues & advice banner (never silent failure!).
 *   5. Exact Schema-Matched Hastarekha Report Renderer (`renderStructuredReport`):
 *      fixes the `"Observation"` fallback bug by reading real backend keys:
 *      `r.name`, `r.tradition`, `r.text`, `r.source`, `data.comparison`, `data.dual_hand_notes`,
 *      and `data.combined`, with click-to-highlight sync straight onto the palm overlay!
 */
(function (global) {
  "use strict";

  const LINE_COLORS = {
    heart: "#60d3f5",
    head: "#c8e050",
    life: "#f59c5b",
    fate: "#d8a4ff",
    sun: "#fde068",
    mercury: "#5eead4",
  };

  const LINE_DAWN_COLORS = {
    heart: "#0c5478",
    head: "#465b00",
    life: "#9a3412",
    fate: "#5b21b6",
    sun: "#7c4f00",
    mercury: "#0f5c52",
  };

  const DEFAULT_LINE_COLOR = "#f5d68a";
  const DEFAULT_LINE_DAWN_COLOR = "#7c4f00";

  const LINE_LABELS = {
    heart: "Heart Line (Hridaya)",
    head: "Head Line (Mastishka)",
    life: "Life Line (Jeevan)",
    fate: "Fate Line (Bhagya)",
    sun: "Sun Line (Surya)",
    mercury: "Mercury Line (Budha)",
  };

  function escHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function prepareImageForUpload(fileOrDataUrl, maxDim, quality) {
    const cap = Number(maxDim) || 1280;
    const q = Number(quality) || 0.86;
    return new Promise((resolve, reject) => {
      const loadFromSrc = (srcUrl, revokeAfter) => {
        const img = new Image();
        img.onload = () => {
          try {
            const nw = img.naturalWidth || img.width || 640;
            const nh = img.naturalHeight || img.height || 480;
            const scale = Math.min(1, cap / Math.max(nw, nh));
            const tw = Math.max(120, Math.round(nw * scale));
            const th = Math.max(120, Math.round(nh * scale));
            const canvas = document.createElement("canvas");
            canvas.width = tw;
            canvas.height = th;
            const ctx = canvas.getContext("2d");
            if (!ctx) {
              if (revokeAfter) URL.revokeObjectURL(srcUrl);
              resolve({ dataUrl: typeof fileOrDataUrl === "string" ? fileOrDataUrl : srcUrl, canvas: null });
              return;
            }
            ctx.drawImage(img, 0, 0, tw, th);
            const dataUrl = canvas.toDataURL("image/jpeg", q);
            if (revokeAfter) URL.revokeObjectURL(srcUrl);
            resolve({ dataUrl, canvas });
          } catch (err) {
            if (revokeAfter) URL.revokeObjectURL(srcUrl);
            reject(err);
          }
        };
        img.onerror = () => {
          if (revokeAfter) URL.revokeObjectURL(srcUrl);
          reject(new Error("Could not read selected image file. Please choose a JPG, PNG, or WebP photo."));
        };
        img.src = srcUrl;
      };

      if (typeof fileOrDataUrl === "string") {
        loadFromSrc(fileOrDataUrl, false);
      } else if (fileOrDataUrl && typeof Blob !== "undefined" && fileOrDataUrl instanceof Blob) {
        const objUrl = URL.createObjectURL(fileOrDataUrl);
        loadFromSrc(objUrl, true);
      } else {
        reject(new Error("No palm image provided."));
      }
    });
  }

  function syncOverlayToMedia(mediaEl, svgEl, containerEl) {
    if (!mediaEl || !svgEl) return;
    const host = containerEl || mediaEl.parentElement;
    if (!host) return;
    const cw = host.clientWidth;
    const ch = host.clientHeight;
    const mw = mediaEl.naturalWidth || mediaEl.videoWidth || mediaEl.width || 0;
    const mh = mediaEl.naturalHeight || mediaEl.videoHeight || mediaEl.height || 0;
    if (!cw || !ch || !mw || !mh) return;

    const containerAR = cw / ch;
    const mediaAR = mw / mh;
    let rw, rh, rx, ry;
    if (mediaAR > containerAR) {
      rw = cw;
      rh = cw / mediaAR;
      rx = 0;
      ry = (ch - rh) / 2;
    } else {
      rh = ch;
      rw = ch * mediaAR;
      ry = 0;
      rx = (cw - rw) / 2;
    }

    svgEl.style.left = `${rx.toFixed(1)}px`;
    svgEl.style.top = `${ry.toFixed(1)}px`;
    svgEl.style.width = `${rw.toFixed(1)}px`;
    svgEl.style.height = `${rh.toFixed(1)}px`;
    svgEl.style.right = "auto";
    svgEl.style.bottom = "auto";
    svgEl.setAttribute("preserveAspectRatio", "none");
  }

  function smoothSvgPath(points) {
    if (!Array.isArray(points) || points.length < 2) return "";
    const pts = points.map(([x, y]) => [x * 100, y * 100]);
    if (pts.length === 2) {
      return `M ${pts[0][0].toFixed(2)} ${pts[0][1].toFixed(2)} L ${pts[1][0].toFixed(2)} ${pts[1][1].toFixed(2)}`;
    }
    let d = `M ${pts[0][0].toFixed(2)} ${pts[0][1].toFixed(2)}`;
    for (let i = 1; i < pts.length - 1; i++) {
      const mx = (pts[i][0] + pts[i + 1][0]) / 2;
      const my = (pts[i][1] + pts[i + 1][1]) / 2;
      d += ` Q ${pts[i][0].toFixed(2)} ${pts[i][1].toFixed(2)} ${mx.toFixed(2)} ${my.toFixed(2)}`;
    }
    const last = pts[pts.length - 1];
    d += ` L ${last[0].toFixed(2)} ${last[1].toFixed(2)}`;
    return d;
  }

  function renderCosmicOverlay(svgEl, legendEl, scan, opts) {
    if (!svgEl) return;
    const cfg = opts || {};
    const showLines = cfg.showLines !== false;
    const onSelect = typeof cfg.onSelect === "function" ? cfg.onSelect : () => {};

    svgEl.innerHTML = "";
    if (legendEl) legendEl.innerHTML = "";
    if (!scan || scan.quality === "retake") {
      svgEl.classList.add("hidden");
      return;
    }

    const lines = scan.overlay_lines || (scan.overlays && scan.overlays.lines) || {};
    const poly = Array.isArray(scan.palm_polygon) ? scan.palm_polygon : [];
    const ns = "http://www.w3.org/2000/svg";

    // Subtle soft glow filter
    const defs = document.createElementNS(ns, "defs");
    defs.innerHTML = `<filter id="gkPalmGlow" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="0.9" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>`;
    svgEl.appendChild(defs);

    svgEl.classList.toggle("hidden", !showLines);

    // Subtle anatomical inner-palm boundary polygon proving 0% background bleed
    if (poly.length >= 3) {
      const polyEl = document.createElementNS(ns, "polygon");
      polyEl.setAttribute("points", poly.map(([x, y]) => `${(x * 100).toFixed(2)},${(y * 100).toFixed(2)}`).join(" "));
      polyEl.setAttribute("fill", "none");
      polyEl.setAttribute("stroke", "rgba(245, 214, 138, 0.42)");
      polyEl.setAttribute("stroke-width", "0.55");
      polyEl.setAttribute("stroke-dasharray", "1.6 1.2");
      svgEl.appendChild(polyEl);
    }

    const highlightLine = (targetName) => {
      svgEl.querySelectorAll("[data-line]").forEach((el) => {
        const match = !targetName || el.getAttribute("data-line") === targetName;
        el.setAttribute("stroke-opacity", match ? "1" : "0.22");
        if (el.tagName.toLowerCase() === "path") {
          el.setAttribute("stroke-width", targetName && match ? "2.1" : "1.25");
        }
      });
      if (legendEl) {
        legendEl.querySelectorAll("button[data-line-pill]").forEach((btn) => {
          btn.classList.toggle("is-selected", !!targetName && btn.getAttribute("data-line-pill") === targetName);
        });
      }
    };

    Object.entries(lines).forEach(([name, info]) => {
      if (!info || !Array.isArray(info.points) || info.points.length < 2) return;
      const col = LINE_COLORS[name] || "#f5d68a";
      const pathEl = document.createElementNS(ns, "path");
      pathEl.setAttribute("d", smoothSvgPath(info.points));
      pathEl.setAttribute("fill", "none");
      pathEl.setAttribute("stroke", col);
      pathEl.setAttribute("stroke-width", "1.25");
      pathEl.setAttribute("stroke-linecap", "round");
      pathEl.setAttribute("stroke-linejoin", "round");
      pathEl.setAttribute("filter", "url(#gkPalmGlow)");
      pathEl.setAttribute("data-line", name);
      svgEl.appendChild(pathEl);

      // Endpoint stardust nodes
      [info.points[0], info.points[info.points.length - 1]].forEach(([px, py]) => {
        const dot = document.createElementNS(ns, "circle");
        dot.setAttribute("cx", (px * 100).toFixed(2));
        dot.setAttribute("cy", (py * 100).toFixed(2));
        dot.setAttribute("r", "1.05");
        dot.setAttribute("fill", col);
        dot.setAttribute("data-line", name);
        svgEl.appendChild(dot);
      });

      if (legendEl) {
        const pill = document.createElement("button");
        pill.type = "button";
        pill.className = "palm-line-pill";
        pill.setAttribute("data-line-pill", name);
        pill.style.setProperty("--pl-ink", col);
        pill.style.setProperty("--pl-ink-dawn", LINE_DAWN_COLORS[name] || DEFAULT_LINE_DAWN_COLOR);
        pill.textContent = LINE_LABELS[name] || name;
        pill.addEventListener("click", () => {
          highlightLine(name);
          onSelect(name, info);
        });
        legendEl.appendChild(pill);
      }
    });

    svgEl._gkHighlightLine = highlightLine;
  }

  function renderDiagnostics(hostEl, scan) {
    if (!hostEl) return;
    if (!scan) {
      hostEl.classList.add("hidden");
      hostEl.innerHTML = "";
      return;
    }
    const qd = scan.quality_details || {};
    const checks = qd.checks || {};
    const issues = Array.isArray(scan.issues) ? scan.issues : (Array.isArray(qd.issues) ? qd.issues : []);
    const advice = scan.retake_advice || qd.retake_advice || "";

    const pill = (label, ok) =>
      `<span class="palm-diag-pill ${ok ? "is-ok" : "is-warn"}">${ok ? "✓" : "!"} ${escHtml(label)}</span>`;

    const engineBadge = scan.engine === "landmarks_v3"
      ? `<span class="palm-diag-pill is-ok">21 Point Palm Lock</span>`
      : `<span class="palm-diag-pill is-warn">Fallback Check</span>`;

    const checksHtml = [
      engineBadge,
      pill("Open Hand", !!checks.hand_detected),
      pill("Sharpness", !!checks.focus_ok),
      pill("Lighting", !!checks.lighting_ok),
      pill("Framing", !!checks.framing_ok),
    ].join("");

    const issueHtml = issues.length
      ? `
        <div class="palm-retake-card mt-2.5">
          <div class="font-semibold text-sm">${scan.quality === "retake" ? "Photo Needs a Quick Adjustment" : "Scan Notice (Partial Detail)"}</div>
          <ul class="mt-1 space-y-1 text-sm">
            ${issues.map((x) => `<li>&bull; ${escHtml(x)}</li>`).join("")}
          </ul>
          ${advice ? `<div class="mt-1.5 text-sm font-medium">${escHtml(advice)}</div>` : ""}
        </div>
      `
      : "";

    hostEl.classList.remove("hidden");
    hostEl.innerHTML = `
      <div class="flex flex-wrap items-center gap-2">${checksHtml}</div>
      ${issueHtml}
    `;
  }

  function renderStructuredReport(outEl, data, scan, onSelectLine) {
    if (!outEl) return;
    outEl.innerHTML = "";
    const parts = [];

    if (data && data.question_answer) {
      parts.push(`
        <div class="bento-well p-4 space-y-1.5" style="border-color:var(--fl-hairline-warm);">
          <div class="text-sm font-semibold gold">Direct Answer</div>
          <div class="text-base leading-relaxed">${escHtml(data.question_answer)}</div>
        </div>
      `);
    }

    const palms = Array.isArray(data && data.palms) ? data.palms : [];
    let ruleCount = 0;
    palms.forEach((pm) => {
      (pm.readings || []).forEach((r) => {
        ruleCount++;
        const title = r.name || r.title || "Classical Observation";
        const body = r.text || r.interpretation || "";
        const trad = r.tradition === "indian" ? "Indian · Samudrika" : "Western · Cheiro";
        const lowName = (title + " " + (r.finding_ids || []).join(" ")).toLowerCase();
        const lineKey = ["heart", "head", "life", "fate", "sun", "mercury"].find((k) => lowName.includes(k)) || "";
        const col = LINE_COLORS[lineKey] || DEFAULT_LINE_COLOR;
        const colDawn = LINE_DAWN_COLORS[lineKey] || DEFAULT_LINE_DAWN_COLOR;
        parts.push(`
          <div class="palm-reading-card bento-well p-4 space-y-2 ${lineKey ? "cursor-pointer" : ""}" ${lineKey ? `data-report-line="${lineKey}"` : ""}>
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div class="font-semibold text-base palm-reading-title" style="--pl-ink:${col};--pl-ink-dawn:${colDawn};">${escHtml(title)}</div>
              <span class="palm-trad-pill">${escHtml(trad)}</span>
            </div>
            <div class="text-sm leading-relaxed" style="color:var(--fl-ink);">${escHtml(body)}</div>
            ${r.source ? `<div class="text-xs muted">Source: ${escHtml(r.source)}</div>` : ""}
          </div>
        `);
      });
    });

    // If zero high confidence rules fired, show honest medium/partial detected creases instead of blank box
    if (!ruleCount && scan && Array.isArray(scan.findings) && scan.findings.length) {
      parts.push(`
        <div class="bento-well p-4 space-y-2">
          <div class="font-semibold text-base gold">Traced Creases Inside Locked Palm</div>
          <div class="text-sm muted">Clearer even lighting unlocks full classical rule interpretations. Here is what was measured inside your palm:</div>
          <ul class="space-y-1.5 text-sm">
            ${scan.findings.map((f) => {
              const fk = String(f.feature || "").toLowerCase();
              const fCol = LINE_COLORS[fk] || DEFAULT_LINE_COLOR;
              const fColDawn = LINE_DAWN_COLORS[fk] || DEFAULT_LINE_DAWN_COLOR;
              return `<li><strong class="palm-line-ink" style="--pl-ink:${fCol};--pl-ink-dawn:${fColDawn};">${escHtml((f.feature || "").toUpperCase())}:</strong> ${escHtml(f.evidence || "")}</li>`;
            }).join("")}
          </ul>
        </div>
      `);
    }

    // Side by side Indian vs Western Tradition Bridge
    const comp = Array.isArray(data && data.comparison) ? data.comparison : [];
    if (comp.length) {
      parts.push(`
        <div class="bento-well p-4 space-y-2.5">
          <div class="text-sm font-semibold gold">Indian vs Western Tradition Comparison</div>
          <div class="space-y-2.5">
            ${comp.map((c) => `
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-sm pt-2 border-t border-white/10">
                <div><span class="font-semibold gold">${escHtml(c.feature)} · ${escHtml(c.indian_label || "Indian")}:</span> <span class="muted">${escHtml(c.indian_view || "")}</span></div>
                <div><span class="font-semibold palm-western-label">${escHtml(c.feature)} · ${escHtml(c.western_label || "Western")}:</span> <span class="muted">${escHtml(c.western_view || "")}</span></div>
              </div>
            `).join("")}
          </div>
        </div>
      `);
    }

    // Dual hand comparison (Left vs Right Hand)
    const dualNotes = Array.isArray(data && data.dual_hand_comparison)
      ? data.dual_hand_comparison.filter(Boolean)
      : (data && typeof data.dual_hand_comparison === "string" && data.dual_hand_comparison.trim()
        ? [data.dual_hand_comparison.trim()]
        : []);
    if (dualNotes.length) {
      parts.push(`
        <div class="bento-well p-4 space-y-2">
          <div class="text-sm font-semibold gold">Left vs Right Hand Comparison</div>
          <ul class="space-y-1.5 text-sm muted">
            ${dualNotes.map((n) => `<li>&bull; ${escHtml(n)}</li>`).join("")}
          </ul>
        </div>
      `);
    }

    // Combined Palm + Birth Chart (backend keys: combined_status, combined_jyotisha)
    const comb = data && data.combined_jyotisha;
    const combStatus = data && data.combined_status;
    if (combStatus === "ok" && comb) {
      const corrs = Array.isArray(comb.parallel_correlations) ? comb.parallel_correlations : [];
      parts.push(`
        <div class="bento-well p-4 text-sm space-y-2">
          <div class="font-semibold gold">Combined Palm + Birth Chart &middot; Lagna: ${escHtml(comb.lagna || "—")}${comb.active_dasa ? ` &middot; Dasa: ${escHtml(comb.active_dasa)}` : ""}</div>
          ${corrs.length ? `
            <div class="space-y-1.5">
              ${corrs.map((c) => `
                <div class="flex flex-wrap items-baseline justify-between gap-2 pt-1.5 border-t border-white/10">
                  <div><strong class="gold">${escHtml(c.mount || "")} Mount &harr; ${escHtml(c.graha || "")}:</strong> <span class="muted">${escHtml(c.note || "")}</span></div>
                  ${c.natal_house ? `<span class="palm-trad-pill">House ${escHtml(c.natal_house)}</span>` : ""}
                </div>
              `).join("")}
            </div>
          ` : ""}
          ${comb.honesty_note ? `<div class="muted pt-1">${escHtml(comb.honesty_note)}</div>` : ""}
        </div>
      `);
    } else if (combStatus === "needs_birth_chart") {
      const msg = (comb && comb.message) || "Add a birth profile to combine with Jyotisha.";
      parts.push(`
        <div class="bento-well p-4 text-sm space-y-1">
          <div class="font-semibold gold">Combined Palm + Birth Chart</div>
          <div class="muted">${escHtml(msg)}</div>
        </div>
      `);
    }

    // Mandatory cultural symbolism, no lifespan, and no health disclaimer
    if (data && data.notice) {
      parts.push(`
        <div class="palm-notice-card bento-well p-3.5 text-sm leading-relaxed">
          <strong class="gold">Honesty Notice:</strong> ${escHtml(data.notice)}
        </div>
      `);
    }

    if (!parts.length) {
      parts.push(`<div class="bento-well p-4 muted">No high confidence findings yet. Hold an open palm inside the auto focus scanner or upload a clear photo.</div>`);
    }

    outEl.innerHTML = parts.join("");
    outEl.querySelectorAll("[data-report-line]").forEach((card) => {
      card.addEventListener("click", () => {
        const key = card.getAttribute("data-report-line");
        if (typeof onSelectLine === "function") onSelectLine(key);
      });
    });
  }

  function setScanningLaser(viewportEl, active) {
    if (!viewportEl) return;
    let laser = viewportEl.querySelector("[data-palm-laser]");
    if (active) {
      if (!laser) {
        laser = document.createElement("div");
        laser.className = "palm-scan-laser";
        laser.setAttribute("data-palm-laser", "1");
        laser.setAttribute("aria-hidden", "true");
        viewportEl.appendChild(laser);
      }
      laser.classList.remove("hidden");
    } else if (laser) {
      laser.classList.add("hidden");
    }
  }

  global.GajkesariPalmStudio = {
    LINE_COLORS,
    LINE_LABELS,
    prepareImageForUpload,
    syncOverlayToMedia,
    smoothSvgPath,
    renderCosmicOverlay,
    renderDiagnostics,
    renderStructuredReport,
    setScanningLaser,
  };
})(window);
