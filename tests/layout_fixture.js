(() => {
  const styles = document.createElement("style");
  styles.textContent = `
    #story { height: 100vh; }
    #passages { position: fixed; inset: 0; overflow: hidden; }
    .menuPassageProp-Navigation > * {
      position: fixed; top: 0; left: 0; right: 0; margin-inline: auto;
      height: 81.5vh; width: 65vw; overflow: auto;
      mask-image: linear-gradient(#000 60%, transparent);
    }
    .menuPassageProp-Battle > * { position: fixed; top: 0; width: 100vw; height: 100vh; }
    .charDialogue { position: relative; display: flex; width: 56vw; height: 17.5vh; overflow: hidden; }
    .charDialogue-Bust { position: relative; width: 9.3vw; height: 9.3vw; }
    .charDialogue-Name { position: absolute; left: 9vw; top: .7vh; width: 47vw; height: 4vh; }
    .charDialogue-Text { position: absolute; left: 10vw; top: 4vh; width: 45vw; height: 12vh;
      overflow-x: hidden; overflow-y: auto !important; }
    .actionMenu { position: fixed; bottom: 0; left: 50%; transform: translateX(-50%);
      display: grid; width: 67vw; height: 20vh;
      grid-template-columns: repeat(5, 13vw); grid-template-rows: repeat(5, 3vw); }
    .actionLink { position: relative; max-height: 5vh; max-width: 28vh; padding-top: 2vh;
      border: 2px solid #595959; }
    .actionLink:hover { box-shadow: .1vh .1vh .2vh #60c7ce; }
    .actionMenuID { position: absolute; top: 1vh; left: 11.7vw; }
    #test-hud, #test-toast { position: fixed; width: 18vw; top: 2vh; height: 20vh; }
    #test-hud { left: 1vw; } #test-toast { right: 2vw; }
  `;
  document.head.prepend(styles);

  const story = document.createElement("div");
  story.id = "story";
  story.innerHTML = `
    <div id="passages" class="menuPassageProp-Navigation">
      <div class="passage" dir="rtl">
        <div id="fixture-intro"></div>
        <div class="charDialogue">
          <div class="charDialogue-Bust"></div>
          <div class="charDialogue-Name" dir="rtl"><span class="charDialogue-Text-Align">المتحدث</span></div>
          <div class="charDialogue-Text" dir="rtl"></div>
        </div>
      </div>
    </div>
    <div id="actionMenu" class="actionMenu"></div>
    <div id="test-hud"></div><div id="test-toast"></div>
  `;
  document.querySelector("#passages").replaceWith(story);

  const byId = id => document.getElementById(id);
  const passages = byId("passages");
  const readingArea = passages.firstElementChild;
  const card = readingArea.querySelector(".charDialogue");
  const dialogue = card.querySelector(".charDialogue-Text");
  const portrait = card.querySelector(".charDialogue-Bust");
  const intro = byId("fixture-intro");
  const title = "Überprüfung der Ausrüstung und ihrer außergewöhnlichen Eigenschaften ";
  intro.textContent = title.repeat(5);
  dialogue.textContent = "أقرأ النص كاملاً وأراجع الأرقام 123 والخيارات المتاحة قبل متابعة الحديث. ".repeat(75);
  const directions = ["🡸 West", "🡹 North", "🡺 East", "🡻 South"];
  for (let i = 1; i <= 15; i++) {
    const item = document.createElement("div");
    item.className = "actionLink";
    item.id = `button-${i}`;
    item.textContent = i === 1 ? title.repeat(2) : directions[i - 2] || "Continue";
    const key = document.createElement("span");
    key.className = "actionMenuID";
    key.textContent = String(i);
    item.append(key);
    byId("actionMenu").append(item);
  }

  function inspect() {
    const area = readingArea.getBoundingClientRect();
    const menu = byId("actionMenu").getBoundingClientRect();
    const text = dialogue.getBoundingClientRect();
    const firstButton = byId("actionMenu").firstElementChild;
    const label = document.createRange();
    label.selectNodeContents(firstButton.firstChild);
    const labelRect = label.getBoundingClientRect();
    const button = firstButton.getBoundingClientRect();
    const cells = Array.from(byId("actionMenu").children, item => item.getBoundingClientRect());
    const cellBordersClear = cells.every((cell, index) => {
      const nextColumn = index % 5 < 4 ? cells[index + 1] : null;
      const nextRow = cells[index + 5];
      return (!nextColumn || cell.right <= nextColumn.left) && (!nextRow || cell.bottom <= nextRow.top);
    });
    return {
      clearsMenu: area.bottom <= menu.top,
      clearsHud: area.left >= byId("test-hud").getBoundingClientRect().right
        && area.right <= byId("test-toast").getBoundingClientRect().left,
      portraitClear: portrait.getBoundingClientRect().right <= text.left,
      rtlPreserved: getComputedStyle(dialogue).direction === "rtl",
      noTextFade: getComputedStyle(readingArea).maskImage === "none",
      dialogueFits: text.bottom <= card.getBoundingClientRect().bottom && dialogue.scrollHeight <= dialogue.clientHeight + 1,
      shortcutFits: labelRect.bottom <= button.bottom && labelRect.left >= button.left && labelRect.right <= button.right,
      cellBordersClear,
    };
  }

  window.layoutFixture = {
    inspect,
    shortcutHoverPoint() {
      const button = byId("button-2").getBoundingClientRect();
      return { x: (button.left + button.right) / 2, y: button.top + 6 };
    },
    shortcutGeometry() {
      const menu = byId("actionMenu"), button = menu.firstElementChild;
      const range = document.createRange();
      range.selectNodeContents(button.firstChild);
      const style = getComputedStyle(button);
      return { button: button.getBoundingClientRect().toJSON(), text: range.getBoundingClientRect().toJSON(),
        rows: getComputedStyle(menu).gridTemplateRows, height: style.height, maxHeight: style.maxHeight,
        padding: style.padding, whiteSpace: style.whiteSpace };
    },
    setStyleEnabled(enabled) { byId("vnrevival-love-and-corruption-layout").sheet.disabled = !enabled; },
    lastLineReachable() {
      readingArea.scrollTop = readingArea.scrollHeight;
      const line = document.createRange();
      line.selectNodeContents(dialogue.firstChild);
      const tail = Array.from(line.getClientRects()).at(-1);
      const area = readingArea.getBoundingClientRect();
      return readingArea.scrollTop > 0 && tail.top >= area.top && tail.bottom <= area.bottom;
    },
    showBattle(passage) {
      passages.className = "menuPassageProp-Battle";
      readingArea.dataset.passage = passage;
      return readingArea.getBoundingClientRect().width;
    },
    replaceMenu(hidden) {
      const menu = byId("actionMenu");
      const replacement = menu.cloneNode(true);
      replacement.style.display = hidden ? "none" : "";
      menu.replaceWith(replacement);
    },
  };
})();
