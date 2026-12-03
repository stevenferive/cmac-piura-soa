/* Asistente virtual: widget flotante que conversa con POST /esb/v1/asistente (el ESB responde con reglas; no usa servicios externos). */
import { h, limpiar } from "./ui.js";
export function montarChat(api, { alAccion = () => {}, titulo = "Asistente virtual" } = {}) {
  if (document.getElementById("chat-fab")) return;
  const hist = h("div", { class: "chat-hist", "aria-live": "polite" }), chips = h("div", { class: "chat-chips" }), inp = h("input", { id: "chat-in", placeholder: "Escribe tu consulta…", maxlength: 300, autocomplete: "off" });
  const burbuja = (txt, quien) => { const b = h("div", { class: "burbuja " + quien }, txt); hist.append(b); hist.scrollTop = hist.scrollHeight; return b; };
  const sugerir = (lista) => { limpiar(chips); (lista || []).forEach(t => chips.append(h("button", { type: "button", class: "chip", onclick: () => enviar(t) }, t))); };
  const enviar = async (txt) => { txt = (txt || inp.value).trim(); if (!txt) return; inp.value = ""; burbuja(txt, "yo"); const esp = burbuja("…", "bot");
    const r = await api.post("/asistente", { mensaje: txt }); esp.textContent = r.ok ? r.data.respuesta : (r.data && r.data.mensaje) || "No pude responder ahora.";
    if (r.ok) { (r.data.acciones || []).forEach(a => esp.append(h("button", { type: "button", class: "chip acc", onclick: () => { alAccion(a); panel.classList.remove("abierto"); } }, a.texto))); sugerir(r.data.sugerencias); } hist.scrollTop = hist.scrollHeight; };
  const panel = h("section", { class: "chat", id: "chat-panel", "aria-label": titulo }, h("header", {}, h("b", {}, titulo), h("button", { type: "button", "aria-label": "Cerrar", onclick: () => panel.classList.remove("abierto") }, "×")), hist, chips,
    h("form", { onsubmit: (e) => { e.preventDefault(); enviar(); } }, inp, h("button", { class: "btn", type: "submit" }, "Enviar")));
  const fab = h("button", { id: "chat-fab", class: "chat-fab", type: "button", onclick: () => { panel.classList.toggle("abierto"); if (!hist.children.length) { burbuja("¡Hola! Soy el asistente virtual. Pregúntame por créditos, cuotas, requisitos o cómo ser socio.", "bot"); sugerir(["Ver créditos", "Simular 8000 a 24 meses", "Requisitos", "Ser socio"]); } inp.focus(); } }, "Asistente");
  document.body.append(panel, fab);
}
