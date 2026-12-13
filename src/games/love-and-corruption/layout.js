(() => {
  const styleId = "vnrevival-love-and-corruption-layout";
  if (document.getElementById(styleId)) return;

  const stylesheet = document.createElement("style");
  stylesheet.id = styleId;
  stylesheet.textContent = __GAME_LAYOUT_CSS__;
  document.head.append(stylesheet);

  const russianText = '[data-vnrevival-language="ru"]';
  const fontSizeMarker = "data-lac-scaled-russian-font";
  const trackedText = `${russianText},[${fontSizeMarker}]`;
  const fontSettingsKey = "love-and-corruption-translator.font-settings.v1";
  const fontScaleOptions = Array.from({ length: 13 }, (_, index) => 70 + index * 5);
  const fontSettings = { interface: 85, story: 100 };
  try {
    const saved = JSON.parse(localStorage.getItem(fontSettingsKey));
    for (const group of Object.keys(fontSettings)) {
      if (fontScaleOptions.includes(saved?.[group])) fontSettings[group] = saved[group];
    }
  } catch (_) {
    // Keep the defaults if saved settings are unavailable.
  }
  const resizedText = new Map();
  let fontFrame = 0;

  function resizeRussianText() {
    fontFrame = 0;
    for (const [element, { initial, priority, applied }] of resizedText) {
      const style = element.style;
      // The game may update its own inline font size between passes.
      if (style.fontSize === applied && style.getPropertyPriority("font-size") === "important") {
        if (initial) style.setProperty("font-size", initial, priority);
        else style.removeProperty("font-size");
      }
      element.removeAttribute(fontSizeMarker);
    }
    resizedText.clear();
    if (fontSettings.interface === 100 && fontSettings.story === 100) return;

    // Measure the original sizes together so nested controls scale only once.
    const measurements = [];
    const adapter = window.VNRevivalGameAdapter;
    for (const element of document.querySelectorAll(russianText)) {
      const isInterface = adapter.isRussianInterfaceElement(element);
      if (!isInterface && !element.closest(adapter.categorySelectors.story)) continue;
      const scale = fontSettings[isInterface ? "interface" : "story"];
      if (scale === 100 && !element.parentElement?.closest(russianText)) continue;
      const size = Number.parseFloat(getComputedStyle(element).fontSize);
      if (Number.isFinite(size)) measurements.push([element, size * scale / 100]);
    }
    for (const [element, size] of measurements) {
      const style = element.style;
      const initial = style.fontSize;
      const priority = style.getPropertyPriority("font-size");
      style.setProperty("font-size", `${size}px`, "important");
      element.setAttribute(fontSizeMarker, "");
      resizedText.set(element, { initial, priority, applied: style.fontSize });
    }
  }

  function scheduleRussianFontResize() {
    if (!fontFrame) fontFrame = requestAnimationFrame(resizeRussianText);
  }

  function mountFontSettings() {
    const shadow = document.getElementById("vnrevival-translator-love-and-corruption")?.shadowRoot;
    const settingsPanel = shadow?.querySelector(".settings");
    if (!settingsPanel) return;

    const section = document.createElement("details");
    section.className = "lacFontSettings";
    section.innerHTML = `<summary></summary>
      <label class="title" for="lac-interface-font-size"></label>
      <select id="lac-interface-font-size"></select>
      <label class="title" for="lac-story-font-size"></label>
      <select id="lac-story-font-size"></select>`;
    const style = document.createElement("style");
    style.textContent = `.lacFontSettings { margin: 8px 0; padding: 6px 8px; border: 1px solid var(--border); border-radius: 6px; }
      .lacFontSettings summary { cursor: pointer; color: var(--text); }`;
    shadow.append(style);
    settingsPanel.prepend(section);

    const labels = {
      en: { section: "Text size", interface: "Russian interface", story: "Russian dialogue and narration" },
      ru: { section: "Размер текста", interface: "Русский интерфейс", story: "Реплики и повествование" },
    };
    function setLabels() {
      const { language, translateInterface } = window.__vnRevivalTranslator.settings();
      const copy = labels[translateInterface && language === "ru" ? "ru" : "en"];
      section.querySelector("summary").textContent = copy.section;
      for (const group of Object.keys(fontSettings)) {
        section.querySelector(`label[for="lac-${group}-font-size"]`).textContent = copy[group];
      }
    }

    for (const group of Object.keys(fontSettings)) {
      const select = section.querySelector(`#lac-${group}-font-size`);
      for (const scale of fontScaleOptions) select.add(new Option(`${scale}%`, String(scale)));
      select.value = String(fontSettings[group]);
      select.addEventListener("change", () => {
        const scale = Number(select.value);
        if (!fontScaleOptions.includes(scale)) return;
        fontSettings[group] = scale;
        try {
          localStorage.setItem(fontSettingsKey, JSON.stringify(fontSettings));
        } catch (_) {
          // The chosen size still applies to this session.
        }
        scheduleRussianFontResize();
      });
    }
    shadow.querySelector(".language").addEventListener("change", setLabels);
    shadow.querySelector(".interfaceTranslation").addEventListener("change", setLabels);
    setLabels();
  }

  let menu = null;
  let lastHeight = 0;
  function reserveMenuSpace() {
    const height = menu ? Math.ceil(menu.getBoundingClientRect().height) : 0;
    if (height === lastHeight) return;
    lastHeight = height;
    document.documentElement.style.setProperty("--lac-action-menu-height", `${height}px`);
  }

  const resizeObserver = new ResizeObserver(reserveMenuSpace);
  function observeMenu() {
    const nextMenu = document.getElementById("actionMenu");
    if (menu === nextMenu) return;
    if (menu) resizeObserver.unobserve(menu);
    menu = nextMenu;
    if (menu) resizeObserver.observe(menu);
    reserveMenuSpace();
  }

  function hasTrackedText(node) {
    return node instanceof Element && (node.matches(trackedText) || node.querySelector(trackedText));
  }

  // The game replaces the shortcut grid and can move existing translated controls.
  new MutationObserver(records => {
    observeMenu();
    if (records.some(record => record.type === "attributes"
        ? record.oldValue !== record.target.getAttribute("data-vnrevival-language")
          && (record.oldValue === "ru" || record.target.matches(russianText))
        : [...record.addedNodes, ...record.removedNodes].some(hasTrackedText))) {
      scheduleRussianFontResize();
    }
  }).observe(document.body, {
    childList: true, subtree: true, attributes: true, attributeOldValue: true,
    attributeFilter: ["data-vnrevival-language"],
  });
  window.addEventListener("resize", scheduleRussianFontResize);
  observeMenu();
  queueMicrotask(mountFontSettings);
})();
