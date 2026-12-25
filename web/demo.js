/** Casa inventada para ver la página sin servidor. Los datos salen de ventila/simular.py. */

export async function cargar() {
  const casa = await fetch("demo.json").then((r) => r.json());
  /** Las lecturas están guardadas por hora del día: se acomodan para que la última sea la de ahora. */
  const historia = (id) => {
    const { puntos, cada } = casa.find((h) => h.id === id);
    const ahora = new Date();
    const actual = Math.floor((ahora.getHours() * 60 + ahora.getMinutes()) / cada);
    return puntos.map((_, i) => {
      const atras = puntos.length - 1 - i;
      const [temperatura, humedad, co, ventilador] = puntos[(actual - atras + puntos.length) % puntos.length];
      return { momento: new Date(ahora - atras * cada * 60e3).toISOString(), temperatura, humedad, co, ventilador };
    });
  };
  return {
    historia,
    habitaciones: () => casa.map(({ puntos, cada, ...h }) => {
      const u = historia(h.id).at(-1);
      return { ...h, nodos: [{ id: h.id, nombre: "ESP32", ultima: { ...u, ventilador: u.ventilador >= 0.5 } }] };
    }),
    cambiar: (id, datos) => Object.assign(casa.find((h) => h.id === id), datos),
  };
}
