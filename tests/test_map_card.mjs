import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";

const source = readFileSync(new URL("../custom_components/telekom_festnetz/www/availability-card.js", import.meta.url), "utf8");

function loadCard() {
  const elements = new Map();
  class Element {
    constructor() { this.style = {}; this.listeners = {}; this.checked = true; }
    attachShadow() {
      const nodes = new Map();
      this.shadowRoot = {
        querySelectorAll() { return []; },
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
    setTimeout, clearTimeout,
    document: { createElement: key => new (elements.get(key))() },
    ResizeObserver: class { observe() {} disconnect() {} },
    CustomEvent: class { constructor(type, options) { Object.assign(this, { type }, options); } },
  };
  vm.runInNewContext(source + "\nthis.testCoordinates = coordinateQuery; this.testQueue = CoverageQueue;", context);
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
  assert.equal(card._mapNode.style.height, "520px");
  assert.ok(!card.shadowRoot.innerHTML.includes("<iframe"));
  assert.ok(card.shadowRoot.innerHTML.includes("Glasfaser"));
  assert.ok(card.shadowRoot.innerHTML.includes("Ausbau geplant"));
  assert.equal(card.getGridOptions().columns, 12);
});

test("configuration changes preserve map and safely set title as text", () => {
  const { elements } = loadCard();
  const card = new (elements.get("telekom-availability-card"))();
  card.setConfig({});
  const map = card._mapNode;
  card.setConfig({ title: "<example>", height: 720 });
  assert.equal(card._mapNode, map);
  assert.equal(card._heading.textContent, "<example>");
  assert.equal(map.style.height, "720px");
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

test("coordinate parsing rejects out-of-range points", () => {
  const { context } = loadCard();
  const point = context.testCoordinates("50.70804, 7.12817");
  assert.equal(point.lat, 50.70804);
  assert.equal(point.lon, 7.12817);
  assert.equal(context.testCoordinates("91, 20"), null);
});

test("native map initialization and toggles manage actual WMS layer", async () => {
  const { context, elements } = loadCard();
  const map = {
    layers: new Set(), attributionControl: { setPrefix() {} }, fitBounds() {},
    hasLayer(layer) { return this.layers.has(layer); },
    remove() { this.removed = true; },
  };
  function tile(url, options) {
    return { url, options, handlers: {}, redrawCount:0,
      on(event, handler) { this.handlers[event] = handler; },
      emit(event, tile) { this.handlers[event]?.({tile}); },
      addTo(map) { this.map = map; map.layers.add(this); return this; },
      remove() { this.map?.layers.delete(this); },
      redraw() { this.redrawCount++; }
    };
  }
  tile.wms = tile;
  let mapOptions;
  context.mockL = { map: (_node, options) => { mapOptions = options; return map; }, tileLayer: tile };
  vm.runInNewContext("leafletPromise = Promise.resolve(mockL)", context);
  const card = new (elements.get("telekom-availability-card"))();
  card.setConfig({});
  card.isConnected = true;
  await card._start();
  assert.equal(card._map, map);
  assert.equal(mapOptions.scrollWheelZoom, true);
  assert.equal(mapOptions.minZoom, 4);
  assert.equal(mapOptions.maxZoom, 18);
  const {dsl, fiber} = card._coverage;
  assert.equal(dsl.url, "https://t-map.telekom.de/tmap2/geoserver/public/tmap/public/wms");
  assert.equal(fiber.options.transparent, true);
  assert.equal(fiber.options.tileSize, 512);
  assert.equal(dsl.options.layers, "public:coverage_fixedline_dsl");
  assert.equal(fiber.options.layers, "public:coverage_fixedline_fiber");
  assert.ok(fiber.options.zIndex > dsl.options.zIndex);
  assert.equal(map.layers.size, 3);

  // DSL fails; the working fiber layer remains visible.
  const failedTile = {};
  fiber.emit("tileload", {});
  dsl.emit("tileerror", failedTile);
  assert.ok(card._networkMessage.textContent.includes("DSL: nicht erreichbar"));
  assert.ok(!card._networkMessage.textContent.includes("Glasfaser:"));
  assert.equal(map.layers.has(fiber), true);
  assert.equal(card._retry.hidden, false);
  card._retryCoverage();
  assert.equal(dsl.redrawCount, 1);
  assert.equal(fiber.redrawCount, 0);
  card._retryCoverage(); // rate limited
  assert.equal(dsl.redrawCount, 1);
  dsl.emit("tileload", failedTile);
  assert.equal(card._network.hidden, true);

  const otherTile = {};
  dsl.emit("tileerror", otherTile);
  assert.ok(card._networkMessage.textContent.includes("teilweise nicht erreichbar"));
  dsl.emit("tileunload", otherTile);
  assert.equal(card._network.hidden, true);
  dsl.emit("tileerror", {});
  fiber.emit("tileerror", {});
  card._dsl.checked = false;
  card._updateCoverage();
  assert.equal(map.layers.size, 2);
  assert.ok(!card._networkMessage.textContent.includes("DSL:"));
  assert.ok(card._networkMessage.textContent.includes("Glasfaser:"));
  card._fiber.checked = false;
  card._updateCoverage();
  assert.equal(map.layers.size, 1);
  assert.equal(card._network.hidden, true);
  card.disconnectedCallback();
  assert.equal(map.removed, true);
});

test("configured address centering is opt-in and uses the selected sensor", async () => {
  const {elements} = loadCard();
  const card = new (elements.get("telekom-availability-card"))();
  card.setConfig({entity:"sensor.site_anschlusstechnik"});
  card._map = {};
  card.isConnected = true;
  let called, shown;
  card._hass = {callWS:async req => {called=req;return {lat:50,lon:7,label:"Anschluss"};}};
  card._showLocation = result => {shown=result;};
  await card._autoCenter();
  assert.equal(called.type,"telekom_festnetz/map_location");
  assert.equal(called.entity_id,"sensor.site_anschlusstechnik");
  assert.equal(shown.lat,50);
  called = null;
  await card._autoCenter();
  assert.equal(called,null);
});

test("coverage queue serializes requests, cancels and backs off on errors", () => {
  const {context} = loadCard();
  let time = 100000;
  const timers = new Map();
  let serial = 0;
  context.Date = {now: () => time};
  context.setTimeout = (fn, delay) => {const id = ++serial; timers.set(id, {fn, at:time+delay}); return id;};
  context.clearTimeout = id => timers.delete(id);
  const tick = (ms = 0) => {
    time += ms;
    while (true) {
      const due = [...timers].find(([, v]) => v.at <= time);
      if (!due) return;
      timers.delete(due[0]);
      due[1].fn();
    }
  };
  const queue = new context.testQueue();
  const a={}, b={}, cancelled={}, c={}, d={};
  const results=[];
  const done=(err, tile)=>results.push({err,tile});
  queue.enqueue(a,"a",done);
  queue.enqueue(b,"b",done);
  queue.enqueue(cancelled,"cancelled",done);
  queue.cancel(cancelled);
  tick();
  assert.equal(a.src,"a");
  assert.equal(b.src,undefined);
  a.onload();
  tick(499);
  assert.equal(b.src,undefined);
  tick(1);
  assert.equal(b.src,"b");
  queue.enqueue(c,"c",done);
  b.onerror();
  tick(500);
  assert.equal(c.src,undefined);
  assert.equal(cancelled.src,undefined);
  assert.equal(results.length,3);
  assert.equal(results[0].err,null);
  assert.ok(results[1].err && results[2].err);
  assert.equal(queue.blockedUntil, time+29500);
  tick(29500);
  queue.enqueue(d,"d",done);
  tick();
  assert.equal(d.src,"d");
  queue.dispose();
  assert.equal(timers.size,0);
});
