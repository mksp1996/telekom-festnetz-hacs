/** Native Leaflet coverage map, using the public Telekom WMS data (no iframe). */
const TYPE = "telekom-availability-card";
const EDITOR_TYPE = "telekom-availability-card-editor";
const ASSETS = "/telekom-festnetz/vendor";
const WMS_URL = "https://t-map.telekom.de/tmap2/geoserver/public/tmap/public/wms";
const BASE_URL = "https://t-map.telekom.de/mapproxy/wmts/osm/webmercator/{z}/{x}/{y}.png";
const FIBER = "public:coverage_fixedline_fiber";
const DSL = "public:coverage_fixedline_dsl";
const GERMANY = [[47.2, 5.8], [55.2, 15.2]];
const DEFAULT_TITLE = "Telekom Verfügbarkeit";
const DEFAULT_HEIGHT = 520;

function normalize(config = {}) {
  const title = config.title ?? DEFAULT_TITLE;
  const height = config.height ?? DEFAULT_HEIGHT;
  if (typeof title !== "string") throw new Error("Titel muss Text sein.");
  if (!Number.isInteger(height) || height < 280 || height > 1200) {
    throw new Error("Höhe muss zwischen 280 und 1200 Pixeln liegen.");
  }
  const entity = config.entity ?? "";
  if (typeof entity !== "string" || (entity && !entity.startsWith("sensor."))) throw new Error("Bitte Anschlusstechnik-Sensor auswählen.");
  return { title, height, entity };
}

function coordinateQuery(query) {
  const match = /^(-?\d+(?:\.\d+)?)\s*[,;]\s*(-?\d+(?:\.\d+)?)$/.exec(query);
  if (!match) return null;
  const lat = Number(match[1]), lon = Number(match[2]);
  return Math.abs(lat) <= 90 && Math.abs(lon) <= 180 ? { lat, lon, label: query } : null;
}

// The WMS service can reject bursts of parallel GetMap requests.
const REQUEST_GAP = 500;
const ERROR_PAUSE = 30000;
const TILE_TIMEOUT = 20000;

class CoverageQueue {
  constructor() {
    this.pending = [];
    this.active = null;
    this.blockedUntil = 0;
    this.nextStart = 0;
  }
  enqueue(tile, url, done) {
    this.pending.push({tile, url, done});
    this._schedule();
  }
  _schedule() {
    if (this.active || this.timer || !this.pending.length) return;
    this.timer = setTimeout(() => {
      this.timer = null;
      this._start();
    }, Math.max(0, this.nextStart - Date.now()));
  }
  _start() {
    if (Date.now() < this.blockedUntil) {
      // Fail pending tiles locally instead of continuing to bombard the provider.
      const pending = this.pending.splice(0);
      for (const job of pending) job.done(new Error("WMS cooldown"), job.tile);
      return;
    }
    const job = this.pending.shift();
    if (!job) return;
    this.active = job;
    const finish = error => {
      if (this.active !== job) return;
      clearTimeout(job.timeout);
      job.tile.onload = job.tile.onerror = null;
      this.active = null;
      this.nextStart = Date.now() + REQUEST_GAP;
      if (error) this.blockedUntil = Date.now() + ERROR_PAUSE;
      job.done(error, job.tile);
      this._schedule();
    };
    job.tile.onload = () => finish(null);
    job.tile.onerror = () => finish(new Error("WMS tile unavailable"));
    job.timeout = setTimeout(() => {
      finish(new Error("WMS tile timeout"));
      job.tile.removeAttribute("src");
    }, TILE_TIMEOUT);
    job.tile.src = job.url;
  }
  cancel(tile) {
    this.pending = this.pending.filter(job => job.tile !== tile);
    if (this.active?.tile === tile) {
      clearTimeout(this.active.timeout);
      tile.onload = tile.onerror = null;
      this.active = null;
      this.nextStart = Date.now() + REQUEST_GAP;
      this._schedule();
    }
  }
  dispose() {
    clearTimeout(this.timer);
    this.timer = null;
    this.pending = [];
    if (this.active) {
      clearTimeout(this.active.timeout);
      this.active.tile.onload = this.active.tile.onerror = null;
      this.active = null;
    }
  }
}

let leafletPromise;
function loadLeaflet() {
  // ES module is shipped locally; it does not overwrite window.L.
  return leafletPromise ||= import(`${ASSETS}/leaflet.js?v=1.9.4`).catch(error => {
    leafletPromise = undefined;
    throw error;
  });
}

