import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { grafico, plano, resumir } from "../web/dibujos.js";

const AHORA = Date.parse("2025-04-22T20:00:00Z");
const cuarto = (u, extra = {}) => ({
  id: 1, nombre: "Sala", temp_umbral: 25, co_umbral: 2000,
  nodos: [{ id: 1, ultima: u && { momento: "2025-04-22T19:59:00Z", temperatura: 22, humedad: 40, co: 400, ventilador: false, ...u } }], ...extra,
});

test("resume el estado de una habitación", () => {
  const dice = (u) => resumir(cuarto(u), AHORA).texto;
  assert.equal(dice({}), "Todo bien");
  assert.equal(dice({ temperatura: 26 }), "Hace calor");
  assert.equal(dice({ temperatura: 26, co: 3000 }), "Mucho gas");
  assert.equal(dice({ ventilador: true }), "Refrescando");
  assert.equal(dice({ temperatura: null }), "Falla el sensor");
  assert.equal(dice({ momento: "2025-04-22T19:00:00Z" }), "Sin señal");
  assert.equal(dice(null), "Sin lecturas");
});

test("el plano escapa los nombres y dibuja una habitación por cuarto", () => {
  const svg = plano([cuarto({}, { nombre: "<b>Sala" }), cuarto(null, { id: 2 }), cuarto({}, { id: 3 })], 1, AHORA);
  assert.equal(svg.match(/data-id=/g).length, 3);
  assert.ok(!svg.includes("<b>"));
  assert.ok(!svg.includes("NaN"));
});

test("el gráfico no sale de su espacio", () => {
  for (const h of JSON.parse(readFileSync(new URL("../web/demo.json", import.meta.url)))) {
    assert.equal(h.puntos.length * h.cada, 24 * 60);
    const historia = h.puntos.map(([temperatura, humedad, co, ventilador], i) =>
      ({ momento: new Date(AHORA + i * h.cada * 60e3).toISOString(), temperatura, humedad, co, ventilador }));
    for (const [campo, umbral] of [["temperatura", h.temp_umbral], ["co", h.co_umbral]]) {
      const { svg, puntos } = grafico(historia, campo, umbral, 500);
      assert.ok(!svg.includes("NaN"));
      assert.ok(puntos.every((p) => p.x >= 0 && p.x <= 500 && p.y >= 0 && p.y <= 146));
    }
  }
  assert.deepEqual(grafico([], "co", 1, 500).puntos, []);
});
