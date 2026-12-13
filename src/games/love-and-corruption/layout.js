(() => {
  const styleId = "vnrevival-love-and-corruption-layout";
  if (document.getElementById(styleId)) return;

  const stylesheet = document.createElement("style");
  stylesheet.id = styleId;
  stylesheet.textContent = __GAME_LAYOUT_CSS__;
  document.head.append(stylesheet);

  const { sourceLanguage, storageNamespace } = window.VNRevivalGameConfig;
  const targetLanguages = new Set(window.VNRevivalTranslatorLanguages.map(([code]) => code));
  targetLanguages.delete(sourceLanguage);
  const translatedText = "[data-vnrevival-language]";
  const fontSizeMarker = "data-lac-scaled-font";
  const trackedText = `${translatedText},[${fontSizeMarker}]`;
  const fontSettingsKey = `${storageNamespace}.font-settings.v2`;
  const fontScaleOptions = [];
  for (let scale = 50; scale <= 130; scale += 5) fontScaleOptions.push(scale);
  const groups = ["interface", "story"];
  const fontSettingsByLanguage = new Map();
  const originalSizes = { interface: 100, story: 100 };
  const russianDefaults = { interface: 85, story: 100 };
  const defaultsFor = language => language === "ru" ? russianDefaults : originalSizes;
  const sizesFor = language => fontSettingsByLanguage.get(language) || defaultsFor(language);

  function readSettings(key) {
    try {
      return JSON.parse(localStorage.getItem(key));
    } catch (_) {
      return null;
    }
  }

  const savedByLanguage = readSettings(fontSettingsKey);
  const legacyRussianSettings = readSettings(`${storageNamespace}.font-settings.v1`);
  for (const language of targetLanguages) {
    const saved = savedByLanguage?.[language] ?? (language === "ru" ? legacyRussianSettings : null);
    if (!saved) continue;
    const sizes = { ...defaultsFor(language) };
    for (const group of groups) {
      if (fontScaleOptions.includes(saved[group])) sizes[group] = saved[group];
    }
    fontSettingsByLanguage.set(language, sizes);
  }
  const resizedText = new Map();
  let fontFrame = 0;

  function resizeTranslatedText() {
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
    const settings = window.__vnRevivalTranslator?.settings();
    if (!settings || settings.mode === "source" || settings.language === sourceLanguage) return;
    const sizes = sizesFor(settings.language);
    if (sizes.interface === 100 && sizes.story === 100) return;

    // Measure the original sizes together so nested controls scale only once.
    const measurements = [];
    const adapter = window.VNRevivalGameAdapter;
    for (const element of document.querySelectorAll(translatedText)) {
      if (element.dataset.vnrevivalLanguage !== settings.language) continue;
      const isInterface = adapter.isInterfaceElement(element);
      if (!isInterface && !element.closest(adapter.categorySelectors.story)) continue;
      const scale = sizes[isInterface ? "interface" : "story"];
      if (scale === 100 && !element.parentElement?.closest(translatedText)) continue;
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

  function scheduleFontResize() {
    if (!fontFrame) fontFrame = requestAnimationFrame(resizeTranslatedText);
  }

  const nameField = "#introNaming > input.macro-textbox";
  function displayDefaultPlayerName() {
    const field = document.querySelector(nameField);
    if (!field) return;
    const translator = window.__vnRevivalTranslator;
    const settings = translator?.settings();
    const name = field.value === "Kristan" && settings?.mode === "translated"
      && targetLanguages.has(settings.language)
      ? translator.siteGlossaryTerm("Kristan", settings.language) : "";
    if (name) field.parentElement.dataset.lacDefaultName = name;
    else delete field.parentElement.dataset.lacDefaultName;
  }

  function mountFontSettings() {
    const shadow = document.getElementById("vnrevival-translator-love-and-corruption")?.shadowRoot;
    const settingsPanel = shadow?.querySelector(".settings");
    if (!settingsPanel) return;
    const languageSelect = shadow.querySelector(".language");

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
      en: { section: "Text size", interface: "Game interface", story: "Dialogue and narration" },
      ru: { section: "Размер текста", interface: "Интерфейс игры", story: "Реплики и повествование" },
    };
    function syncControls() {
      const { language, translateInterface } = window.__vnRevivalTranslator.settings();
      const copy = labels[translateInterface && language === "ru" ? "ru" : "en"];
      section.hidden = !targetLanguages.has(language);
      const languageName = languageSelect.selectedOptions[0]?.textContent || language;
      section.querySelector("summary").textContent = `${copy.section} · ${languageName}`;
      for (const group of groups) {
        section.querySelector(`label[for="lac-${group}-font-size"]`).textContent = copy[group];
        section.querySelector(`#lac-${group}-font-size`).value = String(sizesFor(language)[group]);
      }
      scheduleFontResize();
      displayDefaultPlayerName();
    }

    for (const group of groups) {
      const select = section.querySelector(`#lac-${group}-font-size`);
      for (const scale of fontScaleOptions) select.add(new Option(`${scale}%`, String(scale)));
      select.addEventListener("change", () => {
        const { language } = window.__vnRevivalTranslator.settings();
        const scale = Number(select.value);
        if (!targetLanguages.has(language) || !fontScaleOptions.includes(scale)) return;
        fontSettingsByLanguage.set(language, { ...sizesFor(language), [group]: scale });
        try {
          localStorage.setItem(fontSettingsKey, JSON.stringify(Object.fromEntries(fontSettingsByLanguage)));
        } catch (_) {
          // The chosen size still applies to this session.
        }
        scheduleFontResize();
      });
    }
    languageSelect.addEventListener("change", syncControls);
    shadow.querySelector(".interfaceTranslation").addEventListener("change", syncControls);
    new MutationObserver(syncControls).observe(languageSelect, { childList: true });
    syncControls();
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
    displayDefaultPlayerName();
    if (records.some(record => record.type === "attributes"
        ? record.oldValue !== record.target.getAttribute("data-vnrevival-language")
        : [...record.addedNodes, ...record.removedNodes].some(hasTrackedText))) {
      scheduleFontResize();
    }
  }).observe(document.body, {
    childList: true, subtree: true, attributes: true, attributeOldValue: true,
    attributeFilter: ["data-vnrevival-language"],
  });
  window.addEventListener("resize", scheduleFontResize);
  document.addEventListener("input", event => {
    if (event.target instanceof Element && event.target.matches(nameField)) displayDefaultPlayerName();
  });
  observeMenu();
  queueMicrotask(mountFontSettings);
})();
