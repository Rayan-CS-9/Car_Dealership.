/* ==========================================================================
   Al-Shaqra Motors — Client Interactions
   - Modern Web Guidance dark-mode-toggle (light/dark/system via <meta>)
   - Native <dialog closedby="any"> + fallback for browsers lacking closedby/overlay
   - Interactive Saudi bank financing calculator (tabular-nums live math)
   - Scrolled header state via IntersectionObserver (zero scroll-event jank)
   ========================================================================== */

(() => {
  const SCHEME_KEY = "color-scheme";
  const metaScheme = document.querySelector('meta[name="color-scheme"]');
  const darkQuery = window.matchMedia("(prefers-color-scheme: dark)");

  function getStoredScheme() {
    try {
      const val = localStorage.getItem(SCHEME_KEY);
      return val === "light" || val === "dark" ? val : null;
    } catch {
      return null;
    }
  }

  function applyScheme(value) {
    if (!metaScheme) return;
    metaScheme.content = value || "light dark";
  }

  function currentRenderedScheme() {
    return getStoredScheme() || (darkQuery.matches ? "dark" : "light");
  }

  const themeBtn = document.querySelector("[data-theme-toggle]");
  if (themeBtn) {
    themeBtn.addEventListener("click", () => {
      const target = currentRenderedScheme() === "dark" ? "light" : "dark";
      const systemScheme = darkQuery.matches ? "dark" : "light";
      try {
        if (target === systemScheme) {
          localStorage.removeItem(SCHEME_KEY);
          applyScheme(null);
        } else {
          localStorage.setItem(SCHEME_KEY, target);
          applyScheme(target);
        }
      } catch {
        applyScheme(target);
      }
    });
  }

  window.addEventListener("storage", (event) => {
    if (event.key === SCHEME_KEY) {
      applyScheme(getStoredScheme());
    }
  });

  // ── Scrolled header separation on hero-led home page ──────────────────────
  const header = document.querySelector(".site-header");
  const sentinel = document.querySelector("[data-hero-sentinel]");
  if (header && sentinel && "IntersectionObserver" in window) {
    const io = new IntersectionObserver(
      (entries) => {
        header.classList.toggle("is-scrolled", !entries[0].isIntersecting);
      },
      { threshold: 0 }
    );
    io.observe(sentinel);
  }

  // ── Native <dialog> Top-Layer Helpers + Fallbacks (Modern Web Guidance) ───
  let supportsDisplayTransition;
  function canTransitionDisplay() {
    if (supportsDisplayTransition !== undefined) return supportsDisplayTransition;
    if (!window.CSS?.supports?.("transition-behavior", "allow-discrete") || !document.body) {
      return false;
    }
    const probe = document.createElement("div");
    probe.style.cssText = "transition: display 1s allow-discrete !important; display: block;";
    document.body.appendChild(probe);
    getComputedStyle(probe).display;
    probe.style.display = "none";
    supportsDisplayTransition = getComputedStyle(probe).display === "block";
    probe.remove();
    return supportsDisplayTransition;
  }

  function supportsTopLayerExit() {
    return Boolean(window.CSS?.supports?.("overlay", "auto") && canTransitionDisplay());
  }

  async function closeTopLayer(dialog) {
    if (!dialog || !dialog.open) return;
    if (!supportsTopLayerExit()) {
      dialog.setAttribute("data-closing", "");
      const animations = dialog.getAnimations({ subtree: true });
      if (animations.length > 0) {
        await Promise.race([
          Promise.allSettled(animations.map((a) => a.finished)),
          new Promise((r) => setTimeout(r, 400)),
        ]);
      }
      if (!dialog.hasAttribute("data-closing")) return;
      dialog.removeAttribute("data-closing");
    }
    dialog.close();
  }

  const supportsClosedBy = "closedBy" in HTMLDialogElement.prototype;

  document.querySelectorAll("dialog.modal").forEach((dialog) => {
    dialog.addEventListener("cancel", (event) => {
      event.preventDefault();
      closeTopLayer(dialog);
    });

    if (!supportsClosedBy) {
      dialog.addEventListener("click", (event) => {
        if (event.target !== dialog) return;
        const rect = dialog.getBoundingClientRect();
        const inside =
          rect.top <= event.clientY &&
          event.clientY <= rect.top + rect.height &&
          rect.left <= event.clientX &&
          event.clientX <= rect.left + rect.width;
        if (!inside) {
          closeTopLayer(dialog);
        }
      });
    }

    dialog.querySelectorAll("[data-close-modal]").forEach((btn) => {
      btn.addEventListener("click", () => closeTopLayer(dialog));
    });
  });

  // Declarative modal launchers + prefilling car / sale context
  document.querySelectorAll("[data-open-modal]").forEach((trigger) => {
    trigger.addEventListener("click", () => {
      const id = trigger.getAttribute("data-open-modal");
      const dialog = document.getElementById(id);
      if (!dialog) return;

      const carId = trigger.getAttribute("data-car-id");
      const carPrice = trigger.getAttribute("data-car-price");
      if (id === "sellModal" && carId) {
        const carSelect = dialog.querySelector('select[name="car_id"]');
        const amtInput = dialog.querySelector('input[name="amount"]');
        if (carSelect) carSelect.value = carId;
        if (amtInput && carPrice) amtInput.value = Math.round(Number(carPrice));
      }

      const saleId = trigger.getAttribute("data-sale-id");
      const saleBalance = trigger.getAttribute("data-sale-balance");
      if (id === "paymentModal" && saleId) {
        const saleInput = dialog.querySelector('input[name="sale_id"]');
        const amtInput = dialog.querySelector('input[name="amount"]');
        const saleLabel = dialog.querySelector("[data-payment-sale-label]");
        if (saleInput) saleInput.value = saleId;
        if (amtInput && saleBalance) amtInput.value = Math.max(1000, Math.round(Number(saleBalance)));
        if (saleLabel) saleLabel.textContent = `#${saleId}`;
      }

      if (id === "voidModal" && saleId) {
        const form = dialog.querySelector("form");
        const label = dialog.querySelector("[data-void-sale-label]");
        if (form) form.action = `/actions/sales/${saleId}/void`;
        if (label) label.textContent = trigger.getAttribute("data-sale-summary") || `#${saleId}`;
      }

      dialog.showModal();
    });
  });

  // Auto-sync initial payment amount when user switches car inside Sell modal
  const sellCarSelect = document.querySelector('#sellModal select[name="car_id"]');
  const sellAmtInput = document.querySelector('#sellModal input[name="amount"]');
  if (sellCarSelect && sellAmtInput) {
    sellCarSelect.addEventListener("change", () => {
      const opt = sellCarSelect.selectedOptions[0];
      const price = opt?.getAttribute("data-price");
      if (price) sellAmtInput.value = Math.round(Number(price));
    });
  }

  // ── Financing Calculator (Home Page) ──────────────────────────────────────
  const calcRoot = document.querySelector("[data-financing-calc]");
  if (calcRoot) {
    const carSel = calcRoot.querySelector("[data-calc-car]");
    const downRange = calcRoot.querySelector("[data-calc-down]");
    const downOut = calcRoot.querySelector("[data-calc-down-val]");
    const rateRange = calcRoot.querySelector("[data-calc-rate]");
    const rateOut = calcRoot.querySelector("[data-calc-rate-val]");
    const monthlyOut = calcRoot.querySelector("[data-calc-monthly]");
    const financedOut = calcRoot.querySelector("[data-calc-financed]");
    const totalOut = calcRoot.querySelector("[data-calc-total]");
    const barFill = calcRoot.querySelector("[data-calc-bar]");
    const termButtons = calcRoot.querySelectorAll("[data-calc-term]");
    let months = 60;

    const fmt = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });

    function recalc() {
      const price = Number(carSel?.value || 132000);
      const downPct = Number(downRange?.value || 20);
      const ratePct = Number(rateRange?.value || 3.5);
      const downAmt = Math.round(price * (downPct / 100));
      const principal = Math.max(0, price - downAmt);
      const years = months / 12;
      const totalProfit = principal * (ratePct / 100) * years;
      const totalPayable = Math.round(principal + totalProfit);
      const monthly = months > 0 ? Math.round(totalPayable / months) : 0;

      if (downOut) downOut.textContent = `${downPct}% (${fmt.format(downAmt)})`;
      if (rateOut) rateOut.textContent = `${ratePct.toFixed(1)}%`;
      if (monthlyOut) monthlyOut.textContent = fmt.format(monthly);
      if (financedOut) financedOut.textContent = fmt.format(principal);
      if (totalOut) totalOut.textContent = fmt.format(totalPayable + downAmt);
      if (barFill) barFill.style.inlineSize = `${downPct}%`;
    }

    carSel?.addEventListener("change", recalc);
    downRange?.addEventListener("input", recalc);
    rateRange?.addEventListener("input", recalc);
    termButtons.forEach((btn) => {
      btn.addEventListener("click", () => {
        termButtons.forEach((b) => b.classList.remove("is-active"));
        btn.classList.add("is-active");
        months = Number(btn.getAttribute("data-calc-term") || 60);
        recalc();
      });
    });

    recalc();
  }

  // ── Vehicle Photo Upload Live Preview (Add Car Modal) ─────────────────────
  const uploadZone = document.querySelector("[data-upload-zone]");
  if (uploadZone) {
    const fileInput = uploadZone.querySelector("[data-upload-input]");
    const placeholder = uploadZone.querySelector("[data-upload-placeholder]");
    const previewWrap = uploadZone.querySelector("[data-upload-preview]");
    const previewImg = uploadZone.querySelector("[data-upload-img]");
    const clearBtn = uploadZone.querySelector("[data-upload-clear]");
    let objectUrl = null;

    function resetPreview() {
      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
        objectUrl = null;
      }
      if (fileInput) fileInput.value = "";
      if (previewImg) previewImg.src = "";
      if (previewWrap) previewWrap.hidden = true;
      if (placeholder) placeholder.hidden = false;
    }

    function showFile(file) {
      if (!file || !file.type.startsWith("image/")) {
        resetPreview();
        return;
      }
      if (objectUrl) URL.revokeObjectURL(objectUrl);
      objectUrl = URL.createObjectURL(file);
      if (previewImg) previewImg.src = objectUrl;
      if (placeholder) placeholder.hidden = true;
      if (previewWrap) previewWrap.hidden = false;
    }

    fileInput?.addEventListener("change", () => showFile(fileInput.files?.[0]));
    clearBtn?.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      resetPreview();
    });

    ["dragenter", "dragover"].forEach((ev) => {
      uploadZone.addEventListener(ev, () => uploadZone.classList.add("is-dragover"));
    });
    ["dragleave", "drop"].forEach((ev) => {
      uploadZone.addEventListener(ev, () => uploadZone.classList.remove("is-dragover"));
    });
  }

  // ── Dismiss flash notifications cleanly ───────────────────────────────────
  document.querySelectorAll("[data-dismiss-flash]").forEach((btn) => {
    btn.addEventListener("click", () => btn.closest(".flash")?.remove());
  });
})();
