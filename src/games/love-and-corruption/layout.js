(() => {
  const styleId = "vnrevival-love-and-corruption-layout";
  if (document.getElementById(styleId)) return;

  const stylesheet = document.createElement("style");
  stylesheet.id = styleId;
  stylesheet.textContent = __GAME_LAYOUT_CSS__;
  document.head.append(stylesheet);

  const russianText = '[data-vnrevival-language="ru"]';
  const compactFontMarker = "data-lac-compact-russian-font";
  const trackedText = `${russianText},[${compactFontMarker}]`;
  const compactFontScale = .85;
  const resizedText = new Map();
  let fontFrame = 0;

  function resizeRussianInterfaceText() {
    fontFrame = 0;
    for (const [element, { initial, priority, applied }] of resizedText) {
      const style = element.style;
      // The game may update its own inline font size between passes.
      if (style.fontSize === applied && style.getPropertyPriority("font-size") === "important") {
        if (initial) style.setProperty("font-size", initial, priority);
        else style.removeProperty("font-size");
      }
      element.removeAttribute(compactFontMarker);
    }
    resizedText.clear();

    // Measure the original sizes together so nested controls scale only once.
    const measurements = [];
    for (const element of document.querySelectorAll(russianText)) {
      if (!window.VNRevivalGameAdapter.isRussianInterfaceElement(element)) continue;
      const size = Number.parseFloat(getComputedStyle(element).fontSize);
      if (Number.isFinite(size)) measurements.push([element, size]);
    }
    for (const [element, size] of measurements) {
      const style = element.style;
      const initial = style.fontSize;
      const priority = style.getPropertyPriority("font-size");
      style.setProperty("font-size", `${size * compactFontScale}px`, "important");
      element.setAttribute(compactFontMarker, "");
      resizedText.set(element, { initial, priority, applied: style.fontSize });
    }
  }

  function scheduleRussianFontResize() {
    if (!fontFrame) fontFrame = requestAnimationFrame(resizeRussianInterfaceText);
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
})();
