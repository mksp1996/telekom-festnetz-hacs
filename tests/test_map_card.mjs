import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";

const source = readFileSync(new URL("../custom_components/telekom_festnetz/www/availability-card.js", import.meta.url), "utf8");

function loadCard() {
  const elements = new Map();
  class Element {
    constructor() { this.style = {}; this.listeners = {}; }
    attachShadow() {
      const nodes = new Map();
      this.shadowRoot = {
        querySelector(selector) {
          if (!nodes.has(selector)) nodes.set(selector, new Element());
          return nodes.get(selector);
        },
      };
    }
    addEventListener(name, callback) { this.listeners[name] = callback; }
    dispatchEvent(event) { this.event = event; }
    checkValidity() { return Number(this.value) >= 280 && Number(this.value) <= 1200; }
  }
  const context = {
    HTMLElement: Element,
    customElements: { get: key => elements.get(key), define: (key, value) => elements.set(key, value) },
    window: {},
    document: { createElement: key => new (elements.get(key))() },
    CustomEvent: class { constructor(type, options) { Object.assign(this, { type }, options); } },
  };
  vm.runInNewContext(source, context);
  return { context, elements };
}

test("card picker registers a single optional card with working defaults", () => {
  const { context, elements } = loadCard();
  assert.equal(context.window.customCards.length, 1);
  assert.equal(context.window.customCards[0].type, "telekom-availability-card");
  assert.equal(context.window.customCards[0].preview, false);
  const Card = elements.get("telekom-availability-card");
  const card = new Card();
  card.setConfig(Card.getStubConfig());
  assert.equal(card._heading.textContent, "Telekom Verfügbarkeit");
  assert.equal(card._frame.style.height, "520px");
  const url = new URL(card._frame.src);
  assert.equal(url.origin, "https://t-map.telekom.de");
  assert.deepEqual(Object.fromEntries(url.searchParams), {
    initLayerGroup: "fixedline", initLayerIds: "glasfaser,copper", lang: "de",
  });
  assert.equal(card.shadowRoot.querySelector("a").href, card._frame.src);
  assert.equal(card.getGridOptions().columns, 12);
});

test("configuration changes preserve iframe and safely set title as text", () => {
  const { elements } = loadCard();
  const card = new (elements.get("telekom-availability-card"))();
  card.setConfig({});
  const frame = card._frame;
  card.setConfig({ title: "<example>", height: 720 });
  assert.equal(card._frame, frame);
  assert.equal(card._heading.textContent, "<example>");
  assert.equal(frame.style.height, "720px");
  assert.throws(() => card.setConfig({ height: 0 }), /280/);
});

test("visual editor emits config changes with type retained", () => {
  const { elements } = loadCard();
  const Card = elements.get("telekom-availability-card");
  const editor = Card.getConfigElement();
  editor.setConfig({ type: "custom:telekom-availability-card" });
  assert.equal(editor._height.value, "520");
  editor._title.value = "Glasfaser";
  editor._height.value = "600";
  editor._height.listeners.change();
  assert.equal(editor.event.type, "config-changed");
  assert.equal(editor.event.detail.config.type, "custom:telekom-availability-card");
  assert.equal(editor.event.detail.config.title, "Glasfaser");
  assert.equal(editor.event.detail.config.height, 600);
});
