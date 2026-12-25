/** Dibujos en SVG: el plano de la casa y los gráficos. Solo arman texto, así se pueden probar sin navegador. */

export const escapar = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const coma = (n) => n.toFixed(1).replace(".", ",");
const HELICE = "M0-3Q-13-21 0-25 13-21 0-3M3 0Q21-13 25 0 21 13 3 0M0 3Q13 21 0 25-13 21 0 3M-3 0Q-21 13-25 0-21-13-3 0";
const SIN_SENAL = 5 * 60 * 1000;

/** Lo que se dice de una habitación según su última lectura. */
export function resumir(h, ahora = Date.now()) {
  const u = h.nodos.map((n) => n.ultima).filter(Boolean).sort((a, b) => b.momento.localeCompare(a.momento))[0];
  if (!u) return { texto: "Sin lecturas", alerta: false, ventilador: false, ultima: null };
  if (ahora - Date.parse(u.momento) > SIN_SENAL) return { texto: "Sin señal", alerta: true, ventilador: false, ultima: u };
  const calor = u.temperatura !== null && u.temperatura > h.temp_umbral;
  const gas = u.co > h.co_umbral;
  const texto = gas ? "Mucho gas" : calor ? "Hace calor" : u.temperatura === null ? "Falla el sensor" : u.ventilador ? "Refrescando" : "Todo bien";
  return { texto, alerta: gas || calor || u.temperatura === null, ventilador: u.ventilador, ultima: u };
}

/** @param chico deja lo esencial, para que en un celular el texto se lea bien */
export function plano(habitaciones, elegida, ahora = Date.now(), chico = false) {
  const ANCHO = chico ? 430 : 720, ALTO = chico ? 140 : 205, X = chico ? 20 : 40, TECHO = chico ? 84 : 130;
  const [GRADOS, ESTADO, HELICE_Y, HELICE_X, ESCALA] = chico ? [84, 116, 72, 36, 0.62] : [108, 142, 92, 62, 1];
  const filas = Math.max(1, Math.ceil(habitaciones.length / 2));
  const fondo = TECHO + filas * ALTO;
  const cuartos = habitaciones.map((h, i) => {
    const sola = i === habitaciones.length - 1 && i % 2 === 0;
    const w = sola ? ANCHO - 2 * X : (ANCHO - 2 * X) / 2;
    const x = X + (i % 2) * w, y = TECHO + Math.floor(i / 2) * ALTO;
    const r = resumir(h, ahora);
    const u = r.ultima;
    const grados = u?.temperatura == null ? "–" : `${coma(u.temperatura)}°`;
    const datos = u ? `Humedad ${u.humedad == null ? "–" : Math.round(u.humedad) + " %"}, gas ${u.co}` : "Esperando al nodo";
    return `<g class="cuarto${h.id === elegida ? " elegido" : ""}${r.ventilador ? " prendido" : ""}" data-id="${h.id}" tabindex="0" role="button"
      aria-label="${escapar(h.nombre)}: ${grados} ${r.texto}. ${datos}">
      <rect class="piso" x="${x}" y="${y}" width="${w}" height="${ALTO}"/>
      <text class="titulo" x="${x + (chico ? 14 : 20)}" y="${y + (chico ? 32 : 40)}">${escapar(h.nombre)}</text>
      <text class="grados" x="${x + (chico ? 13 : 18)}" y="${y + GRADOS}">${grados}</text>
      <text x="${x + (chico ? 14 : 20)}" y="${y + ESTADO}" class="${r.alerta ? "alerta" : ""}">${r.texto}</text>
      ${chico ? "" : `<text class="dato" x="${x + 20}" y="${y + 170}">${datos}</text>`}
      <g transform="translate(${x + w - HELICE_X} ${y + HELICE_Y}) scale(${ESCALA})"><circle class="aro" r="32"/><path class="helice" d="${HELICE}"/></g></g>`;
  }).join("");
  const cotas = `<path class="fino" d="M${X} ${fondo + 26}H${ANCHO - X}M${X} ${fondo + 18}v16M${ANCHO / 2} ${fondo + 18}v16M${ANCHO - X} ${fondo + 18}v16"/>`;
  return `<svg viewBox="0 0 ${ANCHO} ${fondo + 40}"${chico ? ' class="chico"' : ""}>
    ${chico ? "" : '<path class="fino" d="M545 72V28h40v72"/>'}
    <path class="fino" d="M${X + 74} ${TECHO - 12}H${ANCHO - X - 74}M${ANCHO / 2} 34V${TECHO}"/>
    <path class="muro" d="M8 ${TECHO + 8} ${ANCHO / 2} 14 ${ANCHO - 8} ${TECHO + 8}"/>
    ${cuartos}<path class="muro" d="M${X} ${TECHO}V${fondo}H${ANCHO - X}V${TECHO}Z"/>${cotas}</svg>`;
}

