/* Bitacora de integracion: muestra cada llamada al ESB tal como ocurre (metodo, ruta, estado, latencia,
   correlationId, servicio y transformaciones). Es la evidencia visible de COMO se consumen las APIs. */
import { h, limpiar } from "./ui.js";
const col = (e) => e >= 500 || e === 0 ? "e5" : e >= 400 ? "e4" : "e2";
const sinToken = (o) => JSON.stringify(o, (k, v) => k === "token" ? "‹JWT omitido›" : k === "clave" ? "••••••" : v, 2);
export function montarBitacora(destino, cliente, { max = 60 } = {}) {
  const lista = h("ol", { class: "bit-lista", "aria-label": "Llamadas al ESB" }); const cab = h("div", { class: "bit-cab" });
  destino.append(cab, lista); let n = 0; const filas = [];
  const actualizarCab = () => limpiar(cab).append(h("strong", {}, "Bitácora de integración"), h("span", { class: "bit-sub" }, `${n} llamadas · ${cliente.base || location.origin}/esb/v1`),
    h("button", { class: "mini", type: "button", onclick: () => { limpiar(lista); filas.length = 0; n = 0; actualizarCab(); } }, "Limpiar"));
  actualizarCab();
  cliente.alRegistrar((e) => {
    n++; const m = e.meta || {}; const curl = `curl -X ${e.metodo} '${e.url}' -H 'X-Api-Key: ${cliente.key}'${e.auth ? " -H 'Authorization: Bearer <TOKEN>'" : ""}${e.peticion !== undefined ? ` -H 'Content-Type: application/json' -d '${JSON.stringify(e.peticion).replace(/"clave":"[^"]*"/, '"clave":"•••"')}'` : ""}`;
    const det = h("div", { class: "bit-det", hidden: true },
      h("dl", {}, h("dt", {}, "correlationId"), h("dd", {}, m.correlationId || "—"), h("dt", {}, "servicio"), h("dd", {}, m.servicio || "—"), h("dt", {}, "consumidor"), h("dd", {}, m.consumidor || "—"),
        h("dt", {}, "rol"), h("dd", {}, m.rol || "—"), h("dt", {}, "transformaciones ESB"), h("dd", {}, (m.transformaciones || []).join(" → ") || "ninguna"),
        h("dt", {}, "latencia ESB / total"), h("dd", {}, `${m.latenciaMs ?? "—"} ms / ${e.ms} ms`)),
      e.peticion !== undefined ? h("pre", {}, "→ " + sinToken(e.peticion)) : null, h("pre", {}, "← " + sinToken(e.respuesta).slice(0, 1800)), h("pre", { class: "curl" }, curl));
    const li = h("li", { class: "bit-fila " + col(e.estado) }, h("button", { type: "button", class: "bit-linea", "aria-expanded": "false",
      onclick: (ev) => { det.hidden = !det.hidden; ev.currentTarget.setAttribute("aria-expanded", String(!det.hidden)); } },
      h("span", { class: "bit-h" }, e.t.toLocaleTimeString("es-PE", { hour12: false })), h("span", { class: "bit-m" }, e.metodo), h("span", { class: "bit-r" }, e.ruta.replace("/esb/v1", "")),
      h("span", { class: "bit-e" }, e.estado || "ERR"), h("span", { class: "bit-s" }, m.servicio || ""), h("span", { class: "bit-ms" }, e.ms + " ms")), det);
    lista.prepend(li); filas.unshift(li); while (filas.length > max) filas.pop().remove(); actualizarCab();
  });
}
