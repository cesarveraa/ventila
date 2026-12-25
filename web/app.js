import { escapar, grafico, plano, resumir } from "./dibujos.js";

const CADA_CUANTO = 10_000;
const $ = (id) => document.getElementById(id);
let casa = [];
let elegida = null;
let demo = null;

async function pedir(ruta, opciones) {
  const r = await fetch(`api/${ruta}`, opciones).catch(() => { throw new Error("No hay conexión con el servidor."); });
  if (!r.ok) {
    const { detail } = await r.json().catch(() => ({}));
    throw new Error(typeof detail === "string" ? detail : "Revisa los datos e intenta de nuevo.");
  }
  return r.status === 204 ? null : r.json();
}

function dibujarPlano() {
  const enfocado = document.activeElement?.closest?.(".cuarto")?.dataset.id;
  $("plano").innerHTML = plano(casa, elegida, Date.now(), innerWidth <= 560);
  if (enfocado) $("plano").querySelector(`[data-id="${enfocado}"]`)?.focus();
  const alertas = casa.filter((h) => resumir(h).alerta).map((h) => h.nombre.toLowerCase());
  const prendidos = casa.filter((h) => resumir(h).ventilador).length;
  $("resumen").textContent = !casa.length ? "Todavía no hay habitaciones. Agrega la primera."
    : alertas.length ? `Mira ${alertas.join(" y ")}. ${prendidos === 1 ? "Hay 1 ventilador encendido." : `Hay ${prendidos} ventiladores encendidos.`}`
    : prendidos ? `Todo en orden, con ${prendidos === 1 ? "1 ventilador encendido" : `${prendidos} ventiladores encendidos`}.` : "Todo en orden y los ventiladores apagados.";
}

async function dibujarDetalle() {
  const h = casa.find((c) => c.id === elegida);
  $("detalle").hidden = !h;
  if (!h) return;
  const nodo = h.nodos.find((n) => n.ultima) ?? h.nodos[0];
  const historia = !nodo ? [] : demo ? demo.historia(nodo.id) : await pedir(`nodos/${nodo.id}/historia?horas=24`);
  if (h.id !== elegida) return;
  $("nombre").textContent = h.nombre;
  const horas = historia.length > 1
    ? historia.reduce((s, p) => s + p.ventilador, 0) / historia.length * (Date.parse(historia.at(-1).momento) - Date.parse(historia[0].momento)) / 3600e3 : 0;
  $("estado").textContent = historia.length < 2 ? "Los gráficos aparecen cuando el nodo envíe más lecturas."
    : `En las últimas 24 horas el ventilador estuvo encendido ${horas < 0.75 ? `${Math.round(horas * 60)} minutos` : `${horas.toFixed(1).replace(".", ",")} horas`}.`;
  $("graficos").replaceChildren(...(historia.length < 2 ? [] : [
    panel("Temperatura", historia, "temperatura", h.temp_umbral, (v) => `${v.toFixed(1).replace(".", ",")} °C`),
    panel("Gas (lectura del sensor, sin unidad)", historia, "co", h.co_umbral, (v) => String(v)),
  ]));
}

function panel(titulo, historia, campo, umbral, formato) {
  const caja = document.createElement("div");
  caja.className = "grafico";
  const ancho = Math.max(240, $("graficos").clientWidth);
  const { svg, puntos } = grafico(historia, campo, umbral, ancho);
  const valores = puntos.map((p) => p[campo]);
  caja.innerHTML = `<h3>${escapar(titulo)}</h3><div role="img" aria-label="${escapar(titulo)}: entre ${formato(Math.min(...valores))} y ${formato(Math.max(...valores))} en 24 horas">${svg}</div><div class="globo" hidden></div>`;
  const dibujo = caja.querySelector("svg"), globo = caja.querySelector(".globo");
  if (!dibujo) return caja;
  const guia = dibujo.querySelector(".guia"), punto = dibujo.querySelector(".punto");
  const mostrar = (si) => {
    globo.hidden = !si;
    for (const e of [guia, punto]) e.setAttribute("visibility", si ? "visible" : "hidden");
  };
  dibujo.addEventListener("pointermove", (e) => {
    const zona = dibujo.getBoundingClientRect();
    const px = (e.clientX - zona.left) / zona.width * ancho;
    const p = puntos.reduce((a, b) => (Math.abs(b.x - px) < Math.abs(a.x - px) ? b : a));
    guia.setAttribute("x1", p.x);
    guia.setAttribute("x2", p.x);
    punto.setAttribute("cx", p.x);
    punto.setAttribute("cy", p.y);
    globo.textContent = `${new Date(p.momento).toLocaleTimeString("es", { hour: "2-digit", minute: "2-digit" })}  ${formato(p[campo])}`;
    globo.style.left = `${Math.min(zona.width - 70, Math.max(70, p.x / ancho * zona.width))}px`;
    mostrar(true);
  });
  dibujo.addEventListener("pointerleave", () => mostrar(false));
  return caja;
}

