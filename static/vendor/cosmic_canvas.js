/**
 * static/vendor/cosmic_canvas.js
 *
 * Lightweight 60 FPS GPU-friendly living cosmic runtime for Gajkesari Cosmic Vedic Sanctum:
 *  - Drifting multi-depth starfield with subtle twinkle & rare golden shooting star shimmer
 *  - Breathing Astralune saffron-amber horizon nebula & peacock-teal aurora drift
 *  - Battery-friendly visibility pause (stops rAF when tab is hidden)
 *  - True astronomical Moon phase SVG generator parsed directly from real Vedic Tithi names
 *  - Shared Nano Banana Navagraha & Guru Ji asset registry
 *  - Persistent Midnight / Dawn Parchment theme & Living / Calm motion controllers
 */
(function (global) {
  "use strict";

  const THEME_KEY = "gajkesari_sanctum_theme_v1";
  const MOTION_KEY = "gajkesari_sanctum_motion_v1";

  const GRAHA_ART = {
    sun: "/static/assets/sanctum/graha_sun.webp",
    surya: "/static/assets/sanctum/graha_sun.webp",
    moon: "/static/assets/sanctum/graha_moon.webp",
    chandra: "/static/assets/sanctum/graha_moon.webp",
    mars: "/static/assets/sanctum/graha_mars.webp",
    mangala: "/static/assets/sanctum/graha_mars.webp",
    mercury: "/static/assets/sanctum/graha_mercury.webp",
    budha: "/static/assets/sanctum/graha_mercury.webp",
    jupiter: "/static/assets/sanctum/graha_jupiter.webp",
    guru: "/static/assets/sanctum/graha_jupiter.webp",
    brihaspati: "/static/assets/sanctum/graha_jupiter.webp",
    venus: "/static/assets/sanctum/graha_venus.webp",
    shukra: "/static/assets/sanctum/graha_venus.webp",
    saturn: "/static/assets/sanctum/graha_saturn.webp",
    shani: "/static/assets/sanctum/graha_saturn.webp",
    rahu: "/static/assets/sanctum/graha_rahu.webp",
    ketu: "/static/assets/sanctum/graha_ketu.webp",
  };

  const GURU_ART = {
    meditating: "/static/assets/sanctum/guruji_meditating.webp",
    walking: "/static/assets/sanctum/guruji_walking.webp",
  };

  function getGrahaArt(name) {
    if (!name) return null;
    const key = String(name).trim().toLowerCase().split(/\s+/)[0];
    return GRAHA_ART[key] || null;
  }

  function isCalmMotion() {
    if (document.documentElement.getAttribute("data-motion") === "calm") {
      return true;
    }
    return (
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    );
  }

  function mountStarfield(canvasEl) {
    if (!canvasEl || !canvasEl.getContext) {
      return { refresh() {}, destroy() {} };
    }
    const ctx = canvasEl.getContext("2d");
    let rafId = 0;
    let w = 0;
    let h = 0;
    let stars = [];
    let meteor = null;
    let nextMeteorAt = 6.5;

    function resize() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const rect = canvasEl.getBoundingClientRect();
      w = Math.max(300, Math.floor(rect.width || window.innerWidth));
      h = Math.max(300, Math.floor(rect.height || window.innerHeight));
      canvasEl.width = Math.floor(w * dpr);
      canvasEl.height = Math.floor(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      const count = Math.min(105, Math.max(46, Math.floor((w * h) / 14500)));
      stars = Array.from({ length: count }, (_, i) => ({
        x: ((i * 97.31) % 1) * w,
        y: ((i * 53.77) % 1) * h,
        r: 0.6 + ((i * 19.13) % 1) * 1.45,
        vx: ((i % 7) - 3) * 0.015,
        vy: -0.02 - (i % 5) * 0.012,
        phase: (i * 1.37) % (Math.PI * 2),
        warm: i % 4 === 0,
      }));
    }

    function draw(ts) {
      if (document.hidden) {
        rafId = 0;
        return;
      }
      const t = ts * 0.001;
      const calm = isCalmMotion();
      const isDawn =
        document.documentElement.getAttribute("data-sanctum-theme") === "dawn";
      ctx.clearRect(0, 0, w, h);

      // Breathing saffron-amber horizon nebula (Astralune glow)
      const pulse = calm ? 1 : 0.88 + 0.12 * Math.sin(t * 0.55);
      const g1 = ctx.createRadialGradient(
        w * 0.78,
        h * 0.14,
        10,
        w * 0.78,
        h * 0.14,
        Math.max(w, h) * 0.54,
      );
      if (isDawn) {
        g1.addColorStop(0, `rgba(214, 114, 44, ${(0.12 * pulse).toFixed(3)})`);
        g1.addColorStop(
          0.52,
          `rgba(202, 154, 72, ${(0.06 * pulse).toFixed(3)})`,
        );
        g1.addColorStop(1, "rgba(250, 242, 234, 0)");
      } else {
        g1.addColorStop(0, `rgba(232, 122, 46, ${(0.22 * pulse).toFixed(3)})`);
        g1.addColorStop(
          0.44,
          `rgba(223, 185, 110, ${(0.09 * pulse).toFixed(3)})`,
        );
        g1.addColorStop(1, "rgba(6, 10, 20, 0)");
      }
      ctx.fillStyle = g1;
      ctx.fillRect(0, 0, w, h);

      // Counter peacock-teal celestial aurora
      const g2 = ctx.createRadialGradient(
        w * 0.14,
        h * 0.76,
        10,
        w * 0.14,
        h * 0.76,
        Math.max(w, h) * 0.46,
      );
      g2.addColorStop(
        0,
        isDawn
          ? "rgba(31, 91, 94, 0.055)"
          : `rgba(31, 91, 94, ${(0.22 * pulse).toFixed(3)})`,
      );
      g2.addColorStop(1, "rgba(6, 10, 20, 0)");
      ctx.fillStyle = g2;
      ctx.fillRect(0, 0, w, h);

      if (!isDawn) {
        for (const s of stars) {
          if (!calm) {
            s.x = (s.x + s.vx + w) % w;
            s.y = (s.y + s.vy + h) % h;
          }
          const alpha = calm
            ? 0.42
            : 0.24 + 0.56 * (0.5 + 0.5 * Math.sin(t * 1.4 + s.phase));
          ctx.beginPath();
          ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
          ctx.fillStyle = s.warm
            ? `rgba(245, 214, 138, ${alpha.toFixed(2)})`
            : `rgba(232, 238, 255, ${(alpha * 0.85).toFixed(2)})`;
          ctx.fill();
        }

        // Occasional gentle golden shooting star shimmer
        if (!calm) {
          if (!meteor && t > nextMeteorAt) {
            meteor = {
              x: w * (0.55 + (t % 0.35)),
              y: h * (0.06 + ((t * 0.37) % 0.22)),
              vx: -5.2,
              vy: 2.3,
              life: 0,
              maxLife: 34,
            };
            nextMeteorAt = t + 13 + (t % 7);
          }
          if (meteor) {
            meteor.x += meteor.vx;
            meteor.y += meteor.vy;
            meteor.life += 1;
            const prog = meteor.life / meteor.maxLife;
            const ma = Math.sin(prog * Math.PI) * 0.65;
            const tailX = meteor.x - meteor.vx * 14;
            const tailY = meteor.y - meteor.vy * 14;
            const mg = ctx.createLinearGradient(
              meteor.x,
              meteor.y,
              tailX,
              tailY,
            );
            mg.addColorStop(0, `rgba(255, 243, 209, ${ma.toFixed(2)})`);
            mg.addColorStop(1, "rgba(232, 122, 46, 0)");
            ctx.strokeStyle = mg;
            ctx.lineWidth = 1.4;
            ctx.beginPath();
            ctx.moveTo(meteor.x, meteor.y);
            ctx.lineTo(tailX, tailY);
            ctx.stroke();
            if (meteor.life >= meteor.maxLife) meteor = null;
          }
        }
      }

      if (!calm) {
        rafId = window.requestAnimationFrame(draw);
      }
    }

    resize();
    draw(0);

    const onResize = () => {
      resize();
      if (isCalmMotion()) draw(0);
    };
    const onVis = () => {
      if (!document.hidden && !isCalmMotion() && !rafId) {
        rafId = window.requestAnimationFrame(draw);
      }
    };
    window.addEventListener("resize", onResize, { passive: true });
    document.addEventListener("visibilitychange", onVis);

    return {
      refresh() {
        window.cancelAnimationFrame(rafId);
        rafId = 0;
        draw(performance.now());
      },
      destroy() {
        window.cancelAnimationFrame(rafId);
        window.removeEventListener("resize", onResize);
        document.removeEventListener("visibilitychange", onVis);
      },
    };
  }

  const TITHI_NAMES = [
    "pratipada",
    "dwitiya",
    "tritiya",
    "chaturthi",
    "panchami",
    "shashthi",
    "saptami",
    "ashtami",
    "navami",
    "dashami",
    "ekadashi",
    "dwadashi",
    "trayodashi",
    "chaturdashi",
    "purnima",
  ];

  function tithiToNumber(label) {
    if (typeof label === "number" && label >= 1 && label <= 30) return label;
    const s = String(label || "").toLowerCase();
    if (!s) return 8;
    if (s.includes("amavasya")) return 30;
    if (s.includes("purnima")) return 15;
    const isKrishna = s.includes("krishna");
    const idx = TITHI_NAMES.findIndex((n) => s.includes(n));
    if (idx >= 0) return isKrishna ? 16 + idx : 1 + idx;
    return 8;
  }

  function renderMoonPhaseSvg(container, tithiInput, sizePx) {
    if (!container) return;
    const t = Math.max(1, Math.min(30, tithiToNumber(tithiInput)));
    const sz = Number(sizePx) || 74;
    const phase = (t - 1) / 29.5;
    const waxing = phase <= 0.5;
    const illum = waxing ? phase * 2 : (1 - phase) * 2;
    const rx = Math.abs(Math.cos(illum * Math.PI)) * 36;
    const sweepInner = illum > 0.5 ? (waxing ? 1 : 0) : waxing ? 0 : 1;
    const sweepOuter = waxing ? 1 : 0;
    const uid = `smg_${Math.random().toString(36).slice(2, 8)}`;

    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 96 96");
    svg.setAttribute("width", String(sz));
    svg.setAttribute("height", String(sz));
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", `Lunar phase for Tithi ${t}`);

    const defs = document.createElementNS(ns, "defs");
    const grad = document.createElementNS(ns, "radialGradient");
    grad.setAttribute("id", uid);
    grad.setAttribute("cx", "38%");
    grad.setAttribute("cy", "32%");
    grad.setAttribute("r", "70%");
    [
      ["0%", "#FFFDF7"],
      ["58%", "#E8DEC8"],
      ["100%", "#B8A689"],
    ].forEach(([off, col]) => {
      const st = document.createElementNS(ns, "stop");
      st.setAttribute("offset", off);
      st.setAttribute("stop-color", col);
      grad.appendChild(st);
    });
    defs.appendChild(grad);
    svg.appendChild(defs);

    const ring = document.createElementNS(ns, "circle");
    ring.setAttribute("cx", "48");
    ring.setAttribute("cy", "48");
    ring.setAttribute("r", "43");
    ring.setAttribute("fill", "none");
    ring.setAttribute("stroke", "rgba(223, 185, 110, 0.42)");
    ring.setAttribute("stroke-width", "1.1");
    ring.setAttribute("stroke-dasharray", "3 4");
    svg.appendChild(ring);

    const base = document.createElementNS(ns, "circle");
    base.setAttribute("cx", "48");
    base.setAttribute("cy", "48");
    base.setAttribute("r", "36");
    base.setAttribute("fill", "#0E162B");
    base.setAttribute("stroke", "rgba(245, 214, 138, 0.48)");
    base.setAttribute("stroke-width", "1.2");
    svg.appendChild(base);

    const lit = document.createElementNS(ns, "path");
    lit.setAttribute(
      "d",
      `M 48 12 A 36 36 0 0 ${sweepOuter} 48 84 A ${rx.toFixed(1)} 36 0 0 ${sweepInner} 48 12 Z`,
    );
    lit.setAttribute("fill", `url(#${uid})`);
    svg.appendChild(lit);

    while (container.firstChild) container.removeChild(container.firstChild);
    container.appendChild(svg);
  }

  let _starCtrl = null;
  const _guruOrbCtrls = [];

  function upgradeGuruStages(root) {
    if (!global.GajkesariWebGL || !global.GajkesariWebGL.mountGuruSingularityOrb) {
      return;
    }
    const scope = root || document;
    scope.querySelectorAll("[data-guru-stage]").forEach((stage) => {
      if (stage.dataset.fluidicOrbMounted) return;
      stage.dataset.fluidicOrbMounted = "1";
      const kind = stage.getAttribute("data-guru-stage") || "desktop";
      const isCompact = kind === "rail" || kind === "dock" || kind === "mini";
      const existingImg = stage.querySelector("img");
      if (existingImg) {
        // Keep image hidden for backwards asset check while 3D living energy takes center stage
        existingImg.style.display = "none";
      }
      const rect = stage.getBoundingClientRect();
      const dim = Math.max(
        isCompact ? 42 : 112,
        Math.round(rect.width || parseFloat(stage.style.width) || (isCompact ? 46 : 150)),
      );
      const canvas = document.createElement("canvas");
      canvas.className = "guru-singularity-canvas";
      canvas.width = dim;
      canvas.height = dim;
      canvas.style.width = "100%";
      canvas.style.height = "100%";
      canvas.setAttribute(
        "aria-label",
        "Omnipresent Guru Ji living cosmic energy. Hover to bend plasma, click to morph form.",
      );
      stage.classList.add("guru-singularity-wrap");
      stage.appendChild(canvas);
      const ctrl = global.GajkesariWebGL.mountGuruSingularityOrb(canvas, {
        compact: isCompact,
        interactive: !isCompact,
        state: stage.getAttribute("data-state") || "idle",
      });
      _guruOrbCtrls.push(ctrl);
    });
  }

  function applySanctumTheme(theme) {
    const t = theme === "dawn" ? "dawn" : "midnight";
    document.documentElement.setAttribute("data-sanctum-theme", t);
    try {
      localStorage.setItem(THEME_KEY, t);
    } catch (_) {}
    document.querySelectorAll("[data-sanctum-theme-toggle]").forEach((btn) => {
      const lbl = btn.querySelector("[data-theme-label]") || btn;
      lbl.textContent = t === "dawn" ? "Dawn" : "Midnight";
      btn.setAttribute("aria-pressed", t === "dawn" ? "true" : "false");
    });
    if (_starCtrl && _starCtrl.refresh) _starCtrl.refresh();
    if (global.GajkesariMotionHub && global.GajkesariMotionHub.refreshAll) {
      global.GajkesariMotionHub.refreshAll();
    }
    return t;
  }

  function applySanctumMotion(mode) {
    const m = mode === "calm" ? "calm" : "living";
    document.documentElement.setAttribute("data-motion", m);
    try {
      localStorage.setItem(MOTION_KEY, m);
    } catch (_) {}
    document.querySelectorAll("[data-sanctum-motion-toggle]").forEach((btn) => {
      const lbl = btn.querySelector("[data-motion-label]") || btn;
      lbl.textContent = m === "calm" ? "Calm" : "Living";
      btn.setAttribute("aria-pressed", m === "calm" ? "true" : "false");
    });
    if (_starCtrl && _starCtrl.refresh) _starCtrl.refresh();
    if (global.GajkesariMotionHub && global.GajkesariMotionHub.refreshAll) {
      global.GajkesariMotionHub.refreshAll();
    }
    return m;
  }

  function setGuruState(state) {
    const valid = ["idle", "listening", "contemplating", "speaking"].includes(state)
      ? state
      : "idle";
    document.querySelectorAll("[data-guru-stage]").forEach((el) => {
      el.setAttribute("data-state", valid);
    });
    _guruOrbCtrls.forEach((ctrl) => {
      if (ctrl && ctrl.setState) ctrl.setState(valid);
    });
  }

  function initSanctumRuntime() {
    let savedTheme = "midnight";
    let savedMotion = "living";
    try {
      savedTheme = localStorage.getItem(THEME_KEY) || "midnight";
      savedMotion = localStorage.getItem(MOTION_KEY) || "living";
    } catch (_) {}
    applySanctumTheme(savedTheme);
    applySanctumMotion(savedMotion);

    const canvas = document.getElementById("sanctumStarCanvas");
    if (canvas && !_starCtrl) {
      if (global.GajkesariWebGL && global.GajkesariWebGL.mountMilkyWayNebula) {
        _starCtrl = global.GajkesariWebGL.mountMilkyWayNebula(canvas);
      } else {
        _starCtrl = mountStarfield(canvas);
      }
    }

    if (global.GajkesariIcons && global.GajkesariIcons.hydrate) {
      global.GajkesariIcons.hydrate(document);
    }
    upgradeGuruStages(document);

    document.querySelectorAll("[data-sanctum-theme-toggle]").forEach((btn) => {
      if (btn.dataset.sanctumBound) return;
      btn.dataset.sanctumBound = "1";
      btn.addEventListener("click", () => {
        const cur = document.documentElement.getAttribute("data-sanctum-theme");
        applySanctumTheme(cur === "dawn" ? "midnight" : "dawn");
      });
    });

    document.querySelectorAll("[data-sanctum-motion-toggle]").forEach((btn) => {
      if (btn.dataset.sanctumBound) return;
      btn.dataset.sanctumBound = "1";
      btn.addEventListener("click", () => {
        const cur = document.documentElement.getAttribute("data-motion");
        applySanctumMotion(cur === "calm" ? "living" : "calm");
      });
    });
  }

  global.GajkesariSanctum = {
    GRAHA_ART,
    GURU_ART,
    getGrahaArt,
    tithiToNumber,
    mountStarfield,
    renderMoonPhaseSvg,
    upgradeGuruStages,
    applySanctumTheme,
    applySanctumMotion,
    setGuruState,
    initSanctumRuntime,
  };
})(window);
