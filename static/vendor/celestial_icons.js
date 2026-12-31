/**
 * static/vendor/celestial_icons.js
 *
 * Luminous Multi-Tone Cosmic Emblem Suite (Space Age Fluidic Overhaul):
 *  - 28x28 optical grid with subtle orbital halo rings, warm antique gold (--ic-gold),
 *    solar terracotta accents (--ic-accent), and lunar ice-cyan starlight (--ic-lunar).
 *  - 100% theme-adaptive for Midnight Obsidian and Dawn Parchment (WCAG 2.2 AA).
 *  - Upgrades all 7 core navigation modules: Today, Muhurat, Kundali, Palm, Vastu, Guru Ji, Acharyas.
 */
(function (global) {
  "use strict";

  const G = "var(--ic-gold, #f2c67c)";
  const A = "var(--ic-accent, #ee8744)";
  const L = "var(--ic-lunar, #8ad8ff)";

  const ICONS = {
    // 1. TODAY: Rising Solar Horizon + Lunar Crescent Starlight
    home:
      `<circle cx="14" cy="14" r="11.6" stroke="${G}" stroke-opacity="0.22" stroke-dasharray="2.6 2.6" />` +
      `<path d="M5.2 17.4h17.6" stroke="${G}" stroke-opacity="0.72" />` +
      `<path d="M8.2 17.4a5.8 5.8 0 0 1 11.6 0Z" fill="${A}" fill-opacity="0.28" stroke="${A}" />` +
      `<path d="M14 5.2v3.1M7.2 8.4l2.2 2.2M20.8 8.4l-2.2 2.2" stroke="${G}" />` +
      `<circle cx="14" cy="14.4" r="1.8" fill="${G}" stroke="none" />` +
      `<circle cx="20.6" cy="12.2" r="1.1" fill="${L}" stroke="none" />` +
      `<path d="M9.6 20.6h8.8" stroke="${L}" stroke-opacity="0.65" />`,

    // 2. MUHURAT: Luminous Celestial 24h Astrolabe Arc & Golden Hand
    muhurat:
      `<circle cx="14" cy="14" r="10.8" stroke="${G}" stroke-opacity="0.28" stroke-dasharray="2.8 2.4" />` +
      `<path d="M14 3.2a10.8 10.8 0 0 1 10.1 7.0" stroke="${A}" stroke-width="2.2" />` +
      `<path d="M3.9 17.8a10.8 10.8 0 0 0 10.1 7.0" stroke="${L}" stroke-opacity="0.78" stroke-width="1.8" />` +
      `<circle cx="14" cy="14" r="6.8" fill="${G}" fill-opacity="0.09" stroke="${G}" stroke-opacity="0.55" />` +
      `<path d="M14 8.6V14l4.1 2.5" stroke="${G}" stroke-width="1.8" />` +
      `<circle cx="14" cy="14" r="1.9" fill="${A}" stroke="none" />` +
      `<circle cx="22.8" cy="9.4" r="1.35" fill="${A}" stroke="none" />`,

    // 3. KUNDALI: Sacred North Indian Diamond Chakra with Solar-Lunar Core
    kundali:
      `<rect x="4.2" y="4.2" width="19.6" height="19.6" rx="3.2" fill="${G}" fill-opacity="0.08" stroke="${G}" />` +
      `<polygon points="14,4.2 23.8,14 14,23.8 4.2,14" fill="${A}" fill-opacity="0.14" stroke="${A}" />` +
      `<path d="M4.8 4.8 9.2 9.2M23.2 4.8 18.8 9.2M4.8 23.2 9.2 18.8M23.2 23.2 18.8 18.8" stroke="${G}" stroke-opacity="0.62" />` +
      `<path d="m14 9.5 1.35 3.15L18.5 14l-3.15 1.35L14 18.5l-1.35-3.15L9.5 14l3.15-1.35Z" fill="${G}" stroke="none" />` +
      `<circle cx="14" cy="14" r="1.3" fill="${L}" stroke="none" />`,

    // 4. PALM: Mystical Hastarekha Hand with Golden Creases & Starlight Halo
    palm:
      `<circle cx="14" cy="14" r="11.6" stroke="${L}" stroke-opacity="0.22" stroke-dasharray="2.4 2.8" />` +
      `<path d="M10.8 14.0V7.8a1.25 1.25 0 1 1 2.5 0v4.9M13.3 12.2V5.8a1.25 1.25 0 1 1 2.5 0v6.4M15.8 12.2V6.7a1.25 1.25 0 1 1 2.5 0v6.1M18.3 13.1V9.6a1.25 1.25 0 1 1 2.5 0v6.8a6.8 6.8 0 0 1-2.2 5.0l-.85.75a3.6 3.6 0 0 1-2.45 1.0h-2.0a4.7 4.7 0 0 1-3.7-1.75l-2.9-3.95a1.3 1.3 0 0 1 1.95-1.65l1.95 1.75" fill="${G}" fill-opacity="0.12" stroke="${G}" />` +
      `<path d="M12.1 16.5c1.9-.7 4.1-.7 6.0.4" stroke="${A}" stroke-width="1.8" />` +
      `<path d="M13.0 19.4c1.5-.2 2.8.2 3.8 1.1" stroke="${L}" stroke-width="1.6" />` +
      `<circle cx="14.5" cy="3.1" r="1.25" fill="${A}" stroke="none" />`,

    // 5. VASTU: Precision 8-Point Celestial Compass Mandala (Gold + Terracotta + Lunar Needle)
    vastu:
      `<circle cx="14" cy="14" r="10.6" fill="${G}" fill-opacity="0.06" stroke="${G}" />` +
      `<circle cx="14" cy="14" r="7.2" stroke="${L}" stroke-opacity="0.34" stroke-dasharray="2.2 2.4" />` +
      `<path d="M14 3.4v2.3M14 22.3v2.3M3.4 14h2.3M22.3 14h2.3" stroke="${G}" />` +
      `<polygon points="14,5.6 16.8,14 14,15.8 11.2,14" fill="${A}" fill-opacity="0.82" stroke="${A}" stroke-width="1.1" />` +
      `<polygon points="14,22.4 16.8,14 14,12.2 11.2,14" fill="${L}" fill-opacity="0.36" stroke="${L}" stroke-width="1.1" />` +
      `<circle cx="14" cy="14" r="1.6" fill="${G}" stroke="none" />`,

    // 6. GURU JI: Living Logarithmic Spiral Singularity (Solar-Lunar Orbital Energy)
    guru:
      `<circle cx="14" cy="14" r="11.4" stroke="${A}" stroke-opacity="0.22" stroke-dasharray="3 3" />` +
      `<path d="M14 4.6c5.3 0 9.1 3.8 9.1 8.8 0 4.4-3.3 7.8-7.8 7.8-3.7 0-6.6-2.7-6.6-6.2 0-2.9 2.2-5.1 4.9-5.1 2.2 0 3.7 1.5 3.7 3.4" stroke="${G}" stroke-width="1.8" />` +
      `<path d="M14 23.4c-5.3 0-9.1-3.8-9.1-8.8 0-4.4 3.3-7.8 7.8-7.8" stroke="${L}" stroke-opacity="0.68" stroke-width="1.6" />` +
      `<circle cx="14" cy="14" r="2.5" fill="var(--fl-bg, #080a12)" stroke="${A}" stroke-width="1.9" />` +
      `<circle cx="21.2" cy="7.2" r="1.35" fill="${A}" stroke="none" />` +
      `<circle cx="6.8" cy="20.8" r="1.25" fill="${L}" stroke="none" />`,

    // 7. ACHARYAS: Sacred Tala Patra Manuscript Scroll + Illuminated Diya Star
    acharyas:
      `<path d="M14 12.6C11.8 11.1 8.6 10.5 4.8 11.2v10.8c3.8-.7 7.0-.1 9.2 1.4 2.2-1.5 5.4-2.1 9.2-1.4V11.2c-3.8-.7-7.0-.1-9.2 1.4Z" fill="${G}" fill-opacity="0.14" stroke="${G}" />` +
      `<path d="M14 12.6v10.8" stroke="${G}" stroke-opacity="0.65" />` +
      `<path d="M7.5 14.9c1.5-.1 2.8.1 3.8.6M7.5 18.4c1.5-.1 2.8.1 3.8.6M20.5 14.9c-1.5-.1-2.8.1-3.8.6M20.5 18.4c-1.5-.1-2.8.1-3.8.6" stroke="${L}" stroke-opacity="0.78" />` +
      `<path d="m14 3.8 1.15 2.55 2.55 1.15-2.55 1.15L14 11.2l-1.15-2.55-2.55-1.15 2.55-1.15Z" fill="${A}" stroke="none" />`,

    // Supporting Harmonized Icons
    more:
      `<rect x="4.6" y="4.6" width="7.6" height="7.6" rx="2.4" fill="${G}" fill-opacity="0.18" stroke="${G}" />` +
      `<rect x="15.8" y="4.6" width="7.6" height="7.6" rx="2.4" stroke="${G}" />` +
      `<rect x="4.6" y="15.8" width="7.6" height="7.6" rx="2.4" stroke="${G}" />` +
      `<circle cx="19.6" cy="19.6" r="3.8" fill="${A}" fill-opacity="0.28" stroke="${A}" />`,

    sparkles:
      `<path d="m14 3.8 2.3 6.5L22.8 12.6l-6.5 2.3L14 21.4l-2.3-6.5L5.2 12.6l6.5-2.3Z" fill="${G}" fill-opacity="0.26" stroke="${G}" />` +
      `<circle cx="21.4" cy="20.4" r="1.6" fill="${A}" stroke="none" />` +
      `<circle cx="6.8" cy="6.4" r="1.15" fill="${L}" stroke="none" />`,

    lock:
      `<rect x="6.2" y="12.2" width="15.6" height="10.8" rx="3" fill="${G}" fill-opacity="0.14" stroke="${G}" />` +
      `<path d="M9.8 12.2V9.2a4.2 4.2 0 0 1 8.4 0v3.0" stroke="${G}" />` +
      `<circle cx="14" cy="17.6" r="1.5" fill="${A}" stroke="none" />`,
  };

  function svgMarkup(name, size) {
    const isResp = size === "responsive";
    const s = isResp ? 56 : Number(size) || 24;
    const sw = isResp || s >= 44 ? 1.45 : s >= 30 ? 1.6 : 1.75;
    const cls = isResp ? "celestial-svg-icon celestial-svg-responsive" : "celestial-svg-icon";
    const inner = ICONS[name] || ICONS.sparkles;
    return `<svg class="${cls}" data-icon-name="${name}" viewBox="0 0 28 28" width="${s}" height="${s}" fill="none" stroke="currentColor" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${inner}</svg>`;
  }

  function hydrate(root) {
    const scope = root || document;
    scope.querySelectorAll("[data-celestial-icon]").forEach((el) => {
      const name = el.getAttribute("data-celestial-icon");
      const rawSz = el.getAttribute("data-icon-size");
      const sz = rawSz === "responsive" ? "responsive" : Number(rawSz) || 24;
      el.innerHTML = svgMarkup(name, sz);
    });
  }

  global.GajkesariIcons = {
    ICONS,
    svgMarkup,
    hydrate,
  };
})(window);