async function actualizar() {
  casa = demo ? demo.habitaciones() : await pedir("habitaciones");
  if (!casa.some((h) => h.id === elegida)) elegida = (casa.find((h) => resumir(h).ventilador) ?? casa[0])?.id ?? null;
  dibujarPlano();
  await dibujarDetalle();
}

function elegir(e) {
  const cuarto = e.target.closest(".cuarto");
  if (!cuarto) return;
  elegida = Number(cuarto.dataset.id);
  dibujarPlano();
  dibujarDetalle().catch(() => {});
}
$("plano").addEventListener("click", elegir);
$("plano").addEventListener("keydown", (e) => {
  if (e.key !== "Enter" && e.key !== " ") return;
  e.preventDefault();
  elegir(e);
});

/** Sirve para una habitación nueva (sin h) y para cambiar los umbrales de una que ya existe. */
function abrirDialogo(h) {
  const f = $("dialogo").querySelector("form");
  f.reset();
  $("d-titulo").textContent = h ? `Umbrales de ${h.nombre}` : "Nueva habitación";
  $("d-nombre").hidden = Boolean(h);
  f.nombre.required = !h;
  f.temp.value = h?.temp_umbral ?? 25;
  f.co.value = h?.co_umbral ?? 2000;
  $("d-aviso").textContent = demo ? "En la demo los cambios duran hasta recargar la página." : "";
  f.clave.closest("label").hidden = Boolean(demo);
  f.clave.required = !demo;
  f.onsubmit = async (e) => {
    if (e.submitter?.value === "cancelar") return;
    e.preventDefault();
    const datos = { temp_umbral: Number(f.temp.value), co_umbral: Number(f.co.value) };
    try {
      if (h) {
        if (demo) demo.cambiar(h.id, datos);
        else await pedir(`habitaciones/${h.id}`, enviar("PUT", datos, f.clave.value));
        $("dialogo").close();
      } else {
        const nombre = f.nombre.value.trim();
        if (demo) throw new Error("La demo no guarda habitaciones nuevas. Pruébalo con el servidor encendido.");
        const { id } = await pedir("habitaciones", enviar("POST", { nombre, ...datos }, f.clave.value));
        const { clave } = await pedir(`habitaciones/${id}/nodos`, enviar("POST", { nombre: `ESP32 ${nombre}` }, f.clave.value));
        elegida = id;
        $("d-titulo").textContent = "Habitación creada";
        $("d-aviso").textContent = `Copia esta clave en configuracion.py del ESP32. No se vuelve a mostrar: ${clave}`;
        f.querySelector(".lleno").hidden = true;
        $("dialogo").addEventListener("close", () => { f.querySelector(".lleno").hidden = false; }, { once: true });
      }
      await actualizar();
    } catch (error) {
      $("d-aviso").textContent = error.message;
    }
  };
  $("dialogo").showModal();
}
const enviar = (method, datos, clave) => ({ method, headers: { "Content-Type": "application/json", "X-Clave": clave }, body: JSON.stringify(datos) });
$("agregar").addEventListener("click", () => abrirDialogo(null));
$("umbrales").addEventListener("click", () => abrirDialogo(casa.find((h) => h.id === elegida)));

let ancho = innerWidth;
addEventListener("resize", () => {
  if (ancho === innerWidth) return;
  ancho = innerWidth;
  dibujarPlano();
  dibujarDetalle().catch(() => {});
});

async function empezar() {
  try {
    await actualizar();
  } catch {
    // Sin servidor al lado, la página funciona como demo.
    demo = await import("./demo.js").then((m) => m.cargar());
    $("demo").hidden = false;
    await actualizar();
  }
  setInterval(() => {
    if (!document.hidden && !$("dialogo").open) actualizar().catch(() => { $("resumen").textContent = "Se perdió la conexión con el servidor. Reintentando…"; });
  }, CADA_CUANTO);
}
empezar();
