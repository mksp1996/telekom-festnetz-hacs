import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import vm from "node:vm";
const source = readFileSync(new URL("../custom_components/telekom_festnetz/www/status-card.js",import.meta.url),"utf8");
const definitions = new Map();
const context = {HTMLElement:class {},window:{},customElements:{get:k=>definitions.get(k),define:(k,v)=>definitions.set(k,v)}};
vm.runInNewContext(source+"\nthis.helpers={daysRemaining,rate,selectedTariffs,options};",context);
const h = context.helpers;
test("optional status card registered",()=>{
  assert.equal(context.window.customCards[0].type,"telekom-status-card");
  assert.ok(definitions.has("telekom-status-card-editor"));
});
test("calendar countdown handles past, today, and missing dates",()=>{
  const today=new Date(2027,0,1,23,30);
  assert.equal(h.daysRemaining("2027-01-20",today),19);
  assert.equal(h.daysRemaining("2027-01-01",today),0);
  assert.equal(h.daysRemaining("2026-12-30",today),-2);
  assert.equal(h.daysRemaining("2027-02-31",today),null);
  assert.equal(h.daysRemaining(null,today),null);
});
test("show only preferred technology by default",()=>{
  const fiber={name:"Glasfaser",technology:"fiber"},dsl={name:"DSL",technology:"fixed_line"};
  const state={state:"fiber",attributes:{tariffs:[fiber,dsl]}};
  assert.equal(h.selectedTariffs(state).length,1);
  assert.equal(h.selectedTariffs(state)[0],fiber);
  assert.equal(h.selectedTariffs(state,true).length,2);
});
test("missing bandwidth is not zero",()=>{
  assert.equal(h.rate(null),"–");
  assert.equal(h.rate(0),"0");
  assert.equal(h.rate(2000),"2.000");
});
