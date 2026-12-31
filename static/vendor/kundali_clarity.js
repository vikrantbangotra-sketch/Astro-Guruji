/**
 * static/vendor/kundali_clarity.js
 *
 * Shared, XSS-safe, anti-clutter Kundali Beginner Clarity renderer for both
 * Desktop (static/website.html) and Mobile (static/index.html).
 *
 * Features:
 *  - Collapsible 1-line Chart Reading Guide (Houses, North/South keys, 9 Planet codes)
 *  - Full-parity House Inspector with inline dotted hover tips (Desktop) and tappable
 *    info pills (Mobile) — zero "icon soup", strict D1-only SAV bindu display
 *  - Verified Classical Yogas Accordion (single open card at a time), compact category
 *    filter pills, conditional modifier pills, verified 5-part breakdown, Ask Guru Ji
 *    trigger, and quiet Classical Tradition Notice footer
 */
(function (global) {
  "use strict";

  const FALLBACK_NOTICE_SHORT =
    "Astronomically computed. Classical Jyotisha symbolism for reflection, not guaranteed prediction.";
  const FALLBACK_NOTICE_FULL =
    "All planetary placements are computed astronomically using sidereal coordinates (Lahiri Ayanamsa). " +
    "The meanings of houses, yogas, and planetary chapters summarize traditional symbolic interpretations " +
    "from classical Jyotisha texts (including BPHS, Saravali, Brihat Jataka, Horasara, and Jyotisha Siddhanta Sara). " +
    "They are offered for reflection and self awareness, not as scientifically proven predictions or guaranteed outcomes. " +
    "In classical philosophy, conscious effort (Purushartha) and sound personal judgment always remain primary.";

  const FALLBACK_SIGNS = [
    { num: 1, sanskrit: "Mesha", english: "Aries", lord: "Mars" },
    { num: 2, sanskrit: "Vrishabha", english: "Taurus", lord: "Venus" },
    { num: 3, sanskrit: "Mithuna", english: "Gemini", lord: "Mercury" },
    { num: 4, sanskrit: "Karkataka", english: "Cancer", lord: "Moon" },
    { num: 5, sanskrit: "Simha", english: "Leo", lord: "Sun" },
    { num: 6, sanskrit: "Kanya", english: "Virgo", lord: "Mercury" },
    { num: 7, sanskrit: "Thula", english: "Libra", lord: "Venus" },
    { num: 8, sanskrit: "Vrischika", english: "Scorpio", lord: "Mars" },
    { num: 9, sanskrit: "Dhanus", english: "Sagittarius", lord: "Jupiter" },
    { num: 10, sanskrit: "Makara", english: "Capricorn", lord: "Saturn" },
    { num: 11, sanskrit: "Kumbha", english: "Aquarius", lord: "Saturn" },
    { num: 12, sanskrit: "Meena", english: "Pisces", lord: "Jupiter" },
  ];

  const FALLBACK_PLANETS = [
    {
      code: "Su",
      body: "Sun",
      sanskrit: "Surya",
      plain: "Vitality, purpose, and leadership.",
    },
    {
      code: "Mo",
      body: "Moon",
      sanskrit: "Chandra",
      plain: "Mind, emotions, and comfort.",
    },
    {
      code: "Ma",
      body: "Mars",
      sanskrit: "Mangala",
      plain: "Courage, energy, and initiative.",
    },
    {
      code: "Me",
      body: "Mercury",
      sanskrit: "Budha",
      plain: "Intellect, speech, and analysis.",
    },
    {
      code: "Ju",
      body: "Jupiter",
      sanskrit: "Guru",
      plain: "Wisdom, ethics, and counsel.",
    },
    {
      code: "Ve",
      body: "Venus",
      sanskrit: "Shukra",
      plain: "Harmony, grace, and relationships.",
    },
    {
      code: "Sa",
      body: "Saturn",
      sanskrit: "Shani",
      plain: "Discipline, patience, and structure.",
    },
    {
      code: "Ra",
      body: "Rahu",
      sanskrit: "North Lunar Node",
      plain: "Shadow point (orbital node): ambition and novelty.",
    },
    {
      code: "Ke",
      body: "Ketu",
      sanskrit: "South Lunar Node",
      plain: "Shadow point (orbital node): reflection and insight.",
    },
  ];

  const FALLBACK_HOUSES = {
    1: {
      short: "Self & Direction",
      saral: "Self, vitality, personality, and overall life direction.",
      shastra:
        "Tanu Bhava (Kendra & Trikona): constitution, temperament, and strength of the Rising Sign lord (Lagnesha).",
    },
    2: {
      short: "Wealth & Speech",
      saral: "Savings, family values, speech, and nourishment.",
      shastra:
        "Dhana Bhava (Kutumba): accumulated resources, voice, early family values, and sustenance.",
    },
    3: {
      short: "Courage & Initiative",
      saral: "Courage, communication, siblings, and daily effort.",
      shastra:
        "Sahaja Bhava (Upachaya): initiative, younger siblings, skills, and short journeys.",
    },
    4: {
      short: "Home & Inner Peace",
      saral: "Home, peace of mind, mother, comfort, and property.",
      shastra:
        "Sukha Bhava (Kendra): mother, home, vehicles, formal learning, and emotional foundation.",
    },
    5: {
      short: "Learning & Creativity",
      saral: "Intelligence, creativity, learning, and children.",
      shastra:
        "Putra Bhava (Trikona): discernment (buddhi), merit, mentorship, and progeny.",
    },
    6: {
      short: "Work & Resilience",
      saral:
        "Daily routine, problem solving, service, and overcoming obstacles.",
      shastra:
        "Ari Bhava (Dusthana & Upachaya): disciplined effort, resolving debts, rivals, and routines.",
    },
    7: {
      short: "Partnerships",
      saral: "Marriage, close partnerships, and one to one agreements.",
      shastra:
        "Kalatra Bhava (Kendra): spouse, business alliances, and public contracts.",
    },
    8: {
      short: "Depth & Change",
      saral: "Deep transformation, research, privacy, and shared resources.",
      shastra:
        "Randhra Bhava (Dusthana): transitions, hidden knowledge, and deep inquiry.",
    },
    9: {
      short: "Wisdom & Purpose",
      saral: "Higher purpose, ethics, mentors, fortune, and long journeys.",
      shastra:
        "Dharma Bhava (Trikona): ethics, teachers (guru), father, higher learning, and fortune.",
    },
    10: {
      short: "Career & Impact",
      saral: "Career, reputation, public responsibility, and visible deeds.",
      shastra:
        "Karma Bhava (Kendra & Upachaya): vocation, authority, reputation, and public deeds.",
    },
    11: {
      short: "Gains & Networks",
      saral: "Income, friendships, communities, and fulfilled aspirations.",
      shastra:
        "Labha Bhava (Upachaya): steady gains, elder siblings, networks, and long term goals.",
    },
    12: {
      short: "Rest & Reflection",
      saral:
        "Rest, solitude, spiritual reflection, expenditure, and distant lands.",
      shastra:
        "Vyaya Bhava (Dusthana): release, sleep, charity, foreign connections, and reflection.",
    },
  };

  const stateByRoot = new WeakMap();

  function getState(root) {
    let st = stateByRoot.get(root);
    if (!st) {
      st = { filter: "all", openKey: null, showAll: false, guideOpen: false };
      stateByRoot.set(root, st);
    }
    return st;
  }

  function clearNode(el) {
    while (el && el.firstChild) el.removeChild(el.firstChild);
  }

  function mk(tag, cls, text) {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text != null) el.textContent = String(text);
    return el;
  }

  const GRAHA_MEDALLIONS = {
    Sun: "/static/assets/sanctum/graha_sun.webp",
    Moon: "/static/assets/sanctum/graha_moon.webp",
    Mars: "/static/assets/sanctum/graha_mars.webp",
    Mercury: "/static/assets/sanctum/graha_mercury.webp",
    Jupiter: "/static/assets/sanctum/graha_jupiter.webp",
    Venus: "/static/assets/sanctum/graha_venus.webp",
    Saturn: "/static/assets/sanctum/graha_saturn.webp",
    Rahu: "/static/assets/sanctum/graha_rahu.webp",
    Ketu: "/static/assets/sanctum/graha_ketu.webp",
  };

  function makeGrahaThumb(body, sizeClass) {
    const src = GRAHA_MEDALLIONS[body];
    if (!src) return null;
    const img = document.createElement("img");
    img.src = src;
    img.alt = "";
    img.loading = "eager";
    img.decoding = "async";
    img.className = sizeClass || "gk-graha-medallion";
    return img;
  }

  function makeTermChip(label, title, explanation, extraClass) {
    const btn = mk("button", `gk-term-chip ${extraClass || ""}`.trim(), label);
    btn.type = "button";
    btn.setAttribute("data-help-title", title);
    btn.setAttribute("data-help", explanation);
    btn.setAttribute("data-help-modal", explanation);
    btn.setAttribute(
      "aria-label",
      `${title}: ${label}. Tap or hover for plain explanation.`,
    );
    return btn;
  }

  function getGlossary(chart) {
    const g = (chart && chart.glossary) || {};
    return {
      noticeShort: g.notice_short || FALLBACK_NOTICE_SHORT,
      noticeFull: g.notice_full || FALLBACK_NOTICE_FULL,
      planets:
        Array.isArray(g.planets) && g.planets.length
          ? g.planets
          : FALLBACK_PLANETS,
      signs:
        Array.isArray(g.signs) && g.signs.length ? g.signs : FALLBACK_SIGNS,
      houses: g.houses || FALLBACK_HOUSES,
      terms: g.terms || {},
    };
  }

  function explainSav(val, terms) {
    const base =
      (terms && terms.sav && terms.sav.body) ||
      "Sarvashtakavarga totals 337 support points (bindus) across all 12 birth signs (D1 only). 28 is average and 30 or above indicates strong support.";
    if (val == null) return base;
    if (val >= 30)
      return `${val} bindus sits above the classical 28 point average (strong natural support for this house). ${base}`;
    if (val >= 28)
      return `${val} bindus meets the classical 28 point benchmark (well supported). ${base}`;
    if (val >= 25)
      return `${val} bindus sits slightly below the 28 point average (steady effort works well here). ${base}`;
    return `${val} bindus sits below 25 (classical texts view this house as rewarding patient, deliberate effort). ${base}`;
  }

  function explainDignity(dig, terms) {
    const map = (terms && terms.dignity) || {};
    if (map[dig]) return map[dig];
    return `${dig}: describes how comfortable and supported this planet feels in its current zodiac sign in classical Jyotisha.`;
  }

  /**
   * Collapsible 1-line Chart Reading Guide placed cleanly beneath the Kundali SVG.
   */
  function renderChartGuide(container, chart, style) {
    if (!container) return;
    const g = getGlossary(chart);
    const st = getState(container);
    clearNode(container);

    const toggle = mk("button", "gk-guide-toggle", "");
    toggle.type = "button";
    toggle.setAttribute("aria-expanded", st.guideOpen ? "true" : "false");
    toggle.appendChild(mk("span", "", "New to reading a Kundali? Quick guide"));
    toggle.appendChild(mk("span", "gk-chevron", st.guideOpen ? "⌃" : "⌄"));
    toggle.addEventListener("click", () => {
      st.guideOpen = !st.guideOpen;
      renderChartGuide(container, chart, style);
    });
    container.appendChild(toggle);

    if (!st.guideOpen) return;

    const panel = mk("div", "gk-guide-panel");

    // 1. Style box rule
    const styleTerm =
      style === "south" ? g.terms.south_chart : g.terms.north_chart;
    const styleHdr = mk(
      "div",
      "gk-guide-section-title",
      style === "south" ? "South Indian Grid" : "North Indian Diamonds",
    );
    const styleTxt = mk(
      "p",
      "gk-guide-text",
      (styleTerm && styleTerm.body) ||
        (style === "south"
          ? "Zodiac signs stay in fixed outer squares moving clockwise. A diagonal corner line marks your Rising Sign (House 1)."
          : "House 1 (Self) is always the top center diamond. The numbers 1 to 12 inside each box are Zodiac Signs (1 = Aries to 12 = Pisces), not house numbers."),
    );
    panel.appendChild(styleHdr);
    panel.appendChild(styleTxt);

    // 2. 9 Planet Codes with Artisanal Navagraha Medallions
    panel.appendChild(
      mk("div", "gk-guide-section-title", "9 Planet Codes Inside Boxes"),
    );
    const pGrid = mk("div", "gk-guide-grid");
    g.planets.forEach((p) => {
      const chip = makeTermChip(
        "",
        `${p.body} (${p.sanskrit})`,
        p.plain,
        "gk-guide-pill",
      );
      const thumb = makeGrahaThumb(p.body, "gk-graha-thumb-sm");
      if (thumb) chip.appendChild(thumb);
      chip.appendChild(mk("span", "", `${p.code} · ${p.body}`));
      pGrid.appendChild(chip);
    });
    panel.appendChild(pGrid);

    // 3. Sign Numbers 1..12
    panel.appendChild(
      mk("div", "gk-guide-section-title", "Sign Numbers (1 to 12)"),
    );
    const sLine = g.signs
      .map((s) => `${s.num} ${s.english} (${s.sanskrit})`)
      .join(" · ");
    panel.appendChild(mk("p", "gk-guide-text", sLine));

    container.appendChild(panel);
  }

  /**
   * Full-parity House Inspector (Desktop + Mobile) with inline hover/tap chips and strict D1-only SAV.
   */
  function renderHouseInspector(panel, opts) {
    if (!panel || !opts || !opts.chart) return;
    const {
      chart,
      varga,
      selectedHouse,
      lagnaIdx,
      byHouse,
      register,
      surface,
    } = opts;
    const g = getGlossary(chart);
    const terms = g.terms || {};
    const si = (lagnaIdx + selectedHouse - 1) % 12;
    const signObj = g.signs[si] || FALLBACK_SIGNS[si];
    const lord = signObj.lord;
    const houseInfo =
      g.houses[String(selectedHouse)] ||
      g.houses[selectedHouse] ||
      FALLBACK_HOUSES[selectedHouse];
    const plNames = (byHouse && byHouse[selectedHouse]) || [];

    clearNode(panel);

    // Top row: House title + Lord chip + (D1 only) SAV chip
    const topRow = mk("div", "gk-house-top");
    const titleWrap = mk("div", "gk-house-title-wrap");
    const vargaTerm = terms[`varga_${varga}`] || {
      title: `${varga} Chart`,
      body: "Divisional chart zooming into a focused life area.",
    };
    const vargaBtn = makeTermChip(
      varga,
      vargaTerm.title,
      vargaTerm.body,
      "gk-varga-badge",
    );
    titleWrap.appendChild(vargaBtn);
    titleWrap.appendChild(
      mk(
        "span",
        "gk-house-heading",
        `House ${selectedHouse} · ${signObj.sanskrit} (${signObj.english})`,
      ),
    );
    topRow.appendChild(titleWrap);

    const metaWrap = mk("div", "gk-house-meta");
    const lordTip =
      (terms.lord && terms.lord.body) ||
      "Each zodiac sign has a ruling planet that steers this house's themes even when the house is empty.";
    metaWrap.appendChild(
      makeTermChip(
        `Lord: ${lord}`,
        `House ${selectedHouse} Lord (${lord})`,
        `${lord} rules ${signObj.sanskrit} (${signObj.english}). ${lordTip}`,
        "gk-meta-pill",
      ),
    );

    // SAV Bindus strictly on D1 only (fixing D9/D10 leakage bug)
    if (
      varga === "D1" &&
      chart.ashtakavarga &&
      Array.isArray(chart.ashtakavarga.sarvashtakavarga_by_sign_idx)
    ) {
      const savVal = chart.ashtakavarga.sarvashtakavarga_by_sign_idx[si];
      if (typeof savVal === "number") {
        metaWrap.appendChild(
          makeTermChip(
            `SAV ${savVal}`,
            `SAV Strength: ${savVal} Bindus (D1)`,
            explainSav(savVal, terms),
            "gk-meta-pill",
          ),
        );
      }
    }

    if (
      surface === "mobile" &&
      global.GajkesariHelp &&
      global.GajkesariHelp.createInfoButton
    ) {
      metaWrap.appendChild(
        global.GajkesariHelp.createInfoButton(
          "House Inspector Guide",
          "Each house represents an area of life. Tap any dotted pill (Lord, SAV, Nakshatra, Dignity, Retrograde, or Combust) for a calm everyday explanation.",
        ),
      );
    }

    topRow.appendChild(metaWrap);
    panel.appendChild(topRow);

    // Meaning line
    const meaningTxt =
      register === "shastra" ? houseInfo.shastra : houseInfo.saral;
    panel.appendChild(mk("p", "gk-house-meaning", meaningTxt));

    // Planet list
    const listWrap = mk("div", "gk-planet-list");
    if (varga === "D1" && Array.isArray(chart.planets)) {
      const inHouse = chart.planets.filter((p) => p.house === selectedHouse);
      if (!inHouse.length) {
        listWrap.appendChild(
          mk(
            "p",
            "gk-empty-house",
            `No planets sit inside this house. In classical Jyotisha, an empty house is completely normal; its results flow through its ruler, ${lord}.`,
          ),
        );
      } else {
        inHouse.forEach((p, idx) => {
          const row = mk("div", "gk-planet-row sanctum-fade-rise");
          row.style.animationDelay = `${Math.min(idx * 55, 240)}ms`;
          const left = mk("div", "gk-planet-head");
          const nameGroup = mk("div", "gk-planet-identity");
          const thumb = makeGrahaThumb(p.body, "gk-graha-medallion sanctum-float");
          if (thumb) {
            thumb.style.animationDelay = `${-(idx * 1.1).toFixed(1)}s`;
            nameGroup.appendChild(thumb);
          }
          const pGuide = g.planets.find((x) => x.body === p.body);
          nameGroup.appendChild(
            makeTermChip(
              pGuide ? `${p.body} · ${pGuide.sanskrit}` : p.body,
              pGuide ? `${p.body} (${pGuide.sanskrit})` : p.body,
              pGuide
                ? pGuide.plain
                : `${p.body} placement in House ${selectedHouse}.`,
              "gk-planet-name",
            ),
          );
          left.appendChild(nameGroup);
          if (register === "shastra" && p.deg) {
            left.appendChild(mk("span", "gk-planet-deg", p.deg));
          }
          row.appendChild(left);

          const chips = mk("div", "gk-planet-chips");
          if (p.nakshatra) {
            const nkTip =
              (terms.nakshatra && terms.nakshatra.body) ||
              "One of 27 lunar star zones (Nakshatras), each split into 4 equal quarters (Padas).";
            chips.appendChild(
              makeTermChip(
                `${p.nakshatra}${p.pada ? ` · Pada ${p.pada}` : ""}`,
                `Nakshatra: ${p.nakshatra} (Pada ${p.pada || 1})`,
                nkTip,
                "gk-inline-chip",
              ),
            );
          }

          const dig = p.dignity_detail || p.dignity;
          if (dig) {
            chips.appendChild(
              makeTermChip(
                dig,
                `${p.body} Dignity: ${dig}`,
                explainDignity(dig, terms),
                "gk-inline-chip",
              ),
            );
          }

          if (p.retro && p.body !== "Rahu" && p.body !== "Ketu") {
            const rTip =
              (terms.retrograde && terms.retrograde.body) ||
              "Apparent backward motion seen from Earth; classical texts associate retrograde planets with strong inward focus.";
            chips.appendChild(
              makeTermChip(
                "Retrograde",
                "Retrograde (Vakri)",
                rTip,
                "gk-inline-chip gk-chip-accent",
              ),
            );
          }

          if (p.combust && p.body !== "Sun") {
            const cTip =
              (terms.combust && terms.combust.body) ||
              "Very close to the Sun's glare, softening outward expression until balanced by awareness and supportive aspects.";
            chips.appendChild(
              makeTermChip(
                "Combust",
                `Combust (${p.solar_elongation || ""} deg from Sun)`,
                cTip,
                "gk-inline-chip gk-chip-softwarn",
              ),
            );
          }

          row.appendChild(chips);
          listWrap.appendChild(row);
        });
      }
    } else if (plNames.length) {
      const row = mk("div", "gk-planet-row");
      row.appendChild(
        mk(
          "span",
          "gk-house-meaning",
          `Planets in ${varga} House ${selectedHouse}: ${plNames.join(", ")}`,
        ),
      );
      listWrap.appendChild(row);
    } else {
      listWrap.appendChild(
        mk(
          "p",
          "gk-empty-house",
          `No planets occupy ${varga} House ${selectedHouse}. Read through its ruler, ${lord}.`,
        ),
      );
    }

    panel.appendChild(listWrap);
  }

  function statusToneClass(status) {
    const s = String(status || "").toLowerCase();
    if (s.includes("cancel")) return "gk-status-cancel";
    if (s.includes("debat")) return "gk-status-debate";
    if (s.includes("moderat")) return "gk-status-mod";
    if (s.includes("portrait")) return "gk-status-portrait";
    return "";
  }

  /**
   * Anti-clutter Verified Classical Yogas Explorer:
   * - Compact filter pills (All, Core Pillars, Supporting, Modified)
   * - Collapsed 2-3 line cards by default
   * - Single-open accordion with verified 5-part breakdown + Ask Guru Ji button
   * - Quiet 1-line Classical Tradition Notice footer with Full Notice modal trigger
   */
  function renderYogaExplorer(container, opts) {
    if (!container) return;
    const { chart, register, onAskYoga, surface } = opts || {};
    const yogas = chart && Array.isArray(chart.yogas) ? chart.yogas : [];
    const g = getGlossary(chart);
    const st = getState(container);

    clearNode(container);

    if (!yogas.length) {
      container.appendChild(
        mk(
          "p",
          "gk-empty-house",
          "No classical yogas detected for this chart.",
        ),
      );
      return;
    }

    // Count groups cleanly; hide any empty category pill
    const counts = {
      all: yogas.length,
      core_pillars: 0,
      supporting: 0,
      resilience: 0,
    };
    yogas.forEach((y) => {
      const grp = y.group || "supporting";
      if (counts[grp] != null) counts[grp] += 1;
      else counts.supporting += 1;
    });

    if (st.filter !== "all" && !counts[st.filter]) st.filter = "all";

    const filterRow = mk("div", "gk-yoga-filters");
    const defs = [
      { key: "all", label: `All (${counts.all})` },
      { key: "core_pillars", label: `Core Pillars (${counts.core_pillars})` },
      { key: "supporting", label: `Supporting (${counts.supporting})` },
      { key: "resilience", label: `Modified (${counts.resilience})` },
    ];
    defs.forEach((d) => {
      if (d.key !== "all" && !counts[d.key]) return;
      const b = mk(
        "button",
        `gk-filter-pill ${st.filter === d.key ? "is-active" : ""}`.trim(),
        d.label,
      );
      b.type = "button";
      b.setAttribute("aria-pressed", st.filter === d.key ? "true" : "false");
      b.addEventListener("click", () => {
        st.filter = d.key;
        st.showAll = false;
        st.openKey = null;
        renderYogaExplorer(container, opts);
      });
      filterRow.appendChild(b);
    });
    if (filterRow.childElementCount > 2) {
      container.appendChild(filterRow);
    }

    const filtered =
      st.filter === "all"
        ? yogas
        : yogas.filter((y) => (y.group || "supporting") === st.filter);

    const visibleLimit = 5;
    const displayed = st.showAll ? filtered : filtered.slice(0, visibleLimit);

    const listEl = mk("div", "gk-yoga-list");
    displayed.forEach((y, idx) => {
      const key = `${y.name || "yoga"}_${idx}`;
      const isOpen = st.openKey === key;
      const card = mk(
        "div",
        `gk-yoga-card ${surface === "mobile" ? "gk-yoga-card-mob" : ""} ${isOpen ? "is-open" : ""}`.trim(),
      );

      const hdrBtn = mk("button", "gk-yoga-trigger");
      hdrBtn.type = "button";
      hdrBtn.setAttribute("aria-expanded", isOpen ? "true" : "false");

      const headTop = mk("div", "gk-yoga-head-top");
      const titleCol = mk("div", "gk-yoga-title-col");

      // Match a classical Navagraha medallion to the Yoga name for rich Fluidic Stadium Capsule identity
      const yogaNameLower = String(y.name || "").toLowerCase();
      let medPlanet = "jupiter";
      if (yogaNameLower.includes("aditya") || yogaNameLower.includes("surya") || yogaNameLower.includes("vesi") || yogaNameLower.includes("vasi")) medPlanet = "sun";
      else if (yogaNameLower.includes("chandra") || yogaNameLower.includes("sunapha") || yogaNameLower.includes("anapha") || yogaNameLower.includes("adhi")) medPlanet = "moon";
      else if (yogaNameLower.includes("ruchaka") || yogaNameLower.includes("mangal") || yogaNameLower.includes("chandra-mangala")) medPlanet = "mars";
      else if (yogaNameLower.includes("bhadra") || yogaNameLower.includes("budha")) medPlanet = "mercury";
      else if (yogaNameLower.includes("malavya") || yogaNameLower.includes("shukra") || yogaNameLower.includes("lakshmi")) medPlanet = "venus";
      else if (yogaNameLower.includes("sasa") || yogaNameLower.includes("shani")) medPlanet = "saturn";
      else if (yogaNameLower.includes("rahu")) medPlanet = "rahu";
      else if (yogaNameLower.includes("ketu")) medPlanet = "ketu";
      const medSrc =
        global.GajkesariSanctum && global.GajkesariSanctum.getGrahaArt
          ? global.GajkesariSanctum.getGrahaArt(medPlanet)
          : null;
      if (medSrc) {
        const medWrap = mk("div", "gk-yoga-head-left");
        const img = document.createElement("img");
        img.src = medSrc;
        img.alt = "";
        img.loading = "lazy";
        img.className = "gk-yoga-medallion";
        medWrap.appendChild(img);
        titleCol.appendChild(
          mk("span", "gk-yoga-name", y.name || "Classical Yoga"),
        );
        if (y.subtitle) {
          titleCol.appendChild(mk("span", "gk-yoga-sub", y.subtitle));
        }
        medWrap.appendChild(titleCol);
        headTop.appendChild(medWrap);
      } else {
        titleCol.appendChild(
          mk("span", "gk-yoga-name", y.name || "Classical Yoga"),
        );
        if (y.subtitle) {
          titleCol.appendChild(mk("span", "gk-yoga-sub", y.subtitle));
        }
        headTop.appendChild(titleCol);
      }
      headTop.appendChild(mk("span", "gk-chevron", isOpen ? "⌃" : "⌄"));
      hdrBtn.appendChild(headTop);

      const summaryTxt =
        register === "shastra"
          ? y.description_shastra || y.description_saral || ""
          : y.description_saral || y.description_shastra || "";
      hdrBtn.appendChild(mk("div", "gk-yoga-summary", summaryTxt));

      // Conditional pill ONLY when non-full strength (keeps unblemished cards airy)
      const stVal = y.strength_status || "";
      if (stVal && stVal !== "Full Classical Strength") {
        const pillWrap = mk("div", "gk-yoga-pill-row");
        pillWrap.appendChild(
          mk("span", `gk-status-pill ${statusToneClass(stVal)}`.trim(), stVal),
        );
        hdrBtn.appendChild(pillWrap);
      }

      hdrBtn.addEventListener("click", () => {
        st.openKey = isOpen ? null : key;
        renderYogaExplorer(container, opts);
      });
      card.appendChild(hdrBtn);

      if (isOpen) {
        const detail = mk("div", "gk-yoga-detail");

        // 1. In Simple Words & Root
        const sec1 = mk("div", "gk-yoga-sec");
        sec1.appendChild(mk("div", "gk-yoga-sec-label", "In Simple Words"));
        sec1.appendChild(
          mk("p", "gk-yoga-sec-body", y.description_saral || ""),
        );
        if (y.sanskrit_root_note) {
          sec1.appendChild(mk("p", "gk-yoga-sec-note", y.sanskrit_root_note));
        }
        detail.appendChild(sec1);

        // 2. Why It Appears in Your Chart
        const sec2 = mk("div", "gk-yoga-sec");
        sec2.appendChild(
          mk("div", "gk-yoga-sec-label", "Why It Appears in Your Chart"),
        );
        sec2.appendChild(
          mk(
            "p",
            "gk-yoga-sec-body",
            y.why_in_your_chart || y.description_shastra || "",
          ),
        );
        if (
          register === "shastra" &&
          y.description_shastra &&
          y.description_shastra !== y.why_in_your_chart
        ) {
          sec2.appendChild(
            mk(
              "p",
              "gk-yoga-sec-note",
              `Technical rule: ${y.description_shastra}`,
            ),
          );
        }
        detail.appendChild(sec2);

        // 3. Strength, Modifiers & Classical Nuance
        const mods = Array.isArray(y.modifiers) ? y.modifiers : [];
        if (stVal || mods.length || y.school_note) {
          const sec3 = mk("div", "gk-yoga-sec");
          sec3.appendChild(
            mk("div", "gk-yoga-sec-label", "Strength & Classical Nuance"),
          );
          if (stVal) {
            sec3.appendChild(mk("p", "gk-yoga-sec-body", `Status: ${stVal}`));
          }
          mods.forEach((m) => {
            sec3.appendChild(mk("p", "gk-yoga-sec-note", `• ${m}`));
          });
          if (y.school_note) {
            sec3.appendChild(mk("p", "gk-yoga-sec-note", y.school_note));
          }
          detail.appendChild(sec3);
        }

        // 4. Verified Classical Source
        if (y.source) {
          const sec4 = mk("div", "gk-yoga-sec");
          sec4.appendChild(
            mk("div", "gk-yoga-sec-label", "Verified Classical Source"),
          );
          sec4.appendChild(mk("p", "gk-yoga-sec-note", y.source));
          detail.appendChild(sec4);
        }

        // 5. Tradition Reminder + Ask Guru Ji action
        const sec5 = mk("div", "gk-yoga-footer-row");
        sec5.appendChild(
          mk(
            "p",
            "gk-yoga-disclaimer",
            y.disclaimer_short ||
              "Classical symbolic indication of temperament and opportunity, not a guaranteed outcome.",
          ),
        );
        if (typeof onAskYoga === "function") {
          const askBtn = mk(
            "button",
            "gk-ask-yoga-btn",
            `Ask Guru Ji about ${y.name}`,
          );
          askBtn.type = "button";
          askBtn.addEventListener("click", (ev) => {
            ev.stopPropagation();
            onAskYoga(
              `Please explain ${y.name} in my birth chart in simple language, including how strong it is and how it may express during my planetary chapters.`,
            );
          });
          sec5.appendChild(askBtn);
        }
        detail.appendChild(sec5);
        card.appendChild(detail);
      }

      listEl.appendChild(card);
    });
    container.appendChild(listEl);

    if (filtered.length > visibleLimit) {
      const rem = filtered.length - visibleLimit;
      const moreBtn = mk(
        "button",
        "gk-show-more-btn",
        st.showAll
          ? "Show fewer combinations"
          : `Show ${rem} more ${rem === 1 ? "combination" : "combinations"}`,
      );
      moreBtn.type = "button";
      moreBtn.addEventListener("click", () => {
        st.showAll = !st.showAll;
        renderYogaExplorer(container, opts);
      });
      container.appendChild(moreBtn);
    }

    // Calm 1-line Classical Tradition Notice footer
    const noticeBar = mk("div", "gk-notice-bar");
    noticeBar.appendChild(mk("span", "", g.noticeShort + " "));
    const fullBtn = mk("button", "gk-notice-link", "Full notice");
    fullBtn.type = "button";
    fullBtn.setAttribute(
      "data-help-title",
      "Classical Tradition & Honesty Notice",
    );
    fullBtn.setAttribute("data-help", g.noticeFull);
    fullBtn.setAttribute("data-help-modal", g.noticeFull);
    noticeBar.appendChild(fullBtn);
    container.appendChild(noticeBar);
  }

  global.GajkesariKundali = {
    renderChartGuide,
    renderHouseInspector,
    renderYogaExplorer,
  };
})(window);
