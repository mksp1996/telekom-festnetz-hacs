/** Optional connection summary. No network requests or dashboard changes. */
const TYPE = "telekom-status-card";
const EDITOR = TYPE + "-editor";
const status = {
  available_reported: "Laut Telekom verfügbar",
  offer_reported: "Angebot gemeldet",
  pre_marketing: "Vorvermarktung",
  planned: "Ausbau geplant",
  no_offer: "Kein Angebot gemeldet",
  unknown: "Unbekannt",
};
const technologies = {fiber:"Glasfaser", regio:"Regio (Partnernetz)", fixed_line:"DSL / Festnetz", none:"Kein Angebot", unknown:"Unbekannt"};
const rollout = {planning:"Planung", not_planned:"Nicht geplant", vvm_ongoing:"Vorvermarktung", homes_passed:"Glasfaser in der Straße", homes_passed_plus:"An Grundstücksgrenze", prepared:"Haus vorbereitet", ready:"Gebäude erschlossen", connected:"Angeschlossen"};
const format = new Intl.NumberFormat("de-DE", {maximumFractionDigits:3});
function rate(value) {
  return typeof value === "number" && Number.isFinite(value) && value >= 0 ? format.format(value) : "–";
}
function daysRemaining(end, today = new Date()) {
  if (typeof end !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(end)) return null;
  const target = new Date(end + "T00:00:00Z");
  if (!Number.isFinite(target.getTime()) || target.toISOString().slice(0,10) !== end) return null;
  return Math.round((target.getTime() - Date.UTC(today.getFullYear(),today.getMonth(),today.getDate())) / 86400000);
}
function options(hass) {
  return Object.values(hass?.states || {}).filter(s => s.entity_id.startsWith("sensor.") &&
    Object.hasOwn(s.attributes || {}, "regio_offered")).map(s => [s.entity_id,s.attributes.friendly_name || s.entity_id]);
}
function selectedTariffs(state, showAll = false) {
  const tariffs = Array.isArray(state?.attributes?.tariffs) ? state.attributes.tariffs : [];
  return tariffs.filter(t => t && typeof t.name === "string" && (showAll || t.technology === state.state));
}
function node(tag, value, cls) {
  const el = document.createElement(tag);
  if (value !== undefined) el.textContent = value;
  if (cls) el.className = cls;
  return el;
}
class TelekomStatusCard extends HTMLElement {
  static getStubConfig(hass) { return {entity:options(hass)[0]?.[0] || "", title:"Telekom Anschluss", show_all_tariffs:false}; }
  static getConfigElement() { return document.createElement(EDITOR); }
  constructor() {
    super();
    this.attachShadow({mode:"open"});
    this.shadowRoot.innerHTML = `<style>
      :host{display:block;color:var(--primary-text-color)}
      ha-card{padding:18px;box-sizing:border-box}
      h2{margin:0 0 4px;font-size:1.15rem;font-weight:600}
      .muted{color:var(--secondary-text-color);font-size:.85rem}
      .badge{margin-top:12px;display:inline-block;padding:6px 10px;border-radius:8px;background:var(--secondary-background-color);font-weight:500}
      .rates{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:18px 0}
      .rate{font-weight:600;font-size:clamp(1.35rem,4vw,2rem);font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
      .row{display:flex;justify-content:space-between;align-items:baseline;gap:12px;padding:8px 0;border-top:1px solid var(--divider-color)}
      .row span:last-child{text-align:right;overflow-wrap:anywhere}
      details{margin-top:15px} summary{cursor:pointer;font-weight:600;padding:8px 0}
      .tariff{padding:10px 0;border-top:1px solid var(--divider-color)}
      .tariff strong{overflow-wrap:anywhere} .tariff div{margin-top:4px}
      .warning{margin-top:12px;color:var(--secondary-text-color);font-size:.8rem}
    </style><ha-card></ha-card>`;
    this._card = this.shadowRoot.querySelector("ha-card");
  }
  setConfig(config) {
    if (config.entity && (typeof config.entity !== "string" || !config.entity.startsWith("sensor."))) throw new Error("Bitte den Sensor Anschlusstechnik auswählen.");
    this._config = {...config};
    this._render();
  }
  set hass(hass) { this._hass = hass; this._render(); }
  _render() {
    if (!this._config || !this._hass) return;
    const entity = this._config.entity || options(this._hass)[0]?.[0];
    const state = this._hass.states[entity];
    const a = state?.attributes || {};
    const card = this._card;
    const wasOpen = card.querySelector("details")?.open;
    const historyOpen = card.querySelectorAll("details")[1]?.open;
    card.replaceChildren(node("h2",this._config.title ?? "Telekom Anschluss"));
    if (!state || state.state === "unavailable" || !a.checked_at) {
      card.append(node("div","Keine aktuellen Daten verfügbar. Wähle bei Bedarf den Sensor Anschlusstechnik.","muted"));
      return;
    }
    card.append(node("div",technologies[state.state] || "Unbekannt","muted"),
      node("div",status[a.availability_status] || status.unknown,"badge"));
    if (a.stale) card.append(node("div","Veraltete Daten – letzte Telekom-Abfrage fehlgeschlagen.","warning"));
    else if (a.tmap_check && !["ok","regio_ok","no_available_fiber","no_kls_id"].includes(a.tmap_check)) card.append(node("div","T-Map-Zusatzprüfung fehlgeschlagen – Tarifangaben möglicherweise unvollständig.","warning"));
    const rates = node("div",undefined,"rates");
    for (const [label,value] of [["Download",a.preferred_download_mbit_s],["Upload",a.preferred_upload_mbit_s]]) {
      const col = node("div");
      col.append(node("div",label,"muted"),node("div",rate(value),"rate"),node("div","Mbit/s","muted"));
      rates.append(col);
    }
    card.append(rates);
    const row = (label,value) => {
      const r = node("div",undefined,"row");
      r.append(node("span",label,"muted"),node("span",value));
      card.append(r);
    };
    if (state.state === "regio" && a.regio_carrier) row("Netzbetreiber",a.regio_carrier);
    if (a.fiber_availability_status) row("Glasfaser",status[a.fiber_availability_status] || status.unknown);
    if (rollout[a.fiber_status]) row("Ausbaustatus",rollout[a.fiber_status]);
    const days = daysRemaining(a.fiber_build_end);
    if (days !== null) {
      const date = new Date(a.fiber_build_end + "T00:00:00Z").toLocaleDateString("de-DE",{timeZone:"UTC"});
      row("Gemeldetes Ausbauende",date);
      row("Countdown",days > 0 ? `${days} Tage` : days === 0 ? "Heute" : "Termin verstrichen");
    }
    const check = new Date(a.checked_at);
    if (a.checked_at && Number.isFinite(check.getTime())) row("Letzte erfolgreiche Prüfung",check.toLocaleString("de-DE"));
    const details = node("details");
    details.open = wasOpen ?? true;
    const tariffs = selectedTariffs(state,this._config.show_all_tariffs === true);
    details.append(node("summary",`Gemeldete Tarife (${tariffs.length})`));
    if (!tariffs.length) details.append(node("div","Keine einzelnen Tarife gemeldet.","muted"));
    for (const tariff of tariffs) {
      const item = node("div",undefined,"tariff");
      item.append(node("strong",tariff.name),
        node("div",`↓ ${rate(tariff.download_mbit_s)} · ↑ ${rate(tariff.upload_mbit_s)} Mbit/s`),
        node("div",[technologies[tariff.technology],status[tariff.status],tariff.carrier].filter(Boolean).join(" · "),"muted"));
      details.append(item);
    }
    card.append(details);
    const history = node("details");
    history.open = historyOpen ?? false;
    const changes = Array.isArray(a.change_history) ? a.change_history : [];
    history.append(node("summary", "Änderungsverlauf (" + changes.length + ")"));
    const keys = {technology:"Technik",download:"Download",upload:"Upload",fiber_status:"Ausbaustatus",fiber_availability:"Glasfaser"};
    const describe = (key,value) => value == null ? "Unbekannt" : key === "download" || key === "upload" ? rate(value)+" Mbit/s" : technologies[value] || rollout[value] || status[value] || String(value);
    for (const change of changes) {
      const item = node("div",undefined,"tariff");
      const date = new Date(change.checked_at);
      item.append(node("strong",Number.isFinite(date.getTime()) ? date.toLocaleString("de-DE") : "Unbekannt"));
      for (const [key, values] of Object.entries(change.changes || {})) {
        if (keys[key] && values) item.append(node("div",keys[key]+": "+describe(key,values.from)+" → "+describe(key,values.to),"muted"));
      }
      history.append(item);
    }
    if (!changes.length) history.append(node("div","Noch keine Änderungen festgestellt.","muted"));
    card.append(history,node("div","Unverbindliche Anbieterangaben. Keine Bestell- oder Termingarantie.","warning"));
  }
  getCardSize(){return 7;}
}
class TelekomStatusEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode:"open"});
    this.shadowRoot.innerHTML = `<style>label{display:grid;gap:6px;margin:12px 0;color:var(--primary-text-color)}input,select{font:inherit;padding:8px;color:var(--primary-text-color);background:var(--card-background-color);border:1px solid var(--divider-color);border-radius:6px}.check{display:flex;align-items:center}</style>
      <label>Titel<input name="title"></label><label>Sensor Anschlusstechnik<select name="entity"></select></label>
      <label class="check"><input type="checkbox" name="all">Alle Anschlusstechniken anzeigen</label>`;
    for (const input of this.shadowRoot.querySelectorAll("input,select")) input.addEventListener("change",()=>this.changed());
  }
  set hass(value){this._hass=value;this.sync();}
  setConfig(value){this._config={...value};this.sync();}
  sync(){
    if(!this._config) return;
    const root=this.shadowRoot,select=root.querySelector("select");
    select.replaceChildren();
    for(const [id,label] of [["","Automatisch"],...options(this._hass)]) {
      const option=node("option",label);option.value=id;select.append(option);
    }
    const current=this._config.entity || "";
    if(current && !Array.from(select.options).some(o=>o.value===current)) {
      const option=node("option",current);option.value=current;select.append(option);
    }
    select.value=current;
    root.querySelector('[name="title"]').value=this._config.title ?? "Telekom Anschluss";
    root.querySelector('[name="all"]').checked=this._config.show_all_tariffs===true;
  }
  changed(){
    const root=this.shadowRoot;
    this._config={...this._config,title:root.querySelector('[name="title"]').value,entity:root.querySelector("select").value,show_all_tariffs:root.querySelector('[name="all"]').checked};
    this.dispatchEvent(new CustomEvent("config-changed",{detail:{config:this._config},bubbles:true,composed:true}));
  }
}
if(!customElements.get(TYPE))customElements.define(TYPE,TelekomStatusCard);
if(!customElements.get(EDITOR))customElements.define(EDITOR,TelekomStatusEditor);
window.customCards ||= [];
if(!window.customCards.some(card=>card.type===TYPE)) window.customCards.push({type:TYPE,name:"Telekom Anschluss",description:"Bandbreite, Tarifübersicht, Glasfaserstatus und Ausbau-Countdown.",preview:false});
