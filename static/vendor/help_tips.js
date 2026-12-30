/**
 * static/vendor/help_tips.js
 *
 * Unified plain-language contextual help system for Gajkesari:
 *  - Desktop (mouse hover & keyboard focus): sleek satin floating tooltip on any [data-help] control
 *  - Mobile / Touch (or clicking any subtle 'i' button [data-help-modal]): calm centered/bottom info popover
 *
 * Zero dependencies, XSS-safe (textContent only), viewport-clamped, WCAG 2.2 keyboard accessible.
 */
(function (global) {
  "use strict";

  let tipEl = null;
  let tipTitleEl = null;
  let tipBodyEl = null;
  let activeHoverTarget = null;
  let hideTimer = null;

  let modalOverlay = null;
  let modalTitleEl = null;
  let modalBodyEl = null;
  let lastTriggerEl = null;

  function isTouchOnlyDevice() {
    return (
      typeof window.matchMedia === "function" &&
      window.matchMedia("(hover: none)").matches
    );
  }

  function ensureHoverTip() {
    if (tipEl) return tipEl;
    tipEl = document.createElement("div");
    tipEl.id = "gkHelpHoverTooltip";
    tipEl.setAttribute("role", "tooltip");
    tipEl.className = "gk-help-tooltip hidden";

    tipTitleEl = document.createElement("div");
    tipTitleEl.className = "gk-help-tooltip-title";

    tipBodyEl = document.createElement("div");
    tipBodyEl.className = "gk-help-tooltip-body";

    tipEl.appendChild(tipTitleEl);
    tipEl.appendChild(tipBodyEl);
    document.body.appendChild(tipEl);
    return tipEl;
  }

  function positionTooltip(target) {
    if (!tipEl || !target) return;
    const rect = target.getBoundingClientRect();
    const tipRect = tipEl.getBoundingClientRect();
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const gap = 10;

    let top = rect.bottom + gap;
    if (
      top + tipRect.height > vh - 12 &&
      rect.top - tipRect.height - gap > 12
    ) {
      top = rect.top - tipRect.height - gap;
    }
    let left = rect.left + rect.width / 2 - tipRect.width / 2;
    left = Math.max(12, Math.min(vw - tipRect.width - 12, left));

    tipEl.style.top = `${Math.round(top)}px`;
    tipEl.style.left = `${Math.round(left)}px`;
  }

  function showHoverTip(target) {
    if (!target || isTouchOnlyDevice()) return;
    const text = target.getAttribute("data-help");
    if (!text) return;
    const title = target.getAttribute("data-help-title") || "";
    clearTimeout(hideTimer);
    activeHoverTarget = target;
    ensureHoverTip();
    tipTitleEl.textContent = title;
    tipTitleEl.style.display = title ? "block" : "none";
    tipBodyEl.textContent = text;
    tipEl.classList.remove("hidden");
    positionTooltip(target);
  }

  function hideHoverTip(immediate) {
    clearTimeout(hideTimer);
    const doHide = () => {
      activeHoverTarget = null;
      if (tipEl) tipEl.classList.add("hidden");
    };
    if (immediate) doHide();
    else hideTimer = setTimeout(doHide, 80);
  }

  function ensureModal() {
    if (modalOverlay) return modalOverlay;
    modalOverlay = document.createElement("div");
    modalOverlay.id = "gkHelpInfoSheet";
    modalOverlay.className = "gk-help-sheet-backdrop hidden";
    modalOverlay.setAttribute("role", "dialog");
    modalOverlay.setAttribute("aria-modal", "true");
    modalOverlay.setAttribute("aria-labelledby", "gkHelpSheetTitle");

    const card = document.createElement("div");
    card.className = "gk-help-sheet-card";

    const hdr = document.createElement("div");
    hdr.className = "gk-help-sheet-header";

    const badge = document.createElement("span");
    badge.className = "gk-help-sheet-icon";
    badge.setAttribute("aria-hidden", "true");
    badge.textContent = "i";

    modalTitleEl = document.createElement("h3");
    modalTitleEl.id = "gkHelpSheetTitle";
    modalTitleEl.className = "gk-help-sheet-title";

    hdr.appendChild(badge);
    hdr.appendChild(modalTitleEl);

    modalBodyEl = document.createElement("p");
    modalBodyEl.className = "gk-help-sheet-body";

    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "gk-help-sheet-close";
    closeBtn.textContent = "Got it";
    closeBtn.addEventListener("click", closeHelpSheet);

    card.appendChild(hdr);
    card.appendChild(modalBodyEl);
    card.appendChild(closeBtn);
    modalOverlay.appendChild(card);

    modalOverlay.addEventListener("click", (ev) => {
      if (ev.target === modalOverlay) closeHelpSheet();
    });
    document.body.appendChild(modalOverlay);
    return modalOverlay;
  }

  function openHelpSheet(title, text, triggerEl) {
    hideHoverTip(true);
    lastTriggerEl = triggerEl || null;
    ensureModal();
    modalTitleEl.textContent = title || "Quick Guide";
    modalBodyEl.textContent = text || "";
    modalOverlay.classList.remove("hidden");
    const btn = modalOverlay.querySelector("button");
    if (btn) btn.focus();
  }

  function closeHelpSheet() {
    if (modalOverlay) modalOverlay.classList.add("hidden");
    if (lastTriggerEl && typeof lastTriggerEl.focus === "function") {
      try {
        lastTriggerEl.focus();
      } catch (_) {}
    }
    lastTriggerEl = null;
  }

  /**
   * Helper for dynamic JS widgets (e.g. muhurat_clock.js) to build a subtle 'i' info button.
   */
  function createInfoButton(title, text) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "gk-info-btn";
    btn.setAttribute("aria-label", `Explain ${title}`);
    btn.setAttribute("data-help-modal", text);
    btn.setAttribute("data-help-title", title);
    btn.setAttribute("data-help", text);
    btn.textContent = "i";
    return btn;
  }

  // Delegated listeners so dynamically rendered widgets (like the 24h Muhurat Clock) work automatically
  document.addEventListener(
    "pointerenter",
    (ev) => {
      if (ev.pointerType === "touch") return;
      const el =
        ev.target && ev.target.closest
          ? ev.target.closest("[data-help]")
          : null;
      if (el) showHoverTip(el);
    },
    true,
  );

  document.addEventListener(
    "pointerleave",
    (ev) => {
      if (ev.pointerType === "touch") return;
      if (
        activeHoverTarget &&
        ev.target &&
        ev.target.closest &&
        ev.target.closest("[data-help]") === activeHoverTarget
      ) {
        hideHoverTip(false);
      }
    },
    true,
  );

  document.addEventListener(
    "focusin",
    (ev) => {
      const el =
        ev.target && ev.target.closest
          ? ev.target.closest("[data-help]")
          : null;
      if (el && !el.hasAttribute("data-help-modal")) showHoverTip(el);
    },
    true,
  );

  document.addEventListener(
    "focusout",
    () => {
      hideHoverTip(true);
    },
    true,
  );

  document.addEventListener(
    "click",
    (ev) => {
      const trigger =
        ev.target && ev.target.closest
          ? ev.target.closest("[data-help-modal]")
          : null;
      if (trigger) {
        ev.preventDefault();
        ev.stopPropagation();
        openHelpSheet(
          trigger.getAttribute("data-help-title") || "Quick Guide",
          trigger.getAttribute("data-help-modal") ||
            trigger.getAttribute("data-help") ||
            "",
          trigger,
        );
      }
    },
    true,
  );

  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") {
      hideHoverTip(true);
      closeHelpSheet();
    }
  });

  window.addEventListener("scroll", () => hideHoverTip(true), {
    passive: true,
  });
  window.addEventListener("resize", () => hideHoverTip(true), {
    passive: true,
  });

  global.GajkesariHelp = {
    openHelpSheet,
    closeHelpSheet,
    createInfoButton,
    showHoverTip,
    hideHoverTip,
  };
})(window);
