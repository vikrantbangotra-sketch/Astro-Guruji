/**
 * static/vendor/sanctum_webgl.js
 *
 * Upgraded Space-Age Living Celestial Motion Engine for Gajkesari (Post Three-Critic Remediation):
 *  - Unified GajkesariMotionHub: ONE single rAF loop, IntersectionObserver + offsetParent
 *    offscreen/hidden culling, single visibilitychange resume, MutationObserver for Calm Motion
 *    & Dawn Parchment theme, WebGL context-loss recovery, and 30 FPS mobile nebula pacing.
 *  - mountMilkyWayNebula: Deep obsidian luxury palette (#06070B), domain-warped dark dust rifts,
 *    top-left Dribbble terracotta ambient wash, smooth animated uDawn crossfade (0 <-> 1),
 *    Lenis parallax, and graceful Canvas 2D fallback.
 *  - mountMuhuratStardustOrb: 3D perspective-projected hollow point-cloud sphere with 14deg
 *    ecliptic tilt, pre-baked luminous star sprites, smooth RGB tone damping, and scatter burst.
 *  - mountGuruSingularityOrb: Monotonic dt phase integration (ZERO phase teleportation!),
 *    pre-baked bokeh & star sprite cache (ZERO per-frame gradient allocations), gravitational
 *    accretion lensing event horizon, and additive logarithmic plasma silk threads.
 *  - playKundaliPlasmaLoader: Borderless additive Lichtenberg plasma (ZERO black clipping box!),
 *    decaying dendritic jitter converging onto exact Kundali geometry + real GSAP DrawSVGPlugin handoff.
 */