/** Línea del día con su umbral; las franjas marcan cuándo estuvo encendido el ventilador. */
export function grafico(historia, campo, umbral, ancho) {
  const ALTO = 170, IZQ = 42, ABAJO = 24;
  const puntos = historia.filter((p) => p[campo] !== null);
  if (puntos.length < 2) return { svg: "", puntos: [] };
  const valores = puntos.map((p) => p[campo]).concat(umbral);
  const margen = (Math.max(...valores) - Math.min(...valores)) * 0.12 || 1;
  const min = Math.max(0, Math.min(...valores) - margen), max = Math.max(...valores) + margen;
  const t0 = Date.parse(puntos[0].momento), t1 = Date.parse(puntos.at(-1).momento);
  const x = (m) => IZQ + (Date.parse(m) - t0) / (t1 - t0) * (ancho - IZQ);
  const y = (v) => (1 - (v - min) / (max - min)) * (ALTO - ABAJO);
  const lugares = puntos.map((p) => ({ ...p, x: x(p.momento), y: y(p[campo]) }));
  const linea = lugares.map((p, i) => `${i ? "L" : "M"}${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join("");
  const franjas = lugares.slice(1).map((p, i) => lugares[i].ventilador >= 0.5
    ? `<rect class="encendido" x="${lugares[i].x.toFixed(1)}" y="0" width="${(p.x - lugares[i].x + 0.3).toFixed(1)}" height="${ALTO - ABAJO}"/>` : "").join("");
  const horas = [];
  const hora = new Date(t0);
  hora.setMinutes(0, 0, 0);
  const cada = ancho < 420 ? 6 : 4;
  for (let t = hora.getTime(); t <= t1; t += 3600e3) {
    const h = new Date(t).getHours();
    if (t >= t0 && h % cada === 0) {
      const px = x(new Date(t).toISOString());
      if (px < ancho - 24) horas.push(`<text x="${px.toFixed(1)}" y="${ALTO - 4}" text-anchor="middle">${h}:00</text>`);
    }
  }
  const eje = [min + margen, max - margen].map((v) => ({ v, py: y(v) })).filter((e) => Math.abs(e.py - y(umbral)) > 16);
  const numero = (v) => campo === "temperatura" ? `${Math.round(v)}°` : Math.round(v);
  return {
    puntos: lugares,
    svg: `<svg viewBox="0 0 ${ancho} ${ALTO}" preserveAspectRatio="none" aria-hidden="true">${franjas}
      <line class="base" x1="${IZQ}" x2="${ancho}" y1="${ALTO - ABAJO}" y2="${ALTO - ABAJO}"/>
      <line class="umbral" x1="${IZQ}" x2="${ancho}" y1="${y(umbral)}" y2="${y(umbral)}"/>
      <text class="umbral-texto" x="0" y="${y(umbral) + 4}">${campo === "temperatura" ? coma(umbral).replace(",0", "") + "°" : umbral}</text>
      ${eje.map((e) => `<text x="0" y="${e.py + 4}">${numero(e.v)}</text>`).join("")}${horas.join("")}
      <path class="serie" d="${linea}"/><line class="guia" y1="0" y2="${ALTO - ABAJO}" visibility="hidden"/><circle class="punto" r="5" visibility="hidden"/></svg>`,
  };
}
