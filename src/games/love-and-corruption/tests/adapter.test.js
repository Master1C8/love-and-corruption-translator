"use strict";

const assert = require("node:assert/strict");
const test = require("node:test");
require("../adapter.js");

const adapter = globalThis.VNRevivalGameAdapter;
const { story, control, tooltip } = adapter.categorySelectors;

function nodeIn(...ancestors) {
  return { parentElement: { closest: (selectors) => ancestors.includes(selectors) } };
}

test("SugarCube passage choices are controls while surrounding dialogue is story text", () => {
  assert.equal(adapter.contractVersion, 2);
  assert.equal(story, "#passages .passage");
  assert.match(control, /\ba\b/);
  assert.ok(control.split(",").includes(".actionLink"));
  assert.deepEqual(tooltip.split(",").slice(1), ["#skillTooltip", "#inventoryTooltip", "#storageTooltip"]);
  assert.equal(adapter.classifyNode(nodeIn(story, control)), "control");
  assert.equal(adapter.classifyNode(nodeIn(story)), "story");
  assert.equal(adapter.classifyNode(nodeIn(story, tooltip)), "tooltip");
  assert.equal(adapter.classifyNode(nodeIn()), "ui");
});

test("the title screen, unrendered passages, save metadata and editable fields are excluded", () => {
  for (const selector of ["#passages .passage[data-passage='Start']", "tw-storydata", "#init-screen", "#saves-list", "#saveDescContainer"]) {
    assert.ok(adapter.privateSelectors.includes(selector));
  }
  assert.ok(adapter.privateSelectors.includes("[contenteditable]:not([contenteditable='false'])"));
});

test("the adapter reports a version only when present in the game title", () => {
  assert.equal(adapter.getGameVersion({ document: { title: "Love and Corruption v0.4.15" } }), "0.4.15");
  assert.equal(adapter.getGameVersion({ document: { title: "Love and Corruption" } }), "");
  assert.equal(adapter.getGameVersion({ document: { title: "Another Game v0.4.15" } }), "");
});

test("the standalone family name uses the selected language's glossary when available", () => {
  const lookup = (source, language) => {
    assert.equal(source, "Silversword");
    return { ru: "Серебряный Меч", zh: "银剑" }[language] || "";
  };
  assert.equal(adapter.correctTranslation("Silversword", "Сильверсворд", "ru", "google", lookup), "Серебряный Меч");
  assert.equal(adapter.correctTranslation("Silversword", "银刃", "zh", "openai-compatible", lookup), "银剑");
  assert.equal(adapter.correctTranslation("Silversword", "Silversword", "es", "google", lookup), "Silversword");
  assert.equal(adapter.correctTranslation("I am a Silversword.", "Soy de la familia Silversword.", "es", "google", lookup),
    "Soy de la familia Silversword.");
});
