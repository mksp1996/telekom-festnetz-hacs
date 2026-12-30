/** Optional Telekom Festnetz dashboard card; no entities or HA address are sent. */
const TYPE = "telekom-availability-card";
const EDITOR_TYPE = "telekom-availability-card-editor";
const MAP_URL = "https://t-map.telekom.de/tmap2/coverage_checker/?initLayerGroup=fixedline&initLayerIds=glasfaser%2Ccopper&lang=de";
const DEFAULT_TITLE = "Telekom Verfügbarkeit";
const DEFAULT_HEIGHT = 520;

function normalize(config = {}) {
  const title = config.title ?? DEFAULT_TITLE;
  const height = config.height ?? DEFAULT_HEIGHT;
  if (typeof title !== "string") throw new Error("Titel muss Text sein.");
  if (!Number.isInteger(height) || height < 280 || height > 1200) {
    throw new Error("Höhe muss zwischen 280 und 1200 Pixeln liegen.");
  }
  return { title, height };
}

class TelekomAvailabilityCard extends HTMLElement {
  static getStubConfig() {
    return { title: DEFAULT_TITLE, height: DEFAULT_HEIGHT };
  }

  static getConfigElement() {
    return document.createElement(EDITOR_TYPE);
  }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
  }

  setConfig(config) {
    this._config = normalize(config);
    if (!this._frame) this._create();
    this._heading.textContent = this._config.title;
    this._frame.title = this._config.title || DEFAULT_TITLE;
    this._frame.style.height = `${this._config.height}px`;
  }

  _create() {
    // All markup is static; user-supplied title is assigned only as text.
    this.shadowRoot.innerHTML = `
      <style>
        :host { display: block; min-width: 0; }
        ha-card { overflow: hidden; }
        header { padding: 14px 16px; display: flex; align-items: center;
          justify-content: space-between; gap: 12px; }
        h2 { font-size: 16px; font-weight: 500; margin: 0; min-width: 0;
          overflow-wrap: anywhere; }
        a { color: var(--primary-color); font-size: 12px; text-decoration: none;
          flex-shrink: 0; }
        a:hover { text-decoration: underline; }
        iframe { width: 100%; display: block; border: 0; background: #e7eef1; }
      </style>
      <ha-card>
        <header><h2></h2><a target="_blank" rel="noopener noreferrer">Karte öffnen ↗</a></header>
        <iframe loading="lazy"
          sandbox="allow-scripts allow-same-origin allow-forms allow-popups allow-modals allow-downloads"
          referrerpolicy="no-referrer" allow="fullscreen"></iframe>
      </ha-card>`;
    this._heading = this.shadowRoot.querySelector("h2");
    this._frame = this.shadowRoot.querySelector("iframe");
    this.shadowRoot.querySelector("a").href = MAP_URL;
    this._frame.src = MAP_URL;
  }

  getCardSize() {
    return Math.ceil(((this._config?.height ?? DEFAULT_HEIGHT) + 52) / 50);
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: Math.ceil(((this._config?.height ?? DEFAULT_HEIGHT) + 52) / 64) };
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
      <label>Kartenhöhe (px)<input name="height" type="number" min="280" max="1200" step="1" required></label>`;
    this._title = this.shadowRoot.querySelector('[name="title"]');
    this._height = this.shadowRoot.querySelector('[name="height"]');
    for (const input of [this._title, this._height]) {
      input.addEventListener("change", () => this._changed());
    }
  }

  setConfig(config) {
    this._config = { ...config };
    const { title, height } = normalize(config);
    this._title.value = title;
    this._height.value = String(height);
  }

  _changed() {
    if (!this._height.checkValidity()) return;
    this._config = { ...this._config, title: this._title.value, height: Number(this._height.value) };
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
