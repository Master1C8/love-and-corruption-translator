(() => {
  const styleId = "vnrevival-love-and-corruption-layout";
  if (document.getElementById(styleId)) return;

  const stylesheet = document.createElement("style");
  stylesheet.id = styleId;
  stylesheet.textContent = __GAME_LAYOUT_CSS__;
  document.head.append(stylesheet);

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

  // The game replaces the whole shortcut grid after changing passages.
  new MutationObserver(observeMenu).observe(document.body, { childList: true, subtree: true });
  observeMenu();
})();
