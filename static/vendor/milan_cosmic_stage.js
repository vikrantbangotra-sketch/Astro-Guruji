/*
 * static/vendor/milan_cosmic_stage.js
 *
 * Borderless Cosmic Solar-Lunar Hand Union Stage for Kundali Milan.
 * Inspired by:
 *   1. Solar Gold vs Lunar Ice-Cyan Stardust Point-Cloud Hands reaching across obsidian void
 *   2. Organic Golden Hand meeting Polygonal Constellation Wireframe Hand over antique gold astrolabe
 *   3. Dreamy slow-motion magnetic glide, fingertip touch, white-gold fusion bloom & swirling plasma torus
 *
 * Lightweight GPU-friendly HTML5 Canvas 2D with zero external dependencies,
 * Dawn/Midnight theme awareness, and automatic prefers-reduced-motion support.
 */
(function (global) {
  "use strict";

  function reducedMotion() {
    try {
      return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
    } catch (_) {
      return false;
    }
  }

  function isDawn() {
    return document.documentElement.getAttribute("data-sanctum-theme") === "dawn";
  }

  // Stylized reaching hand polyline silhouette in normalized local coordinates (0..1 width, -0.5..0.5 height)
  // Tip of extended index/middle reaches x = 1.0, y = 0.0
  const HAND_CONTOUR = [
    [0.02, 0.24], [0.22, 0.20], [0.40, 0.16], [0.56, 0.12],
    [0.72, 0.09], [0.88, 0.04], [1.00, 0.00], // Extended reaching index fingertip
    [0.86, -0.05], [0.70, -0.06],
    [0.92, -0.14], [0.74, -0.16], [0.58, -0.14], // Middle finger arc
    [0.80, -0.25], [0.60, -0.24], [0.46, -0.20], // Ring finger
    [0.64, -0.32], [0.44, -0.28], [0.30, -0.21], // Little finger
    [0.14, -0.19], [0.02, -0.16],
  ];

  // Inner wireframe triangles for Groom's Lunar Cyan constellation hand
  const CONSTELLATION_EDGES = [
    [0, 2], [2, 4], [4, 6], [1, 3], [3, 5], [5, 6],
    [2, 9], [4, 9], [5, 9], [4, 12], [3, 12], [2, 15],
    [1, 17], [0, 19], [19, 17], [17, 14], [14, 11], [11, 8], [8, 6],
    [3, 18], [5, 11], [7, 9], [10, 12], [13, 15],
  ];

  function createStage(hostEl) {
    if (!hostEl) return null;
    hostEl.innerHTML = "";
    const wrap = document.createElement("div");
    wrap.className = "milan-cosmic-stage-wrap";
    wrap.setAttribute("aria-hidden", "true");

    const canvas = document.createElement("canvas");
    canvas.className = "milan-cosmic-stage-canvas";
    wrap.appendChild(canvas);
    hostEl.appendChild(wrap);

    const ctx = canvas.getContext("2d");
    if (!ctx) return null;

    // Generate deterministic stardust particles around the Solar Gold hand contour
    const dust = [];
    for (let i = 0; i < 150; i++) {
      const seg = i % (HAND_CONTOUR.length - 1);
      const t = ((i * 37) % 100) / 100;
      const a = HAND_CONTOUR[seg];
      const b = HAND_CONTOUR[seg + 1];
      const jitterX = (((i * 53) % 100) / 100 - 0.5) * 0.08;
      const jitterY = (((i * 71) % 100) / 100 - 0.5) * 0.09;
      dust.push({
        lx: a[0] + (b[0] - a[0]) * t + jitterX,
        ly: a[1] + (b[1] - a[1]) * t + jitterY,
        r: 0.9 + ((i * 19) % 10) * 0.22,
        phase: (i * 0.41) % (Math.PI * 2),
        side: i < 110 ? "gold" : "cyan",
      });
    }

    // Ambient floating stardust motes across the astrolabe void
    const ambient = [];
    for (let i = 0; i < 42; i++) {
      ambient.push({
        x: ((i * 29 + 7) % 100) / 100,
        y: ((i * 43 + 13) % 100) / 100,
        r: 0.7 + (i % 4) * 0.42,
        vx: (((i % 7) - 3) * 0.00018),
        vy: (((i % 5) - 2) * 0.00014),
        phase: i * 0.63,
        gold: i % 2 === 0,
      });
    }

    let rafId = 0;
    let width = 640;
    let height = 210;
    let dpr = Math.min(window.devicePixelRatio || 1, 2);
    let hoverSide = null; // "bride" | "groom" | null
    let mode = "idle";    // "idle" | "uniting" | "resonating"
    let modeStart = performance.now();
    let scoreRatio = 0.75; // 0..1 affects final plasma resonance hue & tightness

    function resize() {
      const rect = wrap.getBoundingClientRect();
      width = Math.max(280, Math.round(rect.width || 640));
      height = Math.max(150, Math.round(rect.height || 200));
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    resize();

    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(resize) : null;
    if (ro) ro.observe(wrap);

    function drawAstrolabe(cx, cy, baseR, t, dawn, glowBoost) {
      const goldStroke = dawn ? "rgba(154, 96, 22, " : "rgba(218, 176, 104, ";
      ctx.save();
      ctx.translate(cx, cy);

      // Outer graduated ring
      ctx.save();
      ctx.rotate(t * 0.09);
      ctx.strokeStyle = goldStroke + (0.26 + glowBoost * 0.25) + ")";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.arc(0, 0, baseR, 0, Math.PI * 2);
      ctx.stroke();

      for (let i = 0; i < 36; i++) {
        const ang = (i * Math.PI * 2) / 36;
        const r1 = i % 3 === 0 ? baseR - 7 : baseR - 3.5;
        ctx.beginPath();
        ctx.moveTo(Math.cos(ang) * r1, Math.sin(ang) * r1);
        ctx.lineTo(Math.cos(ang) * baseR, Math.sin(ang) * baseR);
        ctx.stroke();
      }
      ctx.restore();

      // Counter-rotating sacred inner mandala ring
      ctx.save();
      ctx.rotate(-t * 0.14);
      ctx.strokeStyle = goldStroke + (0.22 + glowBoost * 0.22) + ")";
      ctx.setLineDash([3, 5]);
      ctx.beginPath();
      ctx.arc(0, 0, baseR * 0.72, 0, Math.PI * 2);
      ctx.stroke();
      ctx.setLineDash([]);

      for (let i = 0; i < 12; i++) {
        const ang = (i * Math.PI * 2) / 12;
        ctx.beginPath();
        ctx.moveTo(Math.cos(ang) * baseR * 0.34, Math.sin(ang) * baseR * 0.34);
        ctx.lineTo(Math.cos(ang) * baseR * 0.72, Math.sin(ang) * baseR * 0.72);
        ctx.stroke();
      }
      ctx.restore();
      ctx.restore();
    }

    function drawFrame(now) {
      const t = now * 0.001;
      const dawn = isDawn();
      ctx.clearRect(0, 0, width, height);

      const cx = width * 0.5;
      const cy = height * 0.52;
      const handSpan = Math.min(width * 0.39, 250);
      const handScaleY = Math.min(height * 0.62, 130);
      const astroR = Math.min(height * 0.44, 86);

      // Compute magnetic approach progress (0 = poised apart, 1 = fingertips kissing at center)
      let approach = 0.22 + Math.sin(t * 0.85) * 0.06;
      let sparkIntensity = 0.18 + Math.sin(t * 1.4) * 0.08;
      let torusRadius = 0;

      if (mode === "uniting") {
        const elapsed = (now - modeStart) / 1000;
        const p = Math.min(1, elapsed / 1.45);
        // Smooth cubic ease in-out
        const eased = p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2;
        approach = 0.22 + eased * 0.78;
        if (elapsed >= 0.95) {
          const sp = Math.min(1, (elapsed - 0.95) / 0.65);
          sparkIntensity = 0.35 + Math.sin(sp * Math.PI) * 0.95;
          torusRadius = astroR * (0.28 + sp * 0.88);
        }
        if (elapsed >= 2.2) {
          mode = "resonating";
          modeStart = now;
        }
      } else if (mode === "resonating") {
        const breathe = Math.sin(t * 1.15) * 0.045;
        approach = 0.82 + scoreRatio * 0.14 + breathe;
        sparkIntensity = 0.52 + scoreRatio * 0.36 + Math.sin(t * 2.1) * 0.12;
        torusRadius = astroR * (0.72 + Math.sin(t * 1.1) * 0.05);
      }

      const gapPx = (1 - approach) * Math.min(width * 0.14, 72) + 4;
      const leftTipX = cx - gapPx;
      const rightTipX = cx + gapPx;

      // 1. Atmospheric Solar Gold (left) & Lunar Cyan (right) volumetric nebula wash
      const leftWash = ctx.createRadialGradient(cx - handSpan * 0.55, cy, 4, cx - handSpan * 0.55, cy, handSpan * 0.95);
      leftWash.addColorStop(0, dawn ? "rgba(196, 114, 24, 0.18)" : "rgba(232, 168, 90, 0.20)");
      leftWash.addColorStop(1, "rgba(0, 0, 0, 0)");
      ctx.fillStyle = leftWash;
      ctx.fillRect(0, 0, width, height);

      const rightWash = ctx.createRadialGradient(cx + handSpan * 0.55, cy, 4, cx + handSpan * 0.55, cy, handSpan * 0.95);
      rightWash.addColorStop(0, dawn ? "rgba(28, 116, 168, 0.15)" : "rgba(56, 189, 248, 0.18)");
      rightWash.addColorStop(1, "rgba(0, 0, 0, 0)");
      ctx.fillStyle = rightWash;
      ctx.fillRect(0, 0, width, height);

      // 2. Center Antique Gold Celestial Astrolabe
      drawAstrolabe(cx, cy, astroR, t, dawn, sparkIntensity * 0.65);

      // 3. Ambient floating stardust motes
      for (let i = 0; i < ambient.length; i++) {
        const m = ambient[i];
        const px = ((m.x + t * m.vx * 18) % 1 + 1) % 1 * width;
        const py = ((m.y + t * m.vy * 18) % 1 + 1) % 1 * height;
        const alpha = 0.22 + 0.35 * (0.5 + 0.5 * Math.sin(t * 1.9 + m.phase));
        ctx.fillStyle = m.gold
          ? (dawn ? `rgba(176,104,20,${alpha})` : `rgba(253,230,176,${alpha})`)
          : (dawn ? `rgba(28,116,168,${alpha})` : `rgba(125,211,252,${alpha})`);
        ctx.beginPath();
        ctx.arc(px, py, m.r, 0, Math.PI * 2);
        ctx.fill();
      }

      // 4. LEFT HAND — Bride Kanya (Warm Solar Gold Organic Stardust Hand)
      const brideBoost = hoverSide === "bride" ? 1.35 : 1.0;
      const goldPts = HAND_CONTOUR.map(([lx, ly]) => [
        leftTipX - (1 - lx) * handSpan,
        cy + ly * handScaleY + Math.sin(t * 1.1 + lx * 3) * 1.6,
      ]);

      ctx.save();
      ctx.beginPath();
      goldPts.forEach(([x, y], idx) => (idx === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y)));
      ctx.strokeStyle = dawn
        ? `rgba(184, 96, 20, ${Math.min(1, 0.52 * brideBoost)})`
        : `rgba(253, 230, 176, ${Math.min(1, 0.56 * brideBoost)})`;
      ctx.lineWidth = 1.6;
      ctx.shadowColor = dawn ? "rgba(184, 96, 20, 0.45)" : "rgba(244, 184, 96, 0.85)";
      ctx.shadowBlur = 12 * brideBoost;
      ctx.stroke();

      // Golden internal energy vein trails
      ctx.strokeStyle = dawn ? "rgba(202, 118, 28, 0.42)" : "rgba(232, 168, 90, 0.48)";
      ctx.lineWidth = 1.1;
      for (let v = 0; v < 3; v++) {
        ctx.beginPath();
        ctx.moveTo(leftTipX - handSpan * 0.92, cy + (v - 1) * 14);
        ctx.quadraticCurveTo(leftTipX - handSpan * 0.45, cy + (v - 1) * 8, leftTipX - (v * 14), cy - v * 12);
        ctx.stroke();
      }

      // Solar stardust point-cloud rim particles
      for (let i = 0; i < dust.length; i++) {
        const d = dust[i];
        if (d.side !== "gold") continue;
        const px = leftTipX - (1 - d.lx) * handSpan + Math.cos(t * 1.4 + d.phase) * 1.8;
        const py = cy + d.ly * handScaleY + Math.sin(t * 1.7 + d.phase) * 1.8;
        const tw = 0.35 + 0.65 * (0.5 + 0.5 * Math.sin(t * 2.6 + d.phase));
        ctx.fillStyle = dawn
          ? `rgba(176, 88, 16, ${Math.min(1, tw * 0.78 * brideBoost)})`
          : `rgba(253, 230, 176, ${Math.min(1, tw * 0.88 * brideBoost)})`;
        ctx.beginPath();
        ctx.arc(px, py, d.r, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();

      // 5. RIGHT HAND — Groom Vara (Cool Lunar Ice-Cyan Constellation Wireframe Hand)
      const groomBoost = hoverSide === "groom" ? 1.35 : 1.0;
      const cyanPts = HAND_CONTOUR.map(([lx, ly]) => [
        rightTipX + (1 - lx) * handSpan,
        cy - ly * handScaleY + Math.cos(t * 1.1 + lx * 3) * 1.6,
      ]);

      ctx.save();
      ctx.strokeStyle = dawn
        ? `rgba(20, 108, 160, ${Math.min(1, 0.48 * groomBoost)})`
        : `rgba(125, 211, 252, ${Math.min(1, 0.56 * groomBoost)})`;
      ctx.lineWidth = 1.25;
      ctx.shadowColor = dawn ? "rgba(20, 108, 160, 0.38)" : "rgba(56, 189, 248, 0.82)";
      ctx.shadowBlur = 11 * groomBoost;

      // Constellation polygon mesh edges
      CONSTELLATION_EDGES.forEach(([a, b]) => {
        if (!cyanPts[a] || !cyanPts[b]) return;
        ctx.beginPath();
        ctx.moveTo(cyanPts[a][0], cyanPts[a][1]);
        ctx.lineTo(cyanPts[b][0], cyanPts[b][1]);
        ctx.stroke();
      });

      // Outer wireframe contour
      ctx.beginPath();
      cyanPts.forEach(([x, y], idx) => (idx === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y)));
      ctx.stroke();

      // Glowing constellation vertex star nodes
      cyanPts.forEach(([x, y], idx) => {
        const pulse = 0.6 + 0.4 * Math.sin(t * 2.4 + idx);
        ctx.fillStyle = dawn
          ? `rgba(16, 94, 148, ${Math.min(1, pulse * 0.9 * groomBoost)})`
          : `rgba(230, 249, 255, ${Math.min(1, pulse * 0.95 * groomBoost)})`;
        ctx.beginPath();
        ctx.arc(x, y, idx === 6 ? 3.2 : 2.1, 0, Math.PI * 2);
        ctx.fill();
      });
      ctx.restore();

      // 6. Swirling Golden Plasma Torus & Incandescent White-Gold Fusion Core
      if (torusRadius > 4) {
        ctx.save();
        const torus = ctx.createRadialGradient(cx, cy, torusRadius * 0.55, cx, cy, torusRadius * 1.18);
        torus.addColorStop(0, "rgba(255, 251, 235, 0)");
        torus.addColorStop(0.55, dawn ? `rgba(202, 114, 24, ${0.28 * sparkIntensity})` : `rgba(244, 184, 96, ${0.38 * sparkIntensity})`);
        torus.addColorStop(0.82, dawn ? `rgba(168, 74, 16, ${0.14 * sparkIntensity})` : `rgba(238, 135, 68, ${0.22 * sparkIntensity})`);
        torus.addColorStop(1, "rgba(0, 0, 0, 0)");
        ctx.fillStyle = torus;
        ctx.beginPath();
        ctx.arc(cx, cy, torusRadius * 1.18, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      }

      const coreR = 24 + sparkIntensity * 34;
      const coreGrad = ctx.createRadialGradient(cx, cy, 1, cx, cy, coreR);
      coreGrad.addColorStop(0, dawn ? `rgba(255, 246, 214, ${Math.min(1, 0.88 * sparkIntensity)})` : `rgba(255, 251, 235, ${Math.min(1, 0.96 * sparkIntensity)})`);
      coreGrad.addColorStop(0.32, dawn ? `rgba(218, 128, 32, ${0.52 * sparkIntensity})` : `rgba(253, 224, 141, ${0.65 * sparkIntensity})`);
      coreGrad.addColorStop(1, "rgba(0, 0, 0, 0)");
      ctx.fillStyle = coreGrad;
      ctx.beginPath();
      ctx.arc(cx, cy, coreR, 0, Math.PI * 2);
      ctx.fill();

      if (!reducedMotion()) {
        rafId = requestAnimationFrame(drawFrame);
      }
    }

    drawFrame(performance.now());

    return {
      triggerUnion(ratio) {
        scoreRatio = Math.max(0.15, Math.min(1, Number(ratio || 0.65)));
        mode = reducedMotion() ? "resonating" : "uniting";
        modeStart = performance.now();
        if (reducedMotion()) drawFrame(performance.now());
      },
      setHover(side) {
        hoverSide = side || null;
        if (reducedMotion()) drawFrame(performance.now());
      },
      destroy() {
        if (rafId) cancelAnimationFrame(rafId);
        if (ro) ro.disconnect();
      },
    };
  }

  global.GajkesariMilanStage = {
    createStage,
  };
})(window);