class TelekomAvailabilityCard extends HTMLElement {
  static getStubConfig() { return { title: DEFAULT_TITLE, height: DEFAULT_HEIGHT }; }
  static getConfigElement() { return document.createElement(EDITOR_TYPE); }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._searchVersion = 0;
  }

  set hass(hass) { this._hass = hass; this._autoCenter(); }

  setConfig(config) {
    const previous = this._config?.entity;
    this._config = normalize(config);
    if (previous !== this._config.entity) { this._centered = false; this._searchVersion++; }
    if (!this._mapNode) this._create();
    this._heading.textContent = this._config.title;
    this._mapNode.style.height = `${this._config.height}px`;
    if (this.isConnected) { this._start(); this._autoCenter(); }
  }

  connectedCallback() { if (this._mapNode) this._start(); }

  disconnectedCallback() {
    this._generation = (this._generation || 0) + 1;
    this._searchVersion++;
    this._resize?.disconnect();
    this._queue?.dispose();
    this._map?.remove();
    this._queue = null;
    this._map = this._coverage = this._marker = null;
    this._layerStatus = null;
    this._starting = false;
    this._centered = false;
  }

  _create() {
    this.shadowRoot.innerHTML = `
      <link rel="stylesheet" href="${ASSETS}/leaflet.css?v=1.9.4">
      <style>
        :host { display:block; min-width:0; color:var(--primary-text-color); }
        ha-card { overflow:hidden; }
        .toolbar { display:flex; flex-wrap:wrap; gap:8px; align-items:center; padding:10px 12px; }
        h2 { font-size:15px; font-weight:600; margin:0; flex:1 1 180px; }
        form { display:flex; flex:1 1 210px; min-width:0; gap:4px; }
        input[type=search] { flex:1; min-width:0; color:inherit; font:inherit; font-size:13px;
          border:1px solid var(--divider-color); border-radius:7px; background:var(--card-background-color); padding:7px 8px; }
        button { border:1px solid var(--divider-color); border-radius:7px; padding:6px 9px;
          color:inherit; background:var(--card-background-color); cursor:pointer; font:inherit; font-size:12px; }
        button:hover { color:var(--primary-color); }
        .layers { display:flex; align-items:center; gap:8px; padding:0 12px 9px; flex-wrap:wrap; }
        .layers label { display:flex; gap:4px; align-items:center; font-size:12px; padding:4px 8px;
          border:1px solid var(--divider-color); border-radius:6px; cursor:pointer; }
        input[type=checkbox] { accent-color:var(--primary-color); margin:0; }
        .map-wrap { position:relative; isolation:isolate; }
        .map { width:100%; background:#dbe8eb; }
        .legend { display:flex; flex-wrap:wrap; gap:7px 13px; padding:9px 12px; font-size:11px; }
        .legend span { display:inline-flex; align-items:center; gap:5px; }
        i { width:15px; height:12px; display:inline-block; border:1px solid #625960; border-radius:2px; }
        .f2 { background:repeating-linear-gradient(45deg,transparent 0 4px,#533944 4px 5px),
          repeating-linear-gradient(-45deg,#9f6682 0 4px,#533944 4px 5px); }
        .f1 { background:repeating-linear-gradient(45deg,#b08d8c 0 5px,#584344 5px 6px); }
        .plan { background:radial-gradient(#25314e 1px,transparent 1.5px) 0 0/5px 5px,#8293c7; }
        .d250 { background:repeating-linear-gradient(0deg,#c56696 0 5px,#673749 5px 6px); }
        .d100 { background:repeating-linear-gradient(90deg,#ed66ab 0 5px,#723451 5px 6px); }
        .d16 { background:#ff84c3; }
        .results { display:grid; gap:4px; padding:0 12px 8px; }
        .results[hidden], .message[hidden], [hidden] { display:none !important; }
        .results button { text-align:left; }
        .network-status { display:flex; flex-wrap:wrap; align-items:center; gap:8px; padding:0 12px 8px; font-size:12px; color:var(--secondary-text-color); }
        .network-status a { color:var(--primary-color); }
        .message { color:var(--secondary-text-color); font-size:12px; padding:0 12px 8px; }
        .leaflet-container a { color:#176594; }
        .leaflet-control-attribution { font-size:10px; }
      </style>
      <ha-card>
        <div class="toolbar">
          <h2></h2>
          <form><input type="search" aria-label="Adresse oder Koordinate" placeholder="Adresse oder Koordinate" maxlength="160" required>
            <button type="submit">Suchen</button></form>
          <button type="button" class="home" hidden title="Gespeicherten Anschluss anzeigen">Anschluss</button>
          <button type="button" class="reset" title="Deutschland anzeigen">Deutschland</button>
        </div>
        <div class="layers">
          <label><input class="fiber" type="checkbox" checked> Glasfaser</label>
          <label><input class="dsl" type="checkbox" checked> DSL</label>
        </div>
        <div class="results" hidden></div>
        <div class="message" role="status" hidden></div>
        <div class="network-status" hidden>
          <span class="network-message" role="status"></span>
          <button type="button" class="retry">Netzdaten neu laden</button>
          <a href="https://t-map.telekom.de/tmap2/coverage_checker/" target="_blank" rel="noopener noreferrer">Telekom-Karte prüfen</a>
        </div>
        <div class="map-wrap"><div class="map" aria-label="Interaktive Festnetz-Verfügbarkeitskarte"></div></div>
        <div class="legend" aria-label="Legende">
          <span data-layer="fiber"><i class="f2"></i> 2.000 Mbit/s</span>
          <span data-layer="fiber"><i class="f1"></i> 1.000 Mbit/s</span>
          <span data-layer="fiber"><i class="plan"></i> Ausbau geplant</span>
          <span data-layer="dsl"><i class="d250"></i> VDSL 250</span>
          <span data-layer="dsl"><i class="d100"></i> VDSL 100</span>
          <span data-layer="dsl"><i class="d16"></i> DSL 16</span>
        </div>
      </ha-card>`;
    const q = selector => this.shadowRoot.querySelector(selector);
    this._heading = q("h2");
    this._mapNode = q(".map");
    this._fiber = q(".fiber");
    this._dsl = q(".dsl");
    this._message = q(".message");
    this._network = q(".network-status");
    this._networkMessage = q(".network-message");
    this._retry = q(".retry");
    this._retry.addEventListener("click", () => this._retryCoverage());
    this._results = q(".results");
    this._query = q("input[type=search]");
    q("form").addEventListener("submit", event => { event.preventDefault(); this._search(); });
    this._home = q(".home");
    this._home.addEventListener("click", () => { this._centered = false; this._autoCenter(); });
    q(".reset").addEventListener("click", () => {
      this._searchVersion++;
      this._centered = true;
      this._clearResults();
      this._setMessage("");
      if (this._marker) { this._marker.remove(); this._marker = null; }
      this._fitGermany();
    });
    this._fiber.addEventListener("change", () => this._updateCoverage());
    this._dsl.addEventListener("change", () => this._updateCoverage());
  }

  async _start() {
    if (this._map || this._starting || !this.isConnected) return;
    this._starting = true;
    const generation = this._generation = (this._generation || 0) + 1;
    try {
      const L = await loadLeaflet();
      if (!this.isConnected || generation !== this._generation) return;
      this._L = L;
      this._map = L.map(this._mapNode, { minZoom: 4, maxZoom: 18, scrollWheelZoom: true });
      this._map.attributionControl.setPrefix("Leaflet");
      this._fitGermany();
      this._layerStatus = new Map();
      this._queue = new CoverageQueue();
      const base = L.tileLayer(BASE_URL, {
        maxZoom: 18, noWrap: true, updateWhenIdle: true,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>',
      });
      this._observeLayer(base, "Grundkarte");
      base.addTo(this._map);
      // Independent WMS requests: an error for one technology must not
      // suppress the other technology's coverage.
      const options = {
        version: "1.1.1", format: "image/png", transparent: true,
        uppercase: true, opacity: 0.6, maxZoom: 18, noWrap: true,
        updateWhenIdle: true, tileSize: 512, keepBuffer: 0,
        attribution: 'Netzdaten: <a href="https://t-map.telekom.de/tmap2/coverage_checker/" target="_blank" rel="noopener">Telekom</a>',
      };
      this._coverage = {
        dsl: L.tileLayer.wms(WMS_URL, { ...options, layers: DSL, zIndex: 2 }),
        fiber: L.tileLayer.wms(WMS_URL, { ...options, layers: FIBER, zIndex: 3 }),
      };
      for (const layer of Object.values(this._coverage)) {
        // Queue large WMS tiles across both layers; keep Leaflet's normal
        // geographic URL generation and tile completion callbacks.
        layer.createTile = (coords, done) => {
          const tile = document.createElement("img");
          tile.alt = "";
          this._queue.enqueue(tile, layer.getTileUrl(coords), done);
          return tile;
        };
        layer.on("tileabort", ({tile}) => this._queue?.cancel(tile));
        layer.on("tileunload", ({tile}) => this._queue?.cancel(tile));
      }
      this._observeLayer(this._coverage.dsl, "DSL");
      this._observeLayer(this._coverage.fiber, "Glasfaser");
      this._updateCoverage();
      this._resize = new ResizeObserver(() => this._map?.invalidateSize({ pan: false }));
      this._resize.observe(this._mapNode);
      this._setMessage("");
      this._autoCenter();
    } catch (error) {
      if (generation === this._generation) this._setMessage("Karte konnte nicht geladen werden. Browser neu laden.");
    } finally {
      if (generation === this._generation) this._starting = false;
    }
  }

  async _autoCenter() {
    const entity = this._config?.entity;
    if (this._home) this._home.hidden = !entity;
    if (!entity || !this._map || !this._hass || this._centered) return;
    this._centered = true;
    const version = ++this._searchVersion;
    try {
      const result = await this._hass.callWS({type:"telekom_festnetz/map_location", entity_id:entity});
      if (version !== this._searchVersion || !this.isConnected) return;
      if (typeof result.lat === "number" && typeof result.lon === "number") this._showLocation(result);
    } catch (error) {
      if (version === this._searchVersion) this._setMessage("Gespeicherte Adresse nicht verfügbar (Administrator und exakte Koordinaten erforderlich).");
    }
  }

  _observeLayer(layer, label) {
    const status = { label, failed: new Set(), loaded: new Set(), loading: false };
    this._layerStatus.set(layer, status);
    const render = () => this._renderLayerStatus();
    layer.on("loading", () => { status.loading = true; render(); });
    layer.on("tileerror", ({ tile }) => {
      status.failed.add(tile);
      status.loaded.delete(tile);
      render();
    });
    layer.on("tileload", ({ tile }) => {
      status.failed.delete(tile);
      status.loaded.add(tile);
      render();
    });
    layer.on("tileunload", ({ tile }) => {
      status.failed.delete(tile);
      status.loaded.delete(tile);
      render();
    });
    layer.on("load", () => { status.loading = false; render(); });
  }

  _renderLayerStatus() {
    if (!this._map || !this._layerStatus) return;
    const active = [...this._layerStatus].filter(([layer]) => this._map.hasLayer(layer));
    const failed = active.filter(([, status]) => status.failed.size);
    const loading = active.filter(([, status]) => status.loading);
    const details = failed.map(([, status]) =>
      `${status.label}: ${status.loaded.size ? "teilweise nicht erreichbar" : "nicht erreichbar"}`);
    if (loading.length) details.push(`${loading.map(([, status]) => status.label).join(", ")}: wird geladen …`);
    this._network.hidden = !details.length;
    this._networkMessage.textContent = details.length
      ? details.join(" · ") + (failed.length ? ". Fehlende Flächen sind keine Aussage zur Verfügbarkeit." : "")
      : "";
    this._retry.hidden = !failed.length;
    this._retry.disabled = failed.some(([, status]) => status.loading);
  }

  _retryCoverage() {
    if (!this._map || !this._layerStatus) return;
    // Manual retries only, throttled to avoid flooding an unavailable service.
    const now = Date.now();
    if (now < (this._queue?.blockedUntil || 0) || (this._lastRetry && now - this._lastRetry < ERROR_PAUSE)) {
      this._renderLayerStatus();
      this._networkMessage.textContent += " Bitte mindestens 30 Sekunden zwischen Wiederholungen warten.";
      return;
    }
    const failed = [...this._layerStatus].filter(([layer, status]) =>
      this._map.hasLayer(layer) && status.failed.size && !status.loading);
    if (!failed.length) return;
    this._lastRetry = now;
    for (const [layer] of failed) layer.redraw();
    this._renderLayerStatus();
  }

  _fitGermany() {
    this._map?.fitBounds(GERMANY, { padding: [12, 12], animate: false });
  }

  _updateCoverage() {
    for (const [name, input] of [["fiber", this._fiber], ["dsl", this._dsl]]) {
      for (const item of this.shadowRoot.querySelectorAll(`[data-layer="${name}"]`)) item.hidden = !input.checked;
    }
    if (!this._map || !this._coverage) return;
    for (const [name, input] of [["fiber", this._fiber], ["dsl", this._dsl]]) {
      const layer = this._coverage[name];
      const status = this._layerStatus.get(layer);
      if (input.checked && !this._map.hasLayer(layer)) {
        layer.addTo(this._map);
      } else if (!input.checked && this._map.hasLayer(layer)) {
        layer.remove();
        status.failed.clear();
        status.loaded.clear();
        status.loading = false;
      }
    }
    this._renderLayerStatus();
  }

  _setMessage(text) {
    this._message.textContent = text;
    this._message.hidden = !text;
  }

  _clearResults() {
    this._results.replaceChildren();
    this._results.hidden = true;
  }

  async _search() {
    this._centered = true;
    const query = this._query.value.trim();
    const version = ++this._searchVersion;
    this._clearResults();
    this._setMessage("");
    if (!this._map) { this._setMessage("Karte wird noch geladen."); return; }
    const coords = coordinateQuery(query);
    if (coords) { this._showLocation(coords); return; }
    if (query.length < 3) { this._setMessage("Bitte mindestens drei Zeichen eingeben."); return; }
    this._setMessage("Suche läuft …");
    try {
      const results = await this._hass.callWS({ type: "telekom_festnetz/map_search", query });
      if (version !== this._searchVersion || !this.isConnected) return;
      this._setMessage("");
      if (!results.length) { this._setMessage("Keine passende Adresse gefunden."); return; }
      if (results.length === 1) { this._showLocation(results[0]); return; }
      for (const result of results) {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = result.label;
        button.addEventListener("click", () => this._showLocation(result));
        this._results.append(button);
      }
      this._results.hidden = false;
    } catch (error) {
      if (version === this._searchVersion) this._setMessage("Adresssuche derzeit nicht verfügbar.");
    }
  }

  _showLocation(result) {
    this._clearResults();
    this._setMessage("");
    this._marker?.remove();
    this._map.setView([result.lat, result.lon], 16);
    this._marker = this._L.circleMarker([result.lat, result.lon], {
      radius: 8, color: "#fff", weight: 3, fillColor: "#176594", fillOpacity: 1,
    }).addTo(this._map);
    const label = document.createElement("span");
    label.textContent = result.label;
    this._marker.bindTooltip(label).openTooltip();
  }

  getCardSize() { return Math.ceil(((this._config?.height ?? DEFAULT_HEIGHT) + 112) / 50); }
  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: Math.ceil(((this._config?.height ?? DEFAULT_HEIGHT) + 112) / 64) };
  }
}
class TelekomAvailabilityCardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.shadowRoot.innerHTML = `
      <style>
        :host { display: block; padding: 8px 0; }
        label { display: grid; gap: 6px; margin-bottom: 16px; color: var(--primary-text-color); }
        input { width: 100%; box-sizing: border-box; padding: 10px 12px;
          color: var(--primary-text-color); background: var(--card-background-color);
          border: 1px solid var(--divider-color); border-radius: 6px; font: inherit; }
      </style>
      <label>Titel<input name="title" type="text"></label>
      <label>Kartenhöhe (px)<input name="height" type="number" min="280" max="1200" step="1" required></label>
      <label>Automatisch zentrieren (optional, nur Administrator)<input name="entity" placeholder="sensor.telekom_festnetz_anschlusstechnik"></label>`;
    this._title = this.shadowRoot.querySelector('[name="title"]');
    this._height = this.shadowRoot.querySelector('[name="height"]');
    this._entity = this.shadowRoot.querySelector('[name="entity"]');
    for (const input of [this._title, this._height, this._entity]) {
      input.addEventListener("change", () => this._changed());
    }
  }

  setConfig(config) {
    this._config = { ...config };
    const { title, height, entity } = normalize(config);
    this._entity.value = entity;
    this._title.value = title;
    this._height.value = String(height);
  }

  _changed() {
    if (!this._height.checkValidity()) return;
    this._config = { ...this._config, title: this._title.value, height: Number(this._height.value), entity: this._entity.value.trim() };
    this.dispatchEvent(new CustomEvent("config-changed", {
      detail: { config: this._config }, bubbles: true, composed: true,
    }));
  }
}

if (!customElements.get(TYPE)) customElements.define(TYPE, TelekomAvailabilityCard);
if (!customElements.get(EDITOR_TYPE)) customElements.define(EDITOR_TYPE, TelekomAvailabilityCardEditor);

window.customCards = window.customCards || [];
if (!window.customCards.some(card => card.type === TYPE)) {
  window.customCards.push({
    type: TYPE,
    name: "Telekom Verfügbarkeit",
    description: "Interaktive Telekom-Netzkarte für Glasfaser und DSL.",
    preview: false,
    documentationURL: "https://github.com/mksp1996/telekom-festnetz-hacs",
  });
}
