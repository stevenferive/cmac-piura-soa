/* Utilidades de interfaz. Todo el DOM se construye con textContent (nunca innerHTML con datos): previene XSS. */
export function h(tag, attrs = {}, ...hijos) {
  if (Array.isArray(attrs) || (attrs && attrs.nodeType) || typeof attrs === "string") { hijos.unshift(attrs); attrs = {}; }   // h("tbody", filas) = hijos sin atributos
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") e.className = v; else if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else if (k === "dataset") Object.assign(e.dataset, v); else e.setAttribute(k, v === true ? "" : v);
  }
  for (const c of hijos.flat(9)) if (c !== null && c !== undefined && c !== false) e.append(c.nodeType ? c : document.createTextNode(String(c)));
  return e;
}
export const soles = (n) => n === null || n === undefined ? "—" : "S/ " + Number(n).toLocaleString("es-PE", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
export const fecha = (s) => { if (!s) return "—"; const d = new Date(s); return isNaN(d) ? s : d.toLocaleString("es-PE", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }); };
export const sello = (estado) => h("span", { class: "sello s-" + String(estado).toLowerCase() }, String(estado).replace("_", " "));
export function limpiar(n) { while (n.firstChild) n.removeChild(n.firstChild); return n; }
export function aviso(msg, tipo = "info") {
  const z = document.getElementById("avisos") || document.body.appendChild(h("div", { id: "avisos", "aria-live": "polite" }));
  const a = h("div", { class: "aviso a-" + tipo, role: tipo === "error" ? "alert" : "status" }, msg); z.append(a); setTimeout(() => a.remove(), 4500);
}
export function svg(tag, attrs = {}, ...hijos) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  for (const c of hijos.flat()) if (c) e.append(c.nodeType ? c : document.createTextNode(c)); return e;
}
export function barras(datos, { ancho = 420, alto = 22, clase = "" } = {}) {
  const max = Math.max(1, ...datos.map(d => d[1])), W = ancho, etq = 120, H = datos.length * (alto + 8) + 4;
  const s = svg("svg", { viewBox: `0 0 ${W + 40} ${H}`, class: "barras " + clase, role: "img", "aria-label": datos.map(d => `${d[0]}: ${d[1]}`).join(", ") });
  datos.forEach(([n, v], i) => {
    const y = 2 + i * (alto + 8), w = Math.max(2, (W - etq) * v / max);
    s.append(svg("text", { x: 0, y: y + alto - 6, class: "bt" }, n), svg("rect", { x: etq, y, width: w, height: alto, class: "bb" }), svg("text", { x: etq + w + 6, y: y + alto - 6, class: "bv" }, String(v)));
  }); return s;
}
/* Evaluacion de la politica de clave en vivo (espejo de la regla del servidor; el servidor es quien decide). */
export const REGLAS = [["Mínimo 10 caracteres", (c) => c.length >= 10], ["Al menos una mayúscula", (c) => /[A-Z]/.test(c)], ["Al menos una minúscula", (c) => /[a-z]/.test(c)], ["Al menos un número", (c) => /\d/.test(c)], ["Al menos un símbolo", (c) => /[^A-Za-z0-9]/.test(c)]];
export function medidorClave(input, { usuario = () => "" } = {}) {
  const lista = h("ul", { class: "reglas", "aria-live": "polite" }, REGLAS.map(([t]) => h("li", {}, t))), cont = h("div", { class: "contador" }, "0 caracteres"), barra = h("i"), fuerza = h("div", { class: "fuerza" }, barra);
  const pintar = () => { const c = input.value; let ok = 0;
    REGLAS.forEach(([, f], i) => { const v = f(c); lista.children[i].className = v ? "ok" : ""; if (v) ok++; });
    cont.textContent = c.length + (c.length === 1 ? " carácter" : " caracteres"); barra.className = ok >= 5 ? "f" : ok >= 3 ? "m" : ""; barra.style.width = (ok / 5 * 100) + "%"; };
  input.addEventListener("input", pintar); pintar();
  return h("div", {}, cont, fuerza, lista);
}