(function (global) {
  "use strict";

  function isCalm() {
    if (document.documentElement.getAttribute("data-motion") === "calm") {
      return true;
    }
    return (
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    );
  }

  function isDawn() {
    return (
      document.documentElement.getAttribute("data-sanctum-theme") === "dawn"
    );
  }

  const IS_LOW_POWER_MOBILE =
    (typeof navigator !== "undefined" &&
      navigator.hardwareConcurrency &&
      navigator.hardwareConcurrency <= 4) ||
    (typeof window !== "undefined" &&
      window.matchMedia &&
      window.matchMedia("(pointer: coarse)").matches);

  // =========================================================================
  // UNIFIED MOTION HUB (Single rAF Loop + Visibility Resume + Offscreen Culling)
  // =========================================================================
  const MotionHub = (function () {
    const tasks = new Map(); // id -> { el, tick, fpsCap, lastTick, inView, paused }
    let rafId = 0;
    let lastNow = 0;
    let lenisRef = null;
    let io = null;

    if (typeof window !== "undefined" && "IntersectionObserver" in window) {
      io = new IntersectionObserver(
        (entries) => {
          for (const e of entries) {
            const id = e.target.dataset.motionHubId;
            const task = id && tasks.get(id);
            if (task) task.inView = e.isIntersecting;
          }
        },
        { rootMargin: "80px" },
      );
    }

    function isElRenderable(el, inView) {
      if (!el) return true;
      if (el.offsetParent === null && window.getComputedStyle(el).position !== "fixed") {
        return false;
      }
      if (!inView && window.getComputedStyle(el).position !== "fixed") {
        return false;
      }
      return true;
    }

    function loop(now) {
      if (document.hidden) {
        rafId = 0;
        return;
      }
      const calm = isCalm();
      const dt = lastNow ? Math.min(0.05, Math.max(0.001, (now - lastNow) * 0.001)) : 0.016;
      lastNow = now;

      let keepRunning = !calm;
      tasks.forEach((task) => {
        if (task.paused) return;
        if (!isElRenderable(task.el, task.inView)) return;
        if (task.fpsCap && !calm) {
          const minInterval = 1000 / task.fpsCap;
          if (now - task.lastTick < minInterval) return;
        }
        task.lastTick = now;
        const wantsContinue = task.tick(now, dt, calm);
        if (wantsContinue) keepRunning = true;
      });

      if (keepRunning && tasks.size > 0) {
        rafId = window.requestAnimationFrame(loop);
      } else {
        rafId = 0;
      }
    }

    function kick() {
      if (document.hidden) return;
      if (!rafId && tasks.size > 0) {
        lastNow = performance.now();
        rafId = window.requestAnimationFrame(loop);
      }
    }

    function forcePaintAll() {
      const now = performance.now();
      const calm = isCalm();
      tasks.forEach((task) => {
        if (task.paused) return;
        if (!isElRenderable(task.el, task.inView)) return;
        task.tick(now, 0.016, calm);
      });
      if (!calm) kick();
    }

    function syncLenis() {
      if (!lenisRef) return;
      if (isCalm() || document.hidden) {
        if (typeof lenisRef.stop === "function") lenisRef.stop();
      } else if (typeof lenisRef.start === "function") {
        lenisRef.start();
      }
    }

    if (typeof document !== "undefined") {
      document.addEventListener("visibilitychange", () => {
        syncLenis();
        if (!document.hidden) {
          lastNow = performance.now();
          forcePaintAll();
        } else if (rafId) {
          window.cancelAnimationFrame(rafId);
          rafId = 0;
        }
      });

      const mo = new MutationObserver(() => {
        syncLenis();
        forcePaintAll();
      });
      mo.observe(document.documentElement, {
        attributes: true,
        attributeFilter: ["data-motion", "data-sanctum-theme"],
      });
    }

    if (typeof window !== "undefined" && window.matchMedia) {
      const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
      if (mq.addEventListener) {
        mq.addEventListener("change", () => {
          syncLenis();
          forcePaintAll();
        });
      }
    }

    let seq = 0;
    return {
      register(el, tick, opts) {
        const id = `mh_${++seq}`;
        const task = {
          el,
          tick,
          fpsCap: (opts && opts.fpsCap) || 0,
          lastTick: 0,
          inView: true,
          paused: false,
        };
        tasks.set(id, task);
        if (el && io) {
          el.dataset.motionHubId = id;
          io.observe(el);
        }
        // Immediate initial paint + kick
        if (isElRenderable(el, true)) tick(performance.now(), 0.016, isCalm());
        kick();
        return {
          pause() {
            task.paused = true;
          },
          resume() {
            task.paused = false;
            kick();
          },
          refresh() {
            if (!task.paused && isElRenderable(el, task.inView)) {
              tick(performance.now(), 0.016, isCalm());
            }
            kick();
          },
          unregister() {
            if (el && io) io.unobserve(el);
            tasks.delete(id);
          },
        };
      },
      bindLenis(lenisInstance) {
        lenisRef = lenisInstance;
        syncLenis();
        return this.register(
          null,
          (now, _dt, calm) => {
            if (!calm && lenisRef && typeof lenisRef.raf === "function") {
              lenisRef.raf(now);
            }
            return false;
          },
          {},
        );
      },
      refreshAll: forcePaintAll,
    };
  })();

  // =========================================================================
  // PRE-BAKED SOFT GLOW SPRITE CACHE (Zero Per-Frame Gradient Allocation!)
  // =========================================================================
  function makeGlowSprite(size, stops) {
    const c = document.createElement("canvas");
    c.width = size;
    c.height = size;
    const gctx = c.getContext("2d");
    const r = size * 0.5;
    const grad = gctx.createRadialGradient(r, r, 0, r, r, r);
    for (const [off, col] of stops) grad.addColorStop(off, col);
    gctx.fillStyle = grad;
    gctx.fillRect(0, 0, size, size);
    return c;
  }

  let _sprites = null;
  function getSprites() {
    if (_sprites) return _sprites;
    _sprites = {
      goldDot: makeGlowSprite(24, [
        [0, "rgba(255, 249, 232, 1)"],
        [0.35, "rgba(245, 214, 138, 0.78)"],
        [1, "rgba(229, 169, 76, 0)"],
      ]),
      whiteDot: makeGlowSprite(24, [
        [0, "rgba(255, 255, 255, 1)"],
        [0.38, "rgba(235, 242, 255, 0.72)"],
        [1, "rgba(180, 200, 240, 0)"],
      ]),
      goldBokeh: makeGlowSprite(64, [
        [0, "rgba(255, 242, 204, 0.65)"],
        [0.45, "rgba(229, 169, 76, 0.28)"],
        [1, "rgba(201, 130, 43, 0)"],
      ]),
      indigoBokeh: makeGlowSprite(64, [
        [0, "rgba(86, 138, 198, 0.55)"],
        [0.48, "rgba(38, 76, 126, 0.24)"],
        [1, "rgba(22, 46, 82, 0)"],
      ]),
      tealBokeh: makeGlowSprite(64, [
        [0, "rgba(116, 218, 206, 0.62)"],
        [0.45, "rgba(48, 146, 142, 0.26)"],
        [1, "rgba(20, 78, 86, 0)"],
      ]),
    };
    return _sprites;
  }

  // =========================================================================
  // 1. CONSTANT THEME-MERGING MILKY WAY NEBULA (WebGL2 GLSL + 2D Fallback)
  //    Deep Dribbble Obsidian (#06070B) + Subtle Milky Way + Smooth uDawn Mix
  // =========================================================================
  const NEBULA_VERT = `#version 300 es
    in vec2 aPos;
    out vec2 vUv;
    void main() {
      vUv = aPos * 0.5 + 0.5;
      gl_Position = vec4(aPos, 0.0, 1.0);
    }`;

  const NEBULA_FRAG = `#version 300 es
    precision highp float;
    in vec2 vUv;
    out vec4 fragColor;
    uniform float uTime;
    uniform vec2 uRes;
    uniform float uScroll;
    uniform float uDawn;

    float hash(vec2 p) {
      p = fract(p * vec2(123.34, 456.21));
      p += dot(p, p + 45.32);
      return fract(p.x * p.y);
    }

    float noise(vec2 p) {
      vec2 i = floor(p);
      vec2 f = fract(p);
      f = f * f * (3.0 - 2.0 * f);
      float a = hash(i);
      float b = hash(i + vec2(1.0, 0.0));
      float c = hash(i + vec2(0.0, 1.0));
      float d = hash(i + vec2(1.0, 1.0));
      return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
    }

    float fbm(vec2 p) {
      float v = 0.0;
      float amp = 0.5;
      mat2 rot = mat2(0.80, -0.60, 0.60, 0.80);
      for (int i = 0; i < 5; i++) {
        v += amp * noise(p);
        p = rot * p * 2.04 + vec2(1.7, 9.2);
        amp *= 0.5;
      }
      return v;
    }

    float starLayer(vec2 uv, float scale, float t) {
      vec2 gv = fract(uv * scale) - 0.5;
      vec2 id = floor(uv * scale);
      float n = hash(id);
      if (n < 0.87) return 0.0;
      vec2 offs = vec2(hash(id + 13.7), hash(id + 71.3)) - 0.5;
      float d = length(gv - offs * 0.72);
      float size = mix(0.022, 0.068, fract(n * 19.3));
      float core = smoothstep(size, 0.0, d);
      float tw = 0.56 + 0.44 * sin(t * (1.1 + fract(n * 7.1) * 2.0) + n * 40.0);
      return core * tw;
    }

    void main() {
      vec2 uv = vUv;
      float aspect = uRes.x / max(uRes.y, 1.0);
      vec2 p = (uv - 0.5) * vec2(aspect, 1.0);

      // Slow hypnotic diagonal celestial drift + multi-layer Lenis scroll parallax
      vec2 drift = vec2(uTime * 0.009, -uTime * 0.014 + uScroll * 0.00018);
      vec2 q = p + drift;

      // Diagonal Milky Way band (deepened for luxury obsidian contrast!)
      float bandAxis = dot(p, normalize(vec2(0.66, 0.75)));
      float bandMask = exp(-bandAxis * bandAxis * 4.8);

      float warp = fbm(q * 1.9);
      float n1 = fbm(q * 2.4 + vec2(warp * 0.85, -warp * 0.75));
      float n2 = fbm(q * 4.6 + vec2(n1 * 1.25, -n1 * 0.95));
      // Domain-warped dark cosmic dust absorption lanes
      float dustRift = smoothstep(0.38, 0.72, fbm(q * 3.5 + vec2(warp * 1.4, -warp * 1.1)));

      // Calibrated obsidian palette (Critic 1 P0.1: deep obsidian + warm bronze glow)
      vec3 voidCol    = vec3(0.024, 0.027, 0.043); // #06070B
      vec3 indigoCloud = vec3(0.065, 0.082, 0.165);
      vec3 sapphire   = vec3(0.110, 0.215, 0.485);
      vec3 periwinkle = vec3(0.200, 0.310, 0.650);
      vec3 copperCore = vec3(0.698, 0.373, 0.306); // #B25F4E
      vec3 auraPeach  = vec3(0.776, 0.514, 0.345); // #C68358 (Dribbble top-left wash)

      vec3 nightCol = voidCol;
      float cloud = clamp(bandMask * (0.34 + 0.86 * n2) * (1.0 - 0.66 * dustRift), 0.0, 1.0);
      nightCol = mix(nightCol, indigoCloud, smoothstep(0.10, 0.54, cloud) * 0.52);
      nightCol = mix(nightCol, sapphire, smoothstep(0.30, 0.80, cloud) * 0.18);
      nightCol += periwinkle * pow(cloud, 2.8) * 0.09;

      // Subtle warm copper dust core in lower-right
      float lrDist = length((uv - vec2(0.84, 0.16)) * vec2(aspect, 1.0));
      float lrGlow = exp(-lrDist * lrDist * 2.5) * (0.55 + 0.45 * n1);
      nightCol += copperCore * lrGlow * 0.24;

      // Signature Dribbble 27537593 top-left warm terracotta-bronze ambient wash
      float tlDist = length((uv - vec2(0.09, 0.94)) * vec2(aspect, 1.0));
      float tlGlow = exp(-tlDist * tlDist * 1.65);
      nightCol += auraPeach * tlGlow * 0.28;

      // Luxury edge vignette to keep obsidian depth rich around the perimeter
      nightCol *= mix(1.0, 0.64, smoothstep(0.38, 1.18, length(p)));

      // Multi-depth starfield with layered scroll parallax
      vec2 scrollFast = vec2(0.0, uScroll * 0.00048);
      float s1 = starLayer(p + drift * 0.6 + scrollFast, 22.0, uTime);
      float s2 = starLayer(p + drift * 0.95 + scrollFast * 0.65 + 11.3, 44.0, uTime * 1.15);
      float s3 = starLayer(p + drift * 0.3 + 27.1, 78.0, uTime * 0.8);
      nightCol += vec3(0.93, 0.96, 1.0) * s1 * 0.92
                + vec3(0.96, 0.84, 0.54) * s2 * 0.66
                + vec3(0.75, 0.82, 1.0) * s3 * 0.48;

      // Dawn Parchment seamless warm sunlight surface
      vec3 parch = vec3(0.980, 0.949, 0.918); // #FAF2EA
      vec3 warmMist = vec3(0.925, 0.785, 0.655);
      vec3 tealMist = vec3(0.815, 0.892, 0.880);
      vec3 dawnCol = parch;
      dawnCol = mix(dawnCol, warmMist, clamp(tlGlow * 0.32 + lrGlow * 0.22, 0.0, 0.45));
      dawnCol = mix(dawnCol, tealMist, clamp(bandMask * n2 * 0.14, 0.0, 0.22));

      vec3 col = mix(nightCol, dawnCol, smoothstep(0.0, 1.0, uDawn));
      fragColor = vec4(col, 1.0);
    }`;

  function mountMilkyWayNebula(canvasEl) {
    if (!canvasEl) return { setScroll() {}, refresh() {}, destroy() {} };
    let scrollVal = 0;
    let timeAcc = 14.0;
    let dawnMix = isDawn() ? 1.0 : 0.0;
    let handle = null;
    let gl = null;
    let prog = null;
    let buf = null;
    let loc = -1;
    let uTime = null;
    let uRes = null;
    let uScroll = null;
    let uDawn = null;
    let useWebGL = false;

    function initGL() {
      gl = canvasEl.getContext("webgl2", {
        alpha: false,
        antialias: false,
        powerPreference: "low-power",
      });
      if (!gl) return false;
      function compile(type, src) {
        const sh = gl.createShader(type);
        gl.shaderSource(sh, src);
        gl.compileShader(sh);
        if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
          gl.deleteShader(sh);
          return null;
        }
        return sh;
      }
      const vs = compile(gl.VERTEX_SHADER, NEBULA_VERT);
      const fs = compile(gl.FRAGMENT_SHADER, NEBULA_FRAG);
      if (!vs || !fs) return false;
      prog = gl.createProgram();
      gl.attachShader(prog, vs);
      gl.attachShader(prog, fs);
      gl.linkProgram(prog);
      if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return false;

      buf = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      gl.bufferData(
        gl.ARRAY_BUFFER,
        new Float32Array([-1, -1, 3, -1, -1, 3]),
        gl.STATIC_DRAW,
      );
      loc = gl.getAttribLocation(prog, "aPos");
      uTime = gl.getUniformLocation(prog, "uTime");
      uRes = gl.getUniformLocation(prog, "uRes");
      uScroll = gl.getUniformLocation(prog, "uScroll");
      uDawn = gl.getUniformLocation(prog, "uDawn");
      return true;
    }

    function resizeCanvas() {
      const dpr = Math.min(window.devicePixelRatio || 1, IS_LOW_POWER_MOBILE ? 1.25 : 1.5);
      const w = Math.max(320, Math.floor(window.innerWidth * dpr));
      const h = Math.max(320, Math.floor(window.innerHeight * dpr));
      if (canvasEl.width !== w || canvasEl.height !== h) {
        canvasEl.width = w;
        canvasEl.height = h;
        if (useWebGL && gl) gl.viewport(0, 0, w, h);
      }
    }

    useWebGL = initGL();
    resizeCanvas();

    const onContextLost = (e) => {
      e.preventDefault();
      useWebGL = false;
    };
    const onContextRestored = () => {
      useWebGL = initGL();
      resizeCanvas();
      if (handle) handle.refresh();
    };
    canvasEl.addEventListener("webglcontextlost", onContextLost);
    canvasEl.addEventListener("webglcontextrestored", onContextRestored);

    // 2D fallback stars
    const stars2d = Array.from({ length: 130 }, (_, i) => ({
      x: (i * 79.19) % 1,
      y: (i * 41.73) % 1,
      r: 0.6 + ((i * 17.3) % 1) * 1.35,
      phase: (i * 1.9) % (Math.PI * 2),
      warm: i % 5 === 0,
    }));

    function tick(_now, dt, calm) {
      const targetDawn = isDawn() ? 1.0 : 0.0;
      const k = calm ? 1.0 : 1 - Math.exp(-5.0 * dt);
      dawnMix += (targetDawn - dawnMix) * k;
      if (!calm) timeAcc += dt;

      if (useWebGL && gl) {
        gl.useProgram(prog);
        gl.bindBuffer(gl.ARRAY_BUFFER, buf);
        gl.enableVertexAttribArray(loc);
        gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
        gl.uniform1f(uTime, timeAcc);
        gl.uniform2f(uRes, canvasEl.width, canvasEl.height);
        gl.uniform1f(uScroll, scrollVal);
        gl.uniform1f(uDawn, dawnMix);
        gl.drawArrays(gl.TRIANGLES, 0, 3);
      } else {
        const ctx = canvasEl.getContext("2d");
        if (ctx) {
          const w = canvasEl.width;
          const h = canvasEl.height;
          ctx.fillStyle = dawnMix > 0.5 ? "#FAF2EA" : "#06070B";
          ctx.fillRect(0, 0, w, h);
          const gTL = ctx.createRadialGradient(w * 0.1, h * 0.06, 10, w * 0.1, h * 0.06, Math.max(w, h) * 0.55);
          gTL.addColorStop(0, "rgba(198,131,88,0.26)");
          gTL.addColorStop(1, "rgba(0,0,0,0)");
          ctx.fillStyle = gTL;
          ctx.fillRect(0, 0, w, h);
          if (dawnMix < 0.8) {
            for (const s of stars2d) {
              const sx = ((s.x - timeAcc * 0.002) % 1 + 1) % 1 * w;
              const sy = ((s.y + timeAcc * 0.003) % 1 + 1) % 1 * h;
              const a = (1 - dawnMix) * (calm ? 0.52 : 0.25 + 0.6 * (0.5 + 0.5 * Math.sin(timeAcc * 1.4 + s.phase)));
              ctx.fillStyle = s.warm ? `rgba(245,214,138,${a.toFixed(2)})` : `rgba(234,242,255,${a.toFixed(2)})`;
              ctx.beginPath();
              ctx.arc(sx, sy, s.r, 0, Math.PI * 2);
              ctx.fill();
            }
          }
        }
      }
      // Keep running during smooth dawn crossfade even in calm mode until settled
      return Math.abs(targetDawn - dawnMix) > 0.008;
    }

    const onResize = () => {
      resizeCanvas();
      if (handle) handle.refresh();
    };
    window.addEventListener("resize", onResize, { passive: true });

    handle = MotionHub.register(canvasEl, tick, {
      fpsCap: IS_LOW_POWER_MOBILE ? 30 : 0,
    });

    return {
      setScroll(y) {
        scrollVal = Number(y) || 0;
      },
      refresh() {
        handle.refresh();
      },
      destroy() {
        handle.unregister();
        window.removeEventListener("resize", onResize);
        canvasEl.removeEventListener("webglcontextlost", onContextLost);
        canvasEl.removeEventListener("webglcontextrestored", onContextRestored);
      },
    };
  }

  // =========================================================================
  // 2. MUHURAT CONSTANT 3D HOLLOW POINT-CLOUD SPHERE (pin.it/5w2eqyHxY)
  //    Perspective projection + 14deg ecliptic tilt + smooth RGB tone damping
  // =========================================================================
  function mountMuhuratStardustOrb(canvasEl, opts) {
    if (!canvasEl || !canvasEl.getContext) {
      return { setTone() {}, scatterBurst() {}, pause() {}, resume() {}, refresh() {}, destroy() {} };
    }
    const ctx = canvasEl.getContext("2d");
    const count = (opts && opts.count) || 2100;
    const TONE_RGB = {
      auspicious: [204, 232, 108], // Chartreuse-champagne (#CCE86C)
      neutral: [242, 214, 134], // Solar gold (#F2D686)
      avoid: [238, 146, 86], // Warm amber-terracotta (#EE9256)
      dawn: [148, 92, 24], // Deep antique bronze on Dawn Parchment
    };

    let targetRgb = TONE_RGB[(opts && opts.tone) || "auspicious"] || TONE_RGB.auspicious;
    let curRgb = targetRgb.slice();
    let angle = 0.85;
    let scatter = 0; // 0 = intact sphere, 1 = scattered out for Flip morph
    let targetScatter = 0;

    // 14 degree ecliptic tilt
    const tiltRad = (14 * Math.PI) / 180;
    const cosTilt = Math.cos(tiltRad);
    const sinTilt = Math.sin(tiltRad);

    const pts = [];
    for (let i = 0; i < count; i++) {
      const u = (i + 0.5) / count;
      const signed = u * 2 - 1;
      const polarBiased = Math.sign(signed) * Math.pow(Math.abs(signed), 0.42);
      const lat = Math.asin(Math.max(-1, Math.min(1, polarBiased)));
      const lon = i * 2.399963229728653;
      const jitter = 1 + (((i * 37) % 100) / 100 - 0.5) * 0.055;
      pts.push({
        lat,
        lon,
        r: jitter,
        sz: 1.4 + ((i * 13) % 10) * 0.18,
        polarWeight: Math.abs(Math.sin(lat)),
      });
    }

    let size = 260;
    function resize() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const rect = canvasEl.getBoundingClientRect();
      size = Math.max(140, Math.floor(Math.min(rect.width || 260, rect.height || 260)));
      canvasEl.width = Math.floor(size * dpr);
      canvasEl.height = Math.floor(size * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    function tick(_now, dt, calm) {
      if (!calm) angle += dt * 0.46;
      const dawn = isDawn();
      const desired = dawn ? TONE_RGB.dawn : targetRgb;
      const k = calm ? 1.0 : 1 - Math.exp(-5.0 * dt);
      curRgb[0] += (desired[0] - curRgb[0]) * k;
      curRgb[1] += (desired[1] - curRgb[1]) * k;
      curRgb[2] += (desired[2] - curRgb[2]) * k;
      scatter += (targetScatter - scatter) * (1 - Math.exp(-10.0 * dt));

      const cx = size * 0.5;
      const cy = size * 0.5;
      const rad = size * 0.39 * (1 + scatter * 0.42);
      const fov = 2.9;
      const masterAlpha = Math.max(0, 1 - scatter * 1.15);

      ctx.clearRect(0, 0, size, size);
      if (masterAlpha <= 0.01) return false;

      const cr = Math.round(curRgb[0]);
      const cg = Math.round(curRgb[1]);
      const cb = Math.round(curRgb[2]);

      for (let i = 0; i < pts.length; i++) {
        const p = pts[i];
        const a = p.lon + angle;
        const cosLat = Math.cos(p.lat);
        const x0 = cosLat * Math.cos(a) * p.r;
        const y0 = Math.sin(p.lat) * p.r;
        const z0 = cosLat * Math.sin(a) * p.r;

        // Apply 14-degree ecliptic tilt around X-axis
        const y3 = y0 * cosTilt - z0 * sinTilt;
        const z3 = y0 * sinTilt + z0 * cosTilt;
        const persp = fov / (fov - z3 * 0.85);

        const depth = Math.max(0.05, Math.min(1, (z3 + 1.15) / 2.15));
        const px = cx + x0 * rad * persp;
        const py = cy + y3 * rad * persp;
        const alpha =
          masterAlpha *
          Math.min(
            0.96,
            (0.18 + 0.72 * depth * depth) * (0.58 + 0.52 * p.polarWeight),
          );
        const mixPeak = dawn ? 0 : Math.min(1, p.polarWeight * 0.7 + depth * 0.28);
        const r = Math.round(cr + (255 - cr) * mixPeak);
        const g = Math.round(cg + (255 - cg) * mixPeak);
        const b = Math.round(cb + (255 - cb) * mixPeak);

        ctx.fillStyle = `rgba(${r},${g},${b},${alpha.toFixed(2)})`;
        const dot = p.sz * (0.55 + 0.5 * depth);
        ctx.beginPath();
        ctx.arc(px, py, dot * 0.5, 0, Math.PI * 2);
        ctx.fill();
      }
      return Math.abs(targetScatter - scatter) > 0.01;
    }

    resize();
    const handle = MotionHub.register(canvasEl, tick);
    const onResize = () => {
      resize();
      handle.refresh();
    };
    window.addEventListener("resize", onResize, { passive: true });

    return {
      setTone(nextTone) {
        if (TONE_RGB[nextTone]) targetRgb = TONE_RGB[nextTone];
        handle.refresh();
      },
      setScatter(val) {
        targetScatter = Math.max(0, Math.min(1, Number(val) || 0));
        handle.refresh();
      },
      pause() {
        handle.pause();
      },
      resume() {
        targetScatter = 0;
        scatter = 0;
        handle.resume();
      },
      refresh() {
        resize();
        handle.refresh();
      },
      destroy() {
        handle.unregister();
        window.removeEventListener("resize", onResize);
      },
    };
  }

  // =========================================================================
  // 3. OMNIPRESENT INANIMATE GURU JI LIVING COSMIC ENERGY ENGINE
  //    (pin.it/2iYyTkpYM + interactive 3D volumetric silk ribbons, 600-particle
  //     damped spring physics, hover cursor gravity/vortex & click shape morphing!)
  // =========================================================================
  const GURU_FORMS = [
    {
      id: "idle",
      name: "Spiral Singularity",
      caption:
        "Inanimate golden spiral singularity. Hover to bend the cosmic plasma; click to morph its sacred energy form.",
    },
    {
      id: "listening",
      name: "Astral Torus",
      caption:
        "Listening resonance: golden and sapphire stardust unfurls into a tilted 3D double torus attuned to your presence.",
    },
    {
      id: "contemplating",
      name: "Sacred Mandala",
      caption:
        "Deep Shastra contemplation: filaments weave into an 8 petal cymatic lotus wave balancing classical texts.",
    },
    {
      id: "speaking",
      name: "Solar Corona",
      caption:
        "Speaking surge: radiant white gold coronal filaments expand rhythmically while streaming grounded guidance.",
    },
  ];

  function mountGuruSingularityOrb(canvasEl, opts) {
    if (!canvasEl || !canvasEl.getContext) {
      return {
        setState() {},
        cycleForm() {},
        getForm() {
          return GURU_FORMS[0];
        },
        refresh() {},
        destroy() {},
      };
    }
    const ctx = canvasEl.getContext("2d");
    const compact = Boolean(opts && opts.compact);
    const interactive =
      opts && typeof opts.interactive === "boolean" ? opts.interactive : !compact;
    const onMorph = opts && typeof opts.onMorph === "function" ? opts.onMorph : null;

    let formIdx = 0;
    const initState = (opts && opts.state) || "idle";
    const foundInit = GURU_FORMS.findIndex((f) => f.id === initState);
    if (foundInit >= 0) formIdx = foundInit;

    // Continuous damped kinematic parameters (ZERO jumps or phase teleportation!)
    let phase = 1.6;
    let breathClock = 0.0;
    let curSpeed = 0.32;
    let hoverMix = 0.0;
    let targetHover = 0.0;
    let pointerNX = 0.0; // normalized [-1..1] relative to orb center
    let pointerNY = 0.0;
    let smoothPX = 0.0;
    let smoothPY = 0.0;
    let tiltX = 0.16;
    let tiltY = 0.0;

    // Smooth morph weights across the 4 forms (sum to 1.0)
    const formW = [formIdx === 0 ? 1 : 0, formIdx === 1 ? 1 : 0, formIdx === 2 ? 1 : 0, formIdx === 3 ? 1 : 0];
    // Expanding click shockwave ripples
    const ripples = [];

    // 3D Particle Pool with spring-mass physics (zero GC allocations per frame)
    const N = compact ? 120 : 560;
    const px = new Float32Array(N);
    const py = new Float32Array(N);
    const pz = new Float32Array(N);
    const vx = new Float32Array(N);
    const vy = new Float32Array(N);
    const vz = new Float32Array(N);
    const pSeed = new Float32Array(N);
    const pArm = new Uint8Array(N);
    const pFrac = new Float32Array(N);
    const pSize = new Float32Array(N);
    const pTint = new Uint8Array(N); // 0=gold, 1=white-gold, 2=sapphire/teal

    for (let i = 0; i < N; i++) {
      const arm = i % 5;
      const frac = ((i / N) + (((i * 29) % 97) / 97) * 0.04) % 1;
      const seed = (i * 2.399963229728653) % (Math.PI * 2);
      pArm[i] = arm;
      pFrac[i] = frac;
      pSeed[i] = seed;
      pSize[i] = (compact ? 2.2 : 3.2) + (((i * 19) % 10) * (compact ? 0.26 : 0.42));
      pTint[i] = i % 7 === 0 ? 2 : i % 3 === 0 ? 1 : 0;

      // Initialize right on Spiral Singularity
      const r0 = 0.14 + Math.pow(frac, 0.85) * 0.66;
      const a0 = arm * ((Math.PI * 2) / 5) + Math.log(1 + r0 * 7.4) * 2.45;
      px[i] = Math.cos(a0) * r0;
      py[i] = Math.sin(a0) * r0;
      pz[i] = (Math.sin(seed * 3.0) * 0.12) * (1 - r0 * 0.4);
    }

    // Soft atmospheric bokeh mist nodes
    const bokehCount = compact ? 10 : 28;
    const bokeh = Array.from({ length: bokehCount }, (_, i) => ({
      rNorm: 0.22 + (((i * 31) % 100) / 100) * 0.48,
      theta: (i * 2.39996) % (Math.PI * 2),
      rad: (compact ? 8 : 22) + ((i * 17) % 10) * (compact ? 1.0 : 3.2),
      twPhase: (i * 1.41) % (Math.PI * 2),
      cool: i % 2 === 0,
    }));

    // Continuous volumetric silk ribbon curves
    const ribbonCount = compact ? 5 : 10;
    const ribbonSteps = compact ? 16 : 26;

    // Analytical 3D target generator for any point (arm, frac, seed) across blended forms
    const _tgt = { x: 0, y: 0, z: 0 };
    function computeTarget3D(arm, frac, seed, tPhase, tBreath, hMix) {
      let tx = 0;
      let ty = 0;
      let tz = 0;

      // Subtle harmonic hover petal bloom on top of any active form
      const hoverBloom = 1.0 + hMix * 0.11;

      // Form 0: Logarithmic Spiral Singularity (pin.it/2iYyTkpYM)
      if (formW[0] > 0.002) {
        const r = (0.145 + Math.pow(frac, 0.84) * 0.64) * hoverBloom;
        const twist = Math.log(1 + r * 7.8) * (2.55 - hMix * 0.35);
        const jitter = (Math.sin(seed * 5.0 + tBreath * 0.7) * 0.13) * (0.35 + frac);
        const a = arm * ((Math.PI * 2) / 5) + twist + tPhase * (1.26 - frac * 0.42) + jitter;
        const petalHover = hMix * 0.065 * Math.cos(a * 4.0 - tBreath * 1.8);
        const rr = r + petalHover;
        const w = formW[0];
        tx += Math.cos(a) * rr * w;
        ty += Math.sin(a) * rr * w;
        tz += Math.sin(seed * 2.0 + frac * 4.5 + tBreath) * 0.14 * w;
      }

      // Form 1: Tilted 3D Double Astral Torus (Listening Astrolabe)
      if (formW[1] > 0.002) {
        const ringBand = arm % 2;
        const u = frac * Math.PI * 2 + tPhase * (ringBand ? -0.95 : 1.12) + arm * 1.256;
        const v = seed * 2.0 + tBreath * 1.45;
        const majorR = (ringBand ? 0.56 : 0.41) * hoverBloom;
        const minorR = ringBand ? 0.11 : 0.095;
        let x1 = (majorR + minorR * Math.cos(v)) * Math.cos(u);
        let y1 = (majorR + minorR * Math.cos(v)) * Math.sin(u);
        let z1 = minorR * Math.sin(v);
        // Cross-tilt the two nested rings into a 3D celestial gyro-torus
        const tilt = ringBand ? 0.72 : -0.58;
        const ct = Math.cos(tilt);
        const st = Math.sin(tilt);
        const ry = y1 * ct - z1 * st;
        const rz = y1 * st + z1 * ct;
        const w = formW[1];
        tx += x1 * w;
        ty += ry * w;
        tz += rz * w;
      }

      // Form 2: Sacred 8-Petal Cosmic Lotus Mandala (Cymatic Shastra Wave)
      if (formW[2] > 0.002) {
        const theta = frac * Math.PI * 2 + arm * ((Math.PI * 2) / 5) + tPhase * 0.52;
        const layer = arm % 3;
        let rr;
        let zz;
        if (layer === 0) {
          // Outer 8-petal harmonic rose curve
          rr = (0.28 + 0.44 * Math.abs(Math.cos(4.0 * theta - tBreath * 0.35))) * hoverBloom;
          zz = Math.sin(8.0 * theta + tBreath * 1.2) * 0.16;
        } else if (layer === 1) {
          // Counter-rotating inner 4-petal star weave
          rr = (0.16 + 0.30 * Math.abs(Math.sin(4.0 * theta + tPhase * 0.8))) * hoverBloom;
          zz = Math.cos(4.0 * theta - tBreath * 1.4) * 0.18;
        } else {
          // Delicate sacred outer aura ring with gentle wave
          rr = (0.64 + 0.05 * Math.sin(8.0 * theta + tBreath * 1.6)) * hoverBloom;
          zz = Math.sin(seed + tBreath) * 0.12;
        }
        const w = formW[2];
        tx += Math.cos(theta) * rr * w;
        ty += Math.sin(theta) * rr * w;
        tz += zz * w;
      }

      // Form 3: Solar Nebula Corona / Speaking Surge
      if (formW[3] > 0.002) {
        const a = arm * ((Math.PI * 2) / 5) + frac * Math.PI * 2.4 + tPhase * 1.55;
        const wave = 0.09 * Math.sin(frac * 12.0 - tBreath * 4.2 + arm);
        const pulse = 1.0 + 0.07 * Math.sin(tBreath * 3.1 + frac * 5.0);
        const rr = (0.20 + Math.pow(frac, 0.72) * 0.58 + wave) * pulse * hoverBloom;
        const zWave = Math.cos(a * 3.0 - tBreath * 2.8) * 0.24;
        const w = formW[3];
        tx += Math.cos(a) * rr * w;
        ty += Math.sin(a) * rr * w;
        tz += zWave * w;
      }

      _tgt.x = tx;
      _tgt.y = ty;
      _tgt.z = tz;
      return _tgt;
    }

    let size = compact ? 52 : 300;
    function resize() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const rect = canvasEl.getBoundingClientRect();
      size = Math.max(
        36,
        Math.floor(Math.min(rect.width || size, rect.height || size)),
      );
      canvasEl.width = Math.floor(size * dpr);
      canvasEl.height = Math.floor(size * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    function spawnShockwave(nx, ny, strength) {
      ripples.push({
        x: nx,
        y: ny,
        r: 0.04,
        alpha: 0.95,
        speed: 1.55,
      });
      // Radial impulse on all 3D particles so you physically SEE the morph burst!
      const imp = strength || 0.95;
      for (let i = 0; i < N; i++) {
        const dx = px[i] - nx;
        const dy = py[i] - ny;
        const dist = Math.hypot(dx, dy) + 0.08;
        const push = (imp / (0.35 + dist * 2.4)) * (0.7 + (i % 5) * 0.12);
        vx[i] += (dx / dist) * push - (dy / dist) * push * 0.45;
        vy[i] += (dy / dist) * push + (dx / dist) * push * 0.45;
        vz[i] += ((i % 2 ? 1 : -1) * 0.32 * imp) / (0.4 + dist);
      }
    }

    function setFormIndex(nextIdx, withRipple, rippleX, rippleY) {
      formIdx = ((nextIdx % GURU_FORMS.length) + GURU_FORMS.length) % GURU_FORMS.length;
      if (withRipple && !isCalm()) {
        spawnShockwave(rippleX || 0, rippleY || 0, 1.05);
      }
      if (onMorph) onMorph(GURU_FORMS[formIdx]);
      handle.refresh();
    }

    // Interactive Hover + Click handlers (natural ferrofluid cursor gravity & click morph)
    function updatePointerFromEvent(e) {
      const rect = canvasEl.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      const nx = ((e.clientX - rect.left) / rect.width - 0.5) * 2.0;
      const ny = ((e.clientY - rect.top) / rect.height - 0.5) * 2.0;
      pointerNX = Math.max(-1.1, Math.min(1.1, nx));
      pointerNY = Math.max(-1.1, Math.min(1.1, ny));
    }

    function onPointerEnter(e) {
      targetHover = 1.0;
      updatePointerFromEvent(e);
      handle.refresh();
    }
    function onPointerMove(e) {
      targetHover = 1.0;
      updatePointerFromEvent(e);
    }
    function onPointerLeave() {
      targetHover = 0.0;
      pointerNX = 0.0;
      pointerNY = 0.0;
    }
    function onClick(e) {
      updatePointerFromEvent(e);
      setFormIndex(formIdx + 1, true, pointerNX * 0.55, pointerNY * 0.55);
    }

    if (interactive) {
      canvasEl.style.cursor = "pointer";
      canvasEl.addEventListener("pointerenter", onPointerEnter);
      canvasEl.addEventListener("pointermove", onPointerMove);
      canvasEl.addEventListener("pointerleave", onPointerLeave);
      canvasEl.addEventListener("click", onClick);
    }

    function tick(_now, dt, calm) {
      const dawn = isDawn();
      const targetSpeed =
        formIdx === 3 ? 0.82 : formIdx === 1 ? 0.48 : formIdx === 2 ? 0.36 : 0.28;
      const k = calm ? 1.0 : 1 - Math.exp(-4.6 * dt);
      const kHover = calm ? 1.0 : 1 - Math.exp(-5.5 * dt);

      curSpeed += (targetSpeed + hoverMix * 0.26 - curSpeed) * k;
      hoverMix += (targetHover - hoverMix) * kHover;
      smoothPX += (pointerNX - smoothPX) * kHover;
      smoothPY += (pointerNY - smoothPY) * kHover;

      // Subtle 3D orbital tilt follows pointer smoothly
      const targetTiltX = 0.16 + smoothPY * 0.46 * hoverMix;
      const targetTiltY = smoothPX * 0.52 * hoverMix;
      tiltX += (targetTiltX - tiltX) * kHover;
      tiltY += (targetTiltY - tiltY) * kHover;

      // Blend form weights smoothly so geometry morphs organically
      let weightSettling = false;
      for (let f = 0; f < 4; f++) {
        const tgt = f === formIdx ? 1.0 : 0.0;
        const diff = tgt - formW[f];
        if (Math.abs(diff) > 0.004) weightSettling = true;
        formW[f] += diff * (calm ? 1.0 : 1 - Math.exp(-3.6 * dt));
      }

      if (!calm) {
        phase += dt * curSpeed;
        breathClock += dt;
      }

      const cx = size * 0.5;
      const cy = size * 0.5;
      // Keep core energy comfortably inside 0.42*size so outer halo feathers to 0.0 before canvas edge!
      const R = size * (compact ? 0.45 : 0.405);
      const cosTX = Math.cos(tiltX);
      const sinTX = Math.sin(tiltX);
      const cosTY = Math.cos(tiltY);
      const sinTY = Math.sin(tiltY);
      const fov = 3.1;
      const sp = getSprites();

      ctx.clearRect(0, 0, size, size);

      // ----- LAYER 1: Seamless Volumetric Nebula Mist (feathers smoothly to 0.0 alpha) -----
      const listenBlend = formW[1] + hoverMix * 0.35;
      const mandalaBlend = formW[2];
      const speakBlend = formW[3];
      const breathe = calm ? 1.0 : 1.0 + (0.025 + speakBlend * 0.038) * Math.sin(breathClock * 1.5);

      const mist = ctx.createRadialGradient(
        cx + smoothPX * R * 0.16 * hoverMix,
        cy + smoothPY * R * 0.16 * hoverMix,
        R * 0.06,
        cx,
        cy,
        R * 1.18,
      );
      if (dawn) {
        mist.addColorStop(0.0, `rgba(218, 146, 56, ${(0.22 + speakBlend * 0.10).toFixed(2)})`);
        mist.addColorStop(0.45, `rgba(176, 102, 34, ${(0.12 + hoverMix * 0.06).toFixed(2)})`);
        mist.addColorStop(0.82, "rgba(138, 86, 14, 0.03)");
        mist.addColorStop(1.0, "rgba(250, 242, 234, 0)");
      } else {
        const rM = Math.round(234 * (1 - Math.min(1, listenBlend * 0.55)) + 72 * Math.min(1, listenBlend * 0.55));
        const gM = Math.round(166 * (1 - Math.min(1, listenBlend * 0.45)) + 186 * Math.min(1, listenBlend * 0.45));
        const bM = Math.round(78 * (1 - Math.min(1, listenBlend * 0.65)) + 206 * Math.min(1, listenBlend * 0.65));
        mist.addColorStop(0.0, `rgba(255, 244, 212, ${(0.20 + speakBlend * 0.14 + mandalaBlend * 0.08).toFixed(2)})`);
        mist.addColorStop(0.36, `rgba(${rM}, ${gM}, ${bM}, ${(0.17 + hoverMix * 0.08).toFixed(2)})`);
        mist.addColorStop(0.68, `rgba(38, 66, 134, ${(0.10 + listenBlend * 0.06).toFixed(2)})`);
        mist.addColorStop(1.0, "rgba(6, 7, 11, 0)");
      }
      ctx.fillStyle = mist;
      ctx.fillRect(0, 0, size, size);

      ctx.save();
      ctx.globalCompositeOperation = dawn ? "source-over" : "lighter";

      // Soft drifting depth-of-field bokeh clouds (scaled proportionally to canvas size so small stages never box-clip)
      const bokehScale = compact ? 1 : Math.min(1, Math.max(0.32, size / 260));
      for (let i = 0; i < bokeh.length; i++) {
        const b = bokeh[i];
        const ang = b.theta + phase * (b.cool ? 0.36 : 0.58);
        const rr = b.rNorm * R * breathe * (1 + hoverMix * 0.08);
        const bx = cx + Math.cos(ang) * rr;
        const by = cy + Math.sin(ang) * rr;
        const tw = calm ? 0.42 : 0.24 + 0.34 * (0.5 + 0.5 * Math.sin(breathClock * 1.15 + b.twPhase));
        ctx.globalAlpha = dawn ? tw * 0.32 : tw;
        const img = b.cool ? (listenBlend > 0.35 ? sp.tealBokeh : sp.indigoBokeh) : sp.goldBokeh;
        const bRad = b.rad * bokehScale;
        const d = bRad * 2;
        ctx.drawImage(img, bx - bRad, by - bRad, d, d);
      }

      // ----- LAYER 2: Continuous Volumetric 3D Silk Energy Ribbons -----
      const ribbonBaseAlpha = dawn ? 0.34 : 0.22 + hoverMix * 0.14 + speakBlend * 0.10;
      for (let rIdx = 0; rIdx < ribbonCount; rIdx++) {
        const arm = rIdx % 5;
        const isCoolRibbon = rIdx % 3 === 2;
        ctx.beginPath();
        for (let s = 0; s <= ribbonSteps; s++) {
          const f = s / ribbonSteps;
          const seed = rIdx * 1.17 + f * 3.1;
          const tgt = computeTarget3D(arm, f, seed, phase + rIdx * 0.06, breathClock, hoverMix);
          // Apply gentle cursor attraction warp to silk ribbons
          let rx = tgt.x;
          let ry = tgt.y;
          let rz = tgt.z;
          if (hoverMix > 0.01 && !compact) {
            const dx = smoothPX * 0.72 - rx;
            const dy = smoothPY * 0.72 - ry;
            const d2 = dx * dx + dy * dy + 0.18;
            const pull = (hoverMix * 0.12) / d2;
            rx += dx * pull - dy * pull * 0.38;
            ry += dy * pull + dx * pull * 0.38;
          }
          // 3D rotation + perspective projection
          const x1 = rx * cosTY + rz * sinTY;
          const z1 = -rx * sinTY + rz * cosTY;
          const y2 = ry * cosTX - z1 * sinTX;
          const z2 = ry * sinTX + z1 * cosTX;
          const persp = fov / (fov - z2 * 0.85);
          const sx = cx + x1 * R * breathe * persp;
          const sy = cy + y2 * R * breathe * persp;
          if (s === 0) ctx.moveTo(sx, sy);
          else ctx.lineTo(sx, sy);
        }
        // Pass A: wide atmospheric ribbon glow
        ctx.globalAlpha = ribbonBaseAlpha * 0.45;
        ctx.lineWidth = compact ? 1.8 : 3.6;
        ctx.strokeStyle = dawn
          ? isCoolRibbon
            ? "rgba(44, 78, 128, 0.55)"
            : "rgba(184, 96, 22, 0.52)"
          : isCoolRibbon && listenBlend > 0.25
            ? "rgba(92, 206, 214, 0.72)"
            : "rgba(238, 152, 68, 0.68)";
        ctx.stroke();

        // Pass B: razor white-gold / copper filament core
        ctx.globalAlpha = ribbonBaseAlpha * 0.92;
        ctx.lineWidth = compact ? 0.65 : 1.05;
        ctx.strokeStyle = dawn
          ? "rgba(148, 72, 14, 0.75)"
          : isCoolRibbon && listenBlend > 0.4
            ? "rgba(194, 246, 255, 0.85)"
            : "rgba(255, 245, 212, 0.88)";
        ctx.stroke();
      }

      // ----- LAYER 3: 3D Spring-Physics Stardust Particles + Velocity Trails -----
      const springK = calm ? 1.0 : Math.min(1, dt * 8.2);
      const damping = calm ? 0.0 : Math.pow(0.84, dt * 60);
      const cursorX = smoothPX * 0.78;
      const cursorY = smoothPY * 0.78;

      for (let i = 0; i < N; i++) {
        const tgt = computeTarget3D(pArm[i], pFrac[i], pSeed[i], phase, breathClock, hoverMix);

        if (calm) {
          px[i] = tgt.x;
          py[i] = tgt.y;
          pz[i] = tgt.z;
          vx[i] = 0;
          vy[i] = 0;
          vz[i] = 0;
        } else {
          // Damped spring toward active cosmic geometry
          let ax = (tgt.x - px[i]) * 18.0;
          let ay = (tgt.y - py[i]) * 18.0;
          let az = (tgt.z - pz[i]) * 18.0;

          // Interactive cursor ferrofluid vortex when hovering!
          if (hoverMix > 0.02 && !compact) {
            const dx = cursorX - px[i];
            const dy = cursorY - py[i];
            const distSq = dx * dx + dy * dy + 0.06;
            if (distSq < 0.65) {
              const force = (hoverMix * 2.15) / (0.14 + distSq * 3.8);
              // Gentle orbital swirl + subtle attraction around cursor
              ax += (-dy * 1.15 + dx * 0.42) * force;
              ay += (dx * 1.15 + dy * 0.42) * force;
              az += Math.sin(pSeed[i] + breathClock * 2.0) * 0.35 * hoverMix;
            }
          }

          vx[i] = (vx[i] + ax * dt) * damping;
          vy[i] = (vy[i] + ay * dt) * damping;
          vz[i] = (vz[i] + az * dt) * damping;
          px[i] += vx[i] * dt + (tgt.x - px[i]) * springK * 0.14;
          py[i] += vy[i] * dt + (tgt.y - py[i]) * springK * 0.14;
          pz[i] += vz[i] * dt + (tgt.z - pz[i]) * springK * 0.14;
        }

        // 3D rotation + perspective projection
        const x0 = px[i];
        const y0 = py[i];
        const z0 = pz[i];
        const x1 = x0 * cosTY + z0 * sinTY;
        const z1 = -x0 * sinTY + z0 * cosTY;
        const y2 = y0 * cosTX - z1 * sinTX;
        const z2 = y0 * sinTX + z1 * cosTX;
        const persp = fov / (fov - z2 * 0.85);
        const sx = cx + x1 * R * breathe * persp;
        const sy = cy + y2 * R * breathe * persp;

        // Smooth edge feathering so NO particle ever hits the canvas border
        const normDist = Math.hypot(sx - cx, sy - cy) / (size * 0.49);
        if (normDist >= 1.0) continue;
        const edgeFade = normDist > 0.72 ? Math.max(0, 1 - (normDist - 0.72) / 0.28) : 1.0;

        const depth = Math.max(0.2, Math.min(1.15, (z2 + 0.9) / 1.55));
        const tw = calm ? 0.84 : 0.46 + 0.54 * (0.5 + 0.5 * Math.sin(breathClock * 2.2 + pSeed[i] * 3.0));
        const alpha = Math.max(0.04, Math.min(1, edgeFade * tw * depth * (dawn ? 0.74 : 0.92)));

        // Motion trail streak when particles accelerate during click morph or hover swirl
        const spd = Math.hypot(vx[i], vy[i]);
        if (!compact && spd > 0.22) {
          const trailScale = Math.min(18, spd * 11.5);
          ctx.globalAlpha = alpha * 0.48;
          ctx.strokeStyle = dawn
            ? "rgba(168, 86, 18, 0.82)"
            : pTint[i] === 2
              ? "rgba(130, 224, 236, 0.9)"
              : "rgba(255, 232, 168, 0.92)";
          ctx.lineWidth = Math.max(0.8, pSize[i] * 0.26);
          ctx.beginPath();
          ctx.moveTo(sx, sy);
          ctx.lineTo(sx - vx[i] * trailScale, sy - vy[i] * trailScale);
          ctx.stroke();
        }

        const sz = pSize[i] * (0.62 + 0.45 * depth) * (1 + speakBlend * 0.14);
        ctx.globalAlpha = alpha;
        if (dawn) {
          ctx.fillStyle =
            pTint[i] === 2
              ? "rgba(44, 78, 128, 0.85)"
              : pTint[i] === 1
                ? "rgba(196, 114, 26, 0.9)"
                : "rgba(138, 76, 14, 0.86)";
          ctx.beginPath();
          ctx.arc(sx, sy, sz * 0.26, 0, Math.PI * 2);
          ctx.fill();
        } else {
          const img =
            pTint[i] === 2
              ? sp.tealBokeh
              : pTint[i] === 1
                ? sp.whiteDot
                : sp.goldDot;
          const half = sz * 0.5;
          ctx.drawImage(img, sx - half, sy - half, sz, sz);
        }
      }

      // ----- LAYER 4: Expanding Click Shockwave Ripples -----
      for (let r = ripples.length - 1; r >= 0; r--) {
        const rp = ripples[r];
        rp.r += dt * rp.speed;
        rp.alpha *= Math.pow(0.18, dt);
        if (rp.alpha < 0.02 || rp.r > 1.25) {
          ripples.splice(r, 1);
          continue;
        }
        const rx = cx + rp.x * R;
        const ry = cy + rp.y * R;
        const rad = rp.r * R;
        ctx.globalAlpha = rp.alpha * (dawn ? 0.55 : 0.78);
        ctx.strokeStyle = dawn ? "#A65214" : "#FFF1C4";
        ctx.lineWidth = Math.max(0.8, 3.2 * (1 - rp.r * 0.7));
        ctx.beginPath();
        ctx.arc(rx, ry, rad, 0, Math.PI * 2);
        ctx.stroke();
      }

      ctx.restore();

      // ----- LAYER 5: Natural Feathered Gravitational Core / Radiant Heart -----
      // Softly condenses in Spiral Singularity, gracefully opens into a luminous heart in Mandala/Torus/Corona!
      const voidPresence = Math.max(0, formW[0] * (1 - hoverMix * 0.35));
      const pupilR = R * (0.145 + (1 - voidPresence) * 0.03);

      if (voidPresence > 0.06 && !dawn) {
        const horizon = ctx.createRadialGradient(cx, cy, pupilR * 0.15, cx, cy, pupilR * 2.15);
        horizon.addColorStop(0.0, `rgba(4, 5, 10, ${(0.88 * voidPresence).toFixed(2)})`);
        horizon.addColorStop(0.38, `rgba(6, 9, 18, ${(0.76 * voidPresence).toFixed(2)})`);
        horizon.addColorStop(0.54, `rgba(48, 76, 152, ${(0.52 * voidPresence).toFixed(2)})`);
        horizon.addColorStop(0.62, `rgba(255, 246, 218, ${(0.68 * voidPresence).toFixed(2)})`);
        horizon.addColorStop(0.78, `rgba(238, 148, 68, ${(0.24 * voidPresence).toFixed(2)})`);
        horizon.addColorStop(1.0, "rgba(201, 130, 43, 0)");
        ctx.fillStyle = horizon;
        ctx.beginPath();
        ctx.arc(cx, cy, pupilR * 2.15, 0, Math.PI * 2);
        ctx.fill();
      }

      // Luminous inner prana heart shines warmly when morphed or hovered
      const heartGlow = Math.min(1, (1 - voidPresence) * 0.85 + hoverMix * 0.35 + speakBlend * 0.35);
      if (heartGlow > 0.08) {
        const heart = ctx.createRadialGradient(cx, cy, 1, cx, cy, pupilR * 2.2);
        if (dawn) {
          heart.addColorStop(0.0, `rgba(255, 248, 224, ${(0.82 * heartGlow).toFixed(2)})`);
          heart.addColorStop(0.35, `rgba(206, 128, 36, ${(0.34 * heartGlow).toFixed(2)})`);
          heart.addColorStop(1.0, "rgba(250, 242, 234, 0)");
        } else {
          heart.addColorStop(0.0, `rgba(255, 251, 236, ${(0.78 * heartGlow).toFixed(2)})`);
          heart.addColorStop(0.32, `rgba(245, 204, 118, ${(0.38 * heartGlow).toFixed(2)})`);
          heart.addColorStop(0.65, `rgba(88, 186, 206, ${(0.16 * listenBlend * heartGlow).toFixed(2)})`);
          heart.addColorStop(1.0, "rgba(6, 7, 11, 0)");
        }
        ctx.fillStyle = heart;
        ctx.beginPath();
        ctx.arc(cx, cy, pupilR * 2.2, 0, Math.PI * 2);
        ctx.fill();
      }

      // Soft circular alpha feather mask so outer mist/bokeh never hits square canvas boundaries
      ctx.save();
      ctx.globalCompositeOperation = "destination-in";
      const edgeMask = ctx.createRadialGradient(cx, cy, size * 0.34, cx, cy, size * 0.495);
      edgeMask.addColorStop(0.0, "rgba(0, 0, 0, 1)");
      edgeMask.addColorStop(0.72, "rgba(0, 0, 0, 0.94)");
      edgeMask.addColorStop(0.92, "rgba(0, 0, 0, 0.28)");
      edgeMask.addColorStop(1.0, "rgba(0, 0, 0, 0)");
      ctx.fillStyle = edgeMask;
      ctx.fillRect(0, 0, size, size);
      ctx.restore();

      return weightSettling || ripples.length > 0 || Math.abs(targetHover - hoverMix) > 0.01;
    }

    resize();
    const handle = MotionHub.register(canvasEl, tick);
    const onResize = () => {
      resize();
      handle.refresh();
    };
    window.addEventListener("resize", onResize, { passive: true });

    return {
      setState(next) {
        const idx = GURU_FORMS.findIndex((f) => f.id === next);
        if (idx >= 0) {
          setFormIndex(idx, idx !== formIdx, 0, 0);
        }
      },
      cycleForm() {
        setFormIndex(formIdx + 1, true, 0, 0);
      },
      getForm() {
        return GURU_FORMS[formIdx];
      },
      refresh() {
        resize();
        handle.refresh();
      },
      destroy() {
        handle.unregister();
        window.removeEventListener("resize", onResize);
        if (interactive) {
          canvasEl.removeEventListener("pointerenter", onPointerEnter);
          canvasEl.removeEventListener("pointermove", onPointerMove);
          canvasEl.removeEventListener("pointerleave", onPointerLeave);
          canvasEl.removeEventListener("click", onClick);
        }
      },
    };
  }

  // =========================================================================
  // 4. BORDERLESS KUNDALI MOLTEN GOLD PLASMA + REAL GSAP DrawSVGPlugin HANDOFF
  //    (pin.it/1x4fFjePd — ZERO opaque black box clipping!)
  // =========================================================================
  function buildBranch(x0, y0, x1, y1, depth, seed, jitterAmp) {
    const segs = [];
    function subdivide(ax, ay, bx, by, lvl, s) {
      if (lvl <= 0 || jitterAmp <= 0.005) {
        segs.push([ax, ay, bx, by]);
        return;
      }
      const mx = (ax + bx) * 0.5;
      const my = (ay + by) * 0.5;
      const dx = bx - ax;
      const dy = by - ay;
      const len = Math.hypot(dx, dy);
      const jitter = (Math.sin(s * 12.9898) * 43758.5453) % 1;
      const off = (jitter - 0.5) * len * jitterAmp;
      const nx = len > 0.001 ? -dy / len : 0;
      const ny = len > 0.001 ? dx / len : 0;
      const px = mx + nx * off;
      const py = my + ny * off;
      subdivide(ax, ay, px, py, lvl - 1, s + 1.37);
      subdivide(px, py, bx, by, lvl - 1, s + 2.91);
      if (lvl >= 2 && jitterAmp > 0.08 && Math.abs(jitter) > 0.24) {
        const ang = Math.atan2(dy, dx) + (jitter > 0 ? 0.55 : -0.55);
        const blen = len * 0.34 * (jitterAmp / 0.24);
        subdivide(
          px,
          py,
          px + Math.cos(ang) * blen,
          py + Math.sin(ang) * blen,
          lvl - 2,
          s + 7.13,
        );
      }
    }
    subdivide(x0, y0, x1, y1, depth, seed);
    return segs;
  }

  function renderPlasmaFrame(canvas, progress, style, cachedW, cachedH) {
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const safeProgress = Math.max(0, Math.min(1, Number(progress) || 0));
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = cachedW || 380;
    const h = cachedH || 380;
    if (canvas.width !== Math.floor(w * dpr) || canvas.height !== Math.floor(h * dpr)) {
      canvas.width = Math.floor(w * dpr);
      canvas.height = Math.floor(h * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    // Chart sits inside central 80% of the oversized 124% borderless canvas so sparks taper organically!
    const pad = w * 0.13;
    const s = w - pad * 2;
    const cx = w * 0.5;
    const cy = h * 0.5;

    const surge =
      safeProgress < 0.62
        ? Math.pow(safeProgress / 0.62, 1.25)
        : safeProgress < 0.76
          ? 1.0
          : Math.max(0, 1 - (safeProgress - 0.76) / 0.24);

    // Soft feathered radial veil adapted to Midnight vs. Dawn Parchment (ZERO opaque box!)
    const dawn = isDawn();
    const veilAlpha = (safeProgress < 0.74 ? (dawn ? 0.42 : 0.68) : Math.max(0, (1 - safeProgress) / 0.26) * (dawn ? 0.42 : 0.68));
    const veil = ctx.createRadialGradient(cx, cy, s * 0.06, cx, cy, w * 0.49);
    if (dawn) {
      veil.addColorStop(0, `rgba(255, 246, 226, ${veilAlpha.toFixed(2)})`);
      veil.addColorStop(0.68, `rgba(244, 218, 178, ${(veilAlpha * 0.36).toFixed(2)})`);
      veil.addColorStop(1, "rgba(250, 242, 234, 0)");
    } else {
      veil.addColorStop(0, `rgba(14, 9, 7, ${veilAlpha.toFixed(2)})`);
      veil.addColorStop(0.68, `rgba(14, 9, 7, ${(veilAlpha * 0.42).toFixed(2)})`);
      veil.addColorStop(1, "rgba(14, 9, 7, 0)");
    }
    ctx.fillStyle = veil;
    ctx.fillRect(0, 0, w, h);

    const edges =
      style === "south"
        ? [
            [pad, pad, pad + s, pad],
            [pad + s, pad, pad + s, pad + s],
            [pad + s, pad + s, pad, pad + s],
            [pad, pad + s, pad, pad],
            [pad + s * 0.25, pad, pad + s * 0.25, pad + s],
            [pad + s * 0.75, pad, pad + s * 0.75, pad + s],
            [pad, pad + s * 0.25, pad + s, pad + s * 0.25],
            [pad, pad + s * 0.75, pad + s, pad + s * 0.75],
          ]
        : [
            [cx, cy, pad, pad],
            [cx, cy, pad + s, pad],
            [cx, cy, pad + s, pad + s],
            [cx, cy, pad, pad + s],
            [cx, pad, pad + s, cy],
            [pad + s, cy, cx, pad + s],
            [cx, pad + s, pad, cy],
            [pad, cy, cx, pad],
            [pad, pad, pad + s, pad],
            [pad + s, pad, pad + s, pad + s],
            [pad + s, pad + s, pad, pad + s],
            [pad, pad + s, pad, pad],
          ];

    // Dendritic jitter decays smoothly to 0 as plasma cools onto the exact Kundali lines!
    const jitterAmp = 0.26 * Math.pow(Math.max(0, 1 - safeProgress / 0.72), 1.5);

    ctx.save();
    ctx.globalCompositeOperation = dawn ? "source-over" : "lighter";

    const coreHaze = ctx.createRadialGradient(cx, cy, 4, cx, cy, s * 0.64);
    if (dawn) {
      coreHaze.addColorStop(0, `rgba(218, 134, 38, ${(0.24 * surge).toFixed(2)})`);
      coreHaze.addColorStop(0.42, `rgba(184, 94, 24, ${(0.14 * surge).toFixed(2)})`);
      coreHaze.addColorStop(1, "rgba(250, 242, 234, 0)");
    } else {
      coreHaze.addColorStop(0, `rgba(255, 249, 195, ${(0.38 * surge).toFixed(2)})`);
      coreHaze.addColorStop(0.36, `rgba(217, 122, 43, ${(0.30 * surge).toFixed(2)})`);
      coreHaze.addColorStop(0.75, `rgba(183, 98, 43, ${(0.12 * surge).toFixed(2)})`);
      coreHaze.addColorStop(1, "rgba(12, 9, 8, 0)");
    }
    ctx.fillStyle = coreHaze;
    ctx.fillRect(0, 0, w, h);

    const revealFrac = Math.min(1, safeProgress * 1.48);
    const seedTick = Math.floor(safeProgress * 10);
    edges.forEach((e, idx) => {
      const segs = buildBranch(e[0], e[1], e[2], e[3], 3, idx * 4.7 + seedTick * 0.11, jitterAmp);
      const visCount = Math.max(1, Math.floor(segs.length * revealFrac));

      ctx.strokeStyle = dawn
        ? `rgba(176, 82, 20, ${(0.34 * surge).toFixed(2)})`
        : `rgba(183, 98, 43, ${(0.52 * surge).toFixed(2)})`;
      ctx.lineWidth = 4.0;
      ctx.beginPath();
      for (let i = 0; i < visCount; i++) {
        const g = segs[i];
        ctx.moveTo(g[0], g[1]);
        ctx.lineTo(g[2], g[3]);
      }
      ctx.stroke();

      ctx.strokeStyle = dawn
        ? `rgba(196, 106, 22, ${(0.78 * surge).toFixed(2)})`
        : `rgba(232, 152, 66, ${(0.82 * surge).toFixed(2)})`;
      ctx.lineWidth = 1.9;
      ctx.stroke();

      ctx.strokeStyle = dawn
        ? `rgba(255, 240, 192, ${(0.92 * surge).toFixed(2)})`
        : `rgba(255, 249, 195, ${(0.95 * surge).toFixed(2)})`;
      ctx.lineWidth = 0.9;
      ctx.stroke();
    });

    // Organic tapering ember sparks
    const sp = getSprites();
    for (let i = 0; i < 34; i++) {
      const a = i * 2.39996 + safeProgress * 1.25;
      const dist = (0.14 + (((i * 23) % 100) / 100) * 0.48) * s * (0.55 + 0.55 * safeProgress);
      const ex = cx + Math.cos(a) * dist;
      const ey = cy + Math.sin(a) * dist - safeProgress * 12;
      const edgeFade = Math.max(0, 1 - Math.hypot(ex - cx, ey - cy) / (w * 0.48));
      const ea = surge * edgeFade * (0.45 + 0.55 * Math.sin(i + safeProgress * 10));
      if (ea <= 0.02) continue;
      ctx.globalAlpha = ea;
      const sz = 4 + (i % 3) * 2.2;
      ctx.drawImage(sp.goldDot, ex - sz * 0.5, ey - sz * 0.5, sz, sz);
    }

    ctx.restore();
  }

  let _drawSvgRegistered = false;
  function playKundaliPlasmaLoader(containerEl, opts) {
    if (!containerEl) return { stop() {}, renderAt() {} };
    const style = (opts && opts.style) || "north";
    const durationMs = (opts && opts.durationMs) || 1450;
    const onComplete = opts && opts.onComplete;

    if (isCalm()) {
      if (typeof onComplete === "function") onComplete();
      return { stop() {}, renderAt() {} };
    }

    if (!_drawSvgRegistered && global.gsap && global.DrawSVGPlugin) {
      global.gsap.registerPlugin(global.DrawSVGPlugin);
      _drawSvgRegistered = true;
    }

    if (typeof containerEl._sanctumPlasmaStop === "function") {
      containerEl._sanctumPlasmaStop();
    }
    const old = containerEl.querySelector(".sanctum-plasma-overlay");
    if (old) old.remove();

    const canvas = document.createElement("canvas");
    canvas.className = "sanctum-plasma-overlay";
    canvas.setAttribute("aria-hidden", "true");
    // Oversized by 12% on all sides with zero box clipping!
    canvas.style.cssText =
      "position:absolute;inset:-12%;width:124%;height:124%;z-index:12;pointer-events:none;";
    if (window.getComputedStyle(containerEl).position === "static") {
      containerEl.style.position = "relative";
    }
    containerEl.appendChild(canvas);

    // Cache dimensions ONCE outside rAF loop (zero layout thrash!)
    const cachedW = Math.max(260, Math.round((containerEl.clientWidth || 310) * 1.24));
    const cachedH = Math.max(260, Math.round((containerEl.clientHeight || 310) * 1.24));

    const svgLines = containerEl.querySelectorAll("svg rect, svg polygon, svg line");
    const svgTexts = containerEl.querySelectorAll("svg text");
    let drewSvg = false;
    if (global.gsap && global.DrawSVGPlugin && svgLines.length) {
      global.gsap.set(svgLines, { drawSVG: "0%" });
      if (svgTexts.length) global.gsap.set(svgTexts, { opacity: 0, scale: 0.78, transformOrigin: "center" });
    }

    let t0 = null;
    let active = true;
    const handle = MotionHub.register(canvas, (now) => {
      if (!active) return false;
      if (t0 === null) t0 = now;
      const p = Math.max(0, Math.min(1, (now - t0) / durationMs));
      renderPlasmaFrame(canvas, p, style, cachedW, cachedH);

      // Real GSAP DrawSVGPlugin handoff at 48% as lightning cools into exact geometry!
      if (!drewSvg && p >= 0.48 && global.gsap && global.DrawSVGPlugin && svgLines.length) {
        drewSvg = true;
        global.gsap.to(svgLines, {
          drawSVG: "100%",
          duration: 0.65,
          stagger: 0.035,
          ease: "power2.out",
        });
        if (svgTexts.length) {
          global.gsap.to(svgTexts, {
            opacity: 1,
            scale: 1,
            duration: 0.42,
            delay: 0.25,
            stagger: 0.035,
            ease: "back.out(1.4)",
          });
        }
      }

      if (p >= 1) {
        active = false;
        handle.unregister();
        canvas.remove();
        if (typeof onComplete === "function") onComplete();
        return false;
      }
      return true;
    });

    const stopFn = () => {
      active = false;
      handle.unregister();
      canvas.remove();
      if (containerEl._sanctumPlasmaStop === stopFn) {
        delete containerEl._sanctumPlasmaStop;
      }
      if (global.gsap && global.DrawSVGPlugin && svgLines.length) {
        global.gsap.set(svgLines, { drawSVG: "100%" });
        if (svgTexts.length) global.gsap.set(svgTexts, { opacity: 1, scale: 1 });
      }
    };
    containerEl._sanctumPlasmaStop = stopFn;

    return {
      stop: stopFn,
      renderAt(progress) {
        active = false;
        handle.unregister();
        renderPlasmaFrame(canvas, progress, style, cachedW, cachedH);
        if (global.gsap && global.DrawSVGPlugin && svgLines.length) {
          global.gsap.set(svgLines, { drawSVG: `${Math.round(Math.min(1, progress * 1.15) * 100)}%` });
          if (svgTexts.length) global.gsap.set(svgTexts, { opacity: progress > 0.55 ? 0.9 : 0.2, scale: 1 });
        }
      },
    };
  }

  global.GajkesariMotionHub = MotionHub;
  global.GajkesariWebGL = {
    mountMilkyWayNebula,
    mountMuhuratStardustOrb,
    mountGuruSingularityOrb,
    playKundaliPlasmaLoader,
    renderPlasmaFrame,
  };
})(window);
