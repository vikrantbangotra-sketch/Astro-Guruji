/*
 * static/vendor/gajkesari_brand.js
 *
 * Hydrates the monumental Gajkesari Cosmic Lion-Elephant Emblem with live
 * dual-spiral Sapphire Cyan & Solar Gold nebula comet trails (mirroring the
 * exact swirling vortex choreography of animation_for_gajkesari_logo.mp4)
 * across Desktop, Mobile, Acharya Console, and Legal pages.
 */
(function (global) {
  "use strict";

  const LOGO_SRC = "/static/assets/sanctum/gajkesari_logo_cosmic.webp";
  let vortexSeq = 0;

  function vortexSvgMarkup() {
    vortexSeq += 1;
    const goldId = `gkbGoldTrail-${vortexSeq}`;
    const blueId = `gkbBlueTrail-${vortexSeq}`;
    return `
      <svg viewBox="0 0 140 140" class="gk-brand-vortex" aria-hidden="true">
        <defs>
          <linearGradient id="${goldId}" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stop-color="#fff4c4" stop-opacity="0.98" />
            <stop offset="42%" stop-color="#f2b454" stop-opacity="0.72" />
            <stop offset="100%" stop-color="#b87228" stop-opacity="0" />
          </linearGradient>
          <linearGradient id="${blueId}" x1="100%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stop-color="#e0f4ff" stop-opacity="0.95" />
            <stop offset="45%" stop-color="#5db4f7" stop-opacity="0.68" />
            <stop offset="100%" stop-color="#1c437a" stop-opacity="0" />
          </linearGradient>
        </defs>
        <g class="gk-vortex-spin-a">
          <path d="M 70 6 A 64 64 0 0 1 132 82" fill="none" stroke="url(#${goldId})" stroke-width="2.6" stroke-linecap="round" />
          <circle cx="70" cy="6" r="2.8" fill="#fff8d6" />
          <path d="M 70 134 A 64 64 0 0 1 8 58" fill="none" stroke="url(#${blueId})" stroke-width="2.4" stroke-linecap="round" />
          <circle cx="70" cy="134" r="2.5" fill="#bfe6ff" />
        </g>
        <g class="gk-vortex-spin-b">
          <circle cx="70" cy="70" r="59" fill="none" stroke="#f2c67c" stroke-opacity="0.22" stroke-width="1" stroke-dasharray="3 7" />
          <path d="M 24 28 A 60 60 0 0 1 114 26" fill="none" stroke="url(#${blueId})" stroke-width="1.3" stroke-linecap="round" />
        </g>
      </svg>
    `;
  }

  function hydrateBrandMarks(root) {
    const scope = root || document;
    scope.querySelectorAll("[data-gk-brand-emblem]").forEach((el) => {
      if (el.getAttribute("data-gk-hydrated") === "1") return;
      el.setAttribute("data-gk-hydrated", "1");
      const size = el.getAttribute("data-gk-size") || "top";
      el.classList.add("gk-brand-emblem", `is-${size}`);
      el.innerHTML = `
        <span class="gk-brand-nebula-glow" aria-hidden="true"></span>
        ${vortexSvgMarkup()}
        <img src="${LOGO_SRC}" alt="Gajkesari royal lion and elephant cosmic emblem" class="gk-brand-img" />
      `;
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => hydrateBrandMarks(document));
  } else {
    hydrateBrandMarks(document);
  }

  global.GajkesariBrand = {
    hydrate: hydrateBrandMarks,
    LOGO_SRC,
  };
})(window);
