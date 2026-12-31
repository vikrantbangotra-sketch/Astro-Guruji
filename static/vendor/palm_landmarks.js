/*
 * static/vendor/palm_landmarks.js
 *
 * Self-Hosted On-Device MediaPipe HandLandmarker (Apache-2.0, zero CDN calls,
 * zero images ever uploaded externally) + Real-Time 30 FPS Portrait Mode
 * Auto-Focus on Palm with Smooth Background Blur (Bokeh).
 *
 * Assets served strictly from local /static/vendor/mediapipe/.
 */
(function (global) {
  "use strict";

  const MP_BUNDLE_URL = "/static/vendor/mediapipe/vision_bundle.mjs";
  const MP_WASM_DIR = "/static/vendor/mediapipe/wasm";
  const MP_MODEL_URL = "/static/vendor/mediapipe/hand_landmarker.task";

  const HAND_CONNECTIONS = [
    [0, 1], [1, 2], [2, 3], [3, 4],
    [0, 5], [5, 6], [6, 7], [7, 8],
    [5, 9], [9, 10], [10, 11], [11, 12],
    [9, 13], [13, 14], [14, 15], [15, 16],
    [13, 17], [17, 18], [18, 19], [19, 20],
    [0, 17],
  ];

  const PALM_POLY_IDX = [0, 1, 2, 5, 9, 13, 17];

  let mpModulePromise = null;
  let imageLandmarkerPromise = null;
  let videoLandmarkerPromise = null;

  function loadModule() {
    if (!mpModulePromise) {
      mpModulePromise = import(MP_BUNDLE_URL);
    }
    return mpModulePromise;
  }

  async function createLandmarker(runningMode) {
    const mod = await loadModule();
    const { FilesetResolver, HandLandmarker } = mod;
    const vision = await FilesetResolver.forVisionTasks(MP_WASM_DIR);
    try {
      return await HandLandmarker.createFromOptions(vision, {
        baseOptions: { modelAssetPath: MP_MODEL_URL, delegate: "GPU" },
        runningMode,
        numHands: 2,
        minHandDetectionConfidence: 0.52,
        minHandPresenceConfidence: 0.50,
        minTrackingConfidence: 0.50,
      });
    } catch (_) {
      return await HandLandmarker.createFromOptions(vision, {
        baseOptions: { modelAssetPath: MP_MODEL_URL, delegate: "CPU" },
        runningMode,
        numHands: 2,
        minHandDetectionConfidence: 0.52,
        minHandPresenceConfidence: 0.50,
        minTrackingConfidence: 0.50,
      });
    }
  }

  function getImageLandmarker() {
    if (!imageLandmarkerPromise) imageLandmarkerPromise = createLandmarker("IMAGE");
    return imageLandmarkerPromise;
  }

  function getVideoLandmarker() {
    if (!videoLandmarkerPromise) videoLandmarkerPromise = createLandmarker("VIDEO");
    return videoLandmarkerPromise;
  }

  function dist2(a, b) {
    return Math.hypot(a.x - b.x, a.y - b.y);
  }

  function evaluateHandGeometry(lm) {
    if (!lm || lm.length !== 21) {
      return { handFound: false, openPalm: false, insideFrame: false, wellSized: false, center: { x: 0.5, y: 0.5 }, coverage: 0 };
    }
    const w = lm[0];
    const ratios = [
      dist2(lm[8], w) / Math.max(0.01, dist2(lm[5], w)),
      dist2(lm[12], w) / Math.max(0.01, dist2(lm[9], w)),
      dist2(lm[16], w) / Math.max(0.01, dist2(lm[13], w)),
      dist2(lm[20], w) / Math.max(0.01, dist2(lm[17], w)),
    ];
    const avgRatio = ratios.reduce((a, b) => a + b, 0) / ratios.length;
    const openPalm = avgRatio >= 1.48 && ratios.every((r) => r >= 1.24);

    let minX = 1, maxX = 0, minY = 1, maxY = 0;
    lm.forEach((p) => {
      if (p.x < minX) minX = p.x;
      if (p.x > maxX) maxX = p.x;
      if (p.y < minY) minY = p.y;
      if (p.y > maxY) maxY = p.y;
    });
    const coverage = Math.max(0, maxX - minX) * Math.max(0, maxY - minY);
    const wellSized = coverage >= 0.06 && coverage <= 0.80;
    const palmInside = PALM_POLY_IDX.every((idx) => {
      const p = lm[idx];
      return p.x >= 0.02 && p.x <= 0.98 && p.y >= 0.02 && p.y <= 0.98;
    });

    const cx = (lm[0].x + lm[5].x + lm[9].x + lm[13].x + lm[17].x) / 5;
    const cy = (lm[0].y + lm[5].y + lm[9].y + lm[13].y + lm[17].y) / 5;
    return {
      handFound: true,
      openPalm,
      insideFrame: palmInside,
      wellSized,
      coverage: Number(coverage.toFixed(3)),
      center: { x: cx, y: cy },
      ready: openPalm && palmInside && wellSized,
    };
  }

  function convexHull(pts) {
    if (pts.length <= 3) return pts.slice();
    const sorted = pts.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    const cross = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
    const lower = [];
    for (const p of sorted) {
      while (lower.length >= 2 && cross(lower[lower.length - 2], lower[lower.length - 1], p) <= 0) lower.pop();
      lower.push(p);
    }
    const upper = [];
    for (let i = sorted.length - 1; i >= 0; i--) {
      const p = sorted[i];
      while (upper.length >= 2 && cross(upper[upper.length - 2], upper[upper.length - 1], p) <= 0) upper.pop();
      upper.push(p);
    }
    lower.pop();
    upper.pop();
    return lower.concat(upper);
  }

  function expandHull(hull, padPx) {
    if (hull.length < 3) return hull;
    const cx = hull.reduce((s, p) => s + p[0], 0) / hull.length;
    const cy = hull.reduce((s, p) => s + p[1], 0) / hull.length;
    return hull.map(([x, y]) => {
      const dx = x - cx;
      const dy = y - cy;
      const d = Math.hypot(dx, dy) || 1;
      return [x + (dx / d) * padPx, y + (dy / d) * padPx];
    });
  }

  function traceSmoothClosedPath(ctx, pts) {
    if (pts.length < 3) return;
    const n = pts.length;
    ctx.beginPath();
    const mid0x = (pts[n - 1][0] + pts[0][0]) / 2;
    const mid0y = (pts[n - 1][1] + pts[0][1]) / 2;
    ctx.moveTo(mid0x, mid0y);
    for (let i = 0; i < n; i++) {
      const p = pts[i];
      const next = pts[(i + 1) % n];
      const mx = (p[0] + next[0]) / 2;
      const my = (p[1] + next[1]) / 2;
      ctx.quadraticCurveTo(p[0], p[1], mx, my);
    }
    ctx.closePath();
  }

  /**
   * Apply hardware continuous auto-focus / auto-exposure / white-balance where supported.
   */
  async function applyContinuousFocus(stream) {
    try {
      const track = stream && stream.getVideoTracks && stream.getVideoTracks()[0];
      if (!track || !track.getCapabilities || !track.applyConstraints) return;
      const caps = track.getCapabilities();
      const adv = {};
      if (Array.isArray(caps.focusMode) && caps.focusMode.includes("continuous")) adv.focusMode = "continuous";
      if (Array.isArray(caps.exposureMode) && caps.exposureMode.includes("continuous")) adv.exposureMode = "continuous";
      if (Array.isArray(caps.whiteBalanceMode) && caps.whiteBalanceMode.includes("continuous")) adv.whiteBalanceMode = "continuous";
      if (Object.keys(adv).length) {
        await track.applyConstraints({ advanced: [adv] });
      }
    } catch (_) {}
  }

  /**
   * Detect exact 21 hand landmarks on an uploaded/captured static <img> or <canvas>.
   * Returns { landmarks: [[x,y],...], handedness: "left"|"right"|"unknown", geo, error? }
   */
  async function detectImage(mediaEl) {
    try {
      const landmarker = await getImageLandmarker();
      const res = landmarker.detect(mediaEl);
      if (!res || !res.landmarks || !res.landmarks.length) {
        return { landmarks: null, handedness: "unknown", geo: { handFound: false }, error: null };
      }
      // Pick the largest detected hand if multiple appear
      let bestIdx = 0;
      let bestCov = -1;
      res.landmarks.forEach((lm, idx) => {
        const g = evaluateHandGeometry(lm);
        if (g.coverage > bestCov) {
          bestCov = g.coverage;
          bestIdx = idx;
        }
      });
      const rawLm = res.landmarks[bestIdx];
      const geo = evaluateHandGeometry(rawLm);
      const handArr = res.handedness && res.handedness[bestIdx] && res.handedness[bestIdx][0];
      const cat = handArr && handArr.categoryName ? String(handArr.categoryName).toLowerCase() : "unknown";
      // MediaPipe reports handedness from camera perspective; backend also double-checks thumb side!
      const handedness = cat === "left" || cat === "right" ? cat : "unknown";
      return {
        landmarks: rawLm.map((p) => [Number(p.x.toFixed(5)), Number(p.y.toFixed(5))]),
        handedness,
        geo,
        handCount: res.landmarks.length,
        error: null,
      };
    } catch (err) {
      return { landmarks: null, handedness: "unknown", geo: { handFound: false }, error: err && err.message ? err.message : "Hand tracker unavailable" };
    }
  }

  /**
   * Start live 30 FPS Portrait Mode Auto-Focus + Background Blur (Bokeh) webcam tracker.
   */
  function startLiveTracking(videoEl, canvasEl, options) {
    const opts = options || {};
    let blurBg = opts.blurBg !== false;
    let autoCapture = opts.autoCapture !== false;
    const mirror = opts.mirror !== false;
    const onState = typeof opts.onState === "function" ? opts.onState : () => {};
    const onSteadyLock = typeof opts.onSteadyLock === "function" ? opts.onSteadyLock : () => {};

    const ctx = canvasEl.getContext("2d");
    const blurCanvas = document.createElement("canvas");
    const blurCtx = blurCanvas.getContext("2d");

    let active = true;
    let rafId = 0;
    let landmarker = null;
    let lastVideoTime = -1;
    let lastRawLm = null;
    let lastHandedness = "unknown";
    let prevCenter = null;
    let steadySince = 0;
    let lockFired = false;

    getVideoLandmarker()
      .then((lm) => {
        if (active) landmarker = lm;
      })
      .catch(() => {
        if (active) onState({ ready: false, handFound: false, trackerError: true });
      });

    function drawFrame(now) {
      if (!active) return;
      rafId = requestAnimationFrame(drawFrame);

      const vw = videoEl.videoWidth || 0;
      const vh = videoEl.videoHeight || 0;
      if (!vw || !vh) return;

      if (canvasEl.width !== vw || canvasEl.height !== vh) {
        canvasEl.width = vw;
        canvasEl.height = vh;
        blurCanvas.width = Math.max(160, Math.round(vw * 0.35));
        blurCanvas.height = Math.max(120, Math.round(vh * 0.35));
      }

      if (landmarker && videoEl.currentTime !== lastVideoTime) {
        lastVideoTime = videoEl.currentTime;
        try {
          const det = landmarker.detectForVideo(videoEl, now);
          if (det && det.landmarks && det.landmarks.length) {
            let bestIdx = 0;
            let bestCov = -1;
            det.landmarks.forEach((lm, idx) => {
              const g = evaluateHandGeometry(lm);
              if (g.coverage > bestCov) {
                bestCov = g.coverage;
                bestIdx = idx;
              }
            });
            lastRawLm = det.landmarks[bestIdx];
            const hCat = det.handedness && det.handedness[bestIdx] && det.handedness[bestIdx][0];
            lastHandedness = hCat && hCat.categoryName ? String(hCat.categoryName).toLowerCase() : "unknown";
          } else {
            lastRawLm = null;
            lastHandedness = "unknown";
          }
        } catch (_) {}
      }

      const geo = evaluateHandGeometry(lastRawLm);
      const dispLm = lastRawLm
        ? lastRawLm.map((p) => [mirror ? (1 - p.x) * vw : p.x * vw, p.y * vh])
        : null;

      // Track steady-hand duration for green auto-focus lock
      let steadyPct = 0;
      if (geo.ready) {
        if (prevCenter && Math.hypot(geo.center.x - prevCenter.x, geo.center.y - prevCenter.y) < 0.016) {
          if (!steadySince) steadySince = now;
          steadyPct = Math.min(1, (now - steadySince) / 650);
          if (autoCapture && steadyPct >= 1 && !lockFired) {
            lockFired = true;
            onSteadyLock({ landmarks: lastRawLm.map((p) => [p.x, p.y]), handedness: lastHandedness });
          }
        } else {
          steadySince = now;
          lockFired = false;
        }
        prevCenter = geo.center;
      } else {
        steadySince = 0;
        prevCenter = null;
        lockFired = false;
      }

      onState(Object.assign({}, geo, { steadyPct, handCount: lastRawLm ? 1 : 0, trackerLoaded: !!landmarker }));

      // 1. Background Layer (Smooth Portrait Bokeh Blur when blurBg is ON!)
      ctx.save();
      if (blurBg && blurCtx) {
        const bw = blurCanvas.width;
        const bh = blurCanvas.height;
        blurCtx.save();
        blurCtx.clearRect(0, 0, bw, bh);
        if (mirror) {
          blurCtx.translate(bw, 0);
          blurCtx.scale(-1, 1);
        }
        blurCtx.filter = dispLm ? "blur(9px) brightness(0.56)" : "blur(5px) brightness(0.76)";
        blurCtx.drawImage(videoEl, 0, 0, bw, bh);
        blurCtx.restore();
        ctx.drawImage(blurCanvas, 0, 0, vw, vh);
      } else {
        if (mirror) {
          ctx.translate(vw, 0);
          ctx.scale(-1, 1);
        }
        ctx.drawImage(videoEl, 0, 0, vw, vh);
      }
      ctx.restore();

      // 2. Sharp Focused Hand Foreground Cutout + Subtle Auto-Focus Halo
      if (dispLm) {
        const hull = expandHull(convexHull(dispLm), Math.max(18, Math.round(vw * 0.032)));
        if (blurBg) {
          ctx.save();
          traceSmoothClosedPath(ctx, hull);
          ctx.clip();
          if (mirror) {
            ctx.translate(vw, 0);
            ctx.scale(-1, 1);
          }
          ctx.drawImage(videoEl, 0, 0, vw, vh);
          ctx.restore();
        }

        // Luminous Focus Ring around Palm Silhouette
        const accent = geo.ready ? "rgba(180, 236, 108, 0.88)" : "rgba(245, 214, 138, 0.82)";
        ctx.save();
        traceSmoothClosedPath(ctx, hull);
        ctx.strokeStyle = accent;
        ctx.lineWidth = geo.ready ? 3 : 2;
        ctx.shadowColor = geo.ready ? "rgba(160, 224, 80, 0.55)" : "rgba(242, 198, 124, 0.45)";
        ctx.shadowBlur = 16;
        ctx.stroke();
        ctx.restore();

        // Inner Palm Polygon Guide + Optical Auto-Focus Reticle on Palm Center
        ctx.save();
        ctx.beginPath();
        PALM_POLY_IDX.forEach((idx, i) => {
          const [px, py] = dispLm[idx];
          if (i === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        });
        ctx.closePath();
        ctx.strokeStyle = geo.ready ? "rgba(180, 236, 108, 0.65)" : "rgba(245, 214, 138, 0.55)";
        ctx.lineWidth = 1.6;
        ctx.setLineDash([6, 5]);
        ctx.stroke();
        ctx.setLineDash([]);

        // Delicate Hand Constellation Edges
        ctx.strokeStyle = "rgba(255, 245, 214, 0.34)";
        ctx.lineWidth = 1.1;
        HAND_CONNECTIONS.forEach(([a, b]) => {
          ctx.beginPath();
          ctx.moveTo(dispLm[a][0], dispLm[a][1]);
          ctx.lineTo(dispLm[b][0], dispLm[b][1]);
          ctx.stroke();
        });

        // Optical Auto-Focus Reticle on Palm Center
        const fx = mirror ? (1 - geo.center.x) * vw : geo.center.x * vw;
        const fy = geo.center.y * vh;
        const rRet = Math.max(24, Math.min(48, vw * 0.048)) * (geo.ready ? (1 - steadyPct * 0.22) : 1.08);
        ctx.beginPath();
        ctx.arc(fx, fy, rRet, 0, Math.PI * 2);
        ctx.strokeStyle = accent;
        ctx.lineWidth = 2;
        ctx.stroke();
        if (steadyPct > 0.02) {
          ctx.beginPath();
          ctx.arc(fx, fy, rRet + 5, -Math.PI / 2, -Math.PI / 2 + steadyPct * Math.PI * 2);
          ctx.strokeStyle = "#c8e050";
          ctx.lineWidth = 3.5;
          ctx.stroke();
        }
        ctx.restore();
      } else {
        // Gentle alignment prompt ring while searching for hand
        const cx = vw / 2;
        const cy = vh / 2;
        ctx.save();
        ctx.strokeStyle = "rgba(245, 214, 138, 0.48)";
        ctx.lineWidth = 2;
        ctx.setLineDash([8, 8]);
        ctx.beginPath();
        ctx.ellipse(cx, cy, Math.min(vw, vh) * 0.24, Math.min(vw, vh) * 0.34, 0, 0, Math.PI * 2);
        ctx.stroke();
        ctx.restore();
      }
    }

    rafId = requestAnimationFrame(drawFrame);

    return {
      setBlurBg(val) {
        blurBg = !!val;
      },
      setAutoCapture(val) {
        autoCapture = !!val;
      },
      getLatestDetection() {
        return lastRawLm
          ? { landmarks: lastRawLm.map((p) => [p.x, p.y]), handedness: lastHandedness }
          : { landmarks: null, handedness: "unknown" };
      },
      stop() {
        active = false;
        if (rafId) cancelAnimationFrame(rafId);
      },
    };
  }

  global.GajkesariPalmLandmarks = {
    detectImage,
    startLiveTracking,
    applyContinuousFocus,
    evaluateHandGeometry,
  };
})(window);
