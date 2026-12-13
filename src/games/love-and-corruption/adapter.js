(function (root) {
  "use strict";

  const story = "#passages .passage";
  const control = "a,button,[role='link'],[role='button'],select,.actionLink";
  const tooltip = "[role='tooltip'],#skillTooltip,#inventoryTooltip,#storageTooltip";
  const storyText = ".charDialogue-Text,p,li,blockquote,dt,dd";
  const storyControls = "button,[role='button'],select,.actionLink,.charDialogue-Name";
  const storyLabels = "a,[role='link'],h1,h2,h3,h4,h5,h6";
  const privateSelectors = Object.freeze([
    "tw-storydata", "#init-screen", "#saves-list", "#saveDescContainer",
    "#passages .passage[data-passage='Start']",
    "#passages .passage[data-tags~='map:MainMenu']",
    "body[data-tags~='map:MainMenu']",
    "[contenteditable]:not([contenteditable='false'])"
  ]);

  root.VNRevivalGameAdapter = Object.freeze({
    contractVersion: 2,
    privateSelectors,
    categorySelectors: Object.freeze({ story, control, tooltip }),
    contextSelectors: Object.freeze([
      control, tooltip, "p", "li", "blockquote", "dt", "dd",
      "h1", "h2", "h3", "h4", "h5", "h6", story
    ]),
    classifyNode(node) {
      const element = node.parentElement;
      if (element.closest(tooltip)) return "tooltip";
      if (element.closest(control)) return "control";
      if (element.closest(story)) return "story";
      return "ui";
    },
    isInterfaceElement(element) {
      if (element.closest(tooltip)) return true;
      if (!element.closest(story)) return !element.matches("#story,#passages");
      if (element.closest(".charDialogue-Text")) return false;
      if (element.closest(storyControls)) return true;
      return !element.closest(storyText) && Boolean(element.closest(storyLabels));
    },
    getGameVersion(gameWindow) {
      const title = gameWindow?.document?.title || "";
      return /\bLove and Corruption\s+v(\d+\.\d+\.\d+)\b/i.exec(title)?.[1] || "";
    },
    correctTranslation(source, translation, language, _provider, lookupSiteGlossaryTerm) {
      return source === "Silversword" ? lookupSiteGlossaryTerm(source, language) || translation : translation;
    },
    hasSourceText(value, core) {
      return core.hasEnglishText(value);
    }
  });
})(typeof globalThis !== "undefined" ? globalThis : this);
