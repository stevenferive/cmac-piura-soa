import { ClienteESB } from "./api.js";
import { h, soles, fecha, sello, limpiar, aviso, svg, medidorClave } from "./ui.js";
import { montarBitacora } from "./bitacora.js";
import { montarChat } from "./chat.js";
const abrirChat = () => { const f = document.getElementById("chat-fab"); if (f) f.click(); };
const irAccion = (a) => { if (a.ir === "#afiliacion") afiliacion(); else if (a.ir) { if (!api.token) return aviso("Inicia sesión para continuar"); location.hash = a.ir; } };
const api = new ClienteESB("CON02");
const raiz = document.getElementById("raiz");
const DEMO = [["41000001", "Socio#0001", "Rosa Maribel Cruz Ato", "socia al día, buen historial"], ["41000002", "Socio#0002", "Bodega Don Lucho E.I.R.L.", "Mype con dos créditos vigentes"], ["41000004", "Socio#0004", "Julio César Mego Yarlequé", "ingreso bajo: verá un rechazo por riesgo"]];
const errMsg = (r) => (r.data && (r.data.mensaje || (typeof r.data.detail === "string" ? r.data.detail : r.data.detail && (r.data.detail.mensaje || JSON.stringify(r.data.detail))))) || "Error " + r.status;
const ICON = { inicio: "M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10", pedir: "M12 5v14M5 12h14", lista: "M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01", ajustes: "M12 15a3 3 0 100-6 3 3 0 000 6zM19 12a7 7 0 00-.1-1.2l2-1.5-2-3.4-2.3 1a7 7 0 00-2-1.2L14 3h-4l-.6 2.7a7 7 0 00-2 1.2l-2.3-1-2 3.4 2 1.5A7 7 0 005 12c0 .4 0 .8.1 1.2l-2 1.5 2 3.4 2.3-1a7 7 0 002 1.2L10 21h4l.6-2.7a7 7 0 002-1.2l2.3 1 2-3.4-2-1.5c.1-.4.1-.8.1-1.2z" };
const ic = (k) => svg("svg", { viewBox: "0 0 24 24", "aria-hidden": "true" }, svg("path", { d: ICON[k] }));
let cuerpo, hojaBit = null;
api.alVencer = () => { aviso("La sesión venció. Ingrese nuevamente.", "error"); render(); };
/* ---------- entrada ---------- */
function entrada() {
  limpiar(raiz); const u = h("input", { id: "u", inputmode: "numeric", autocomplete: "username", placeholder: "DNI", required: true }), c = h("input", { id: "c", type: "password", autocomplete: "current-password", required: true }), err = h("p", { class: "err", role: "alert" });
  const f = h("form", { onsubmit: async (e) => { e.preventDefault(); err.textContent = ""; const r = await api.entrar(u.value.trim(), c.value); if (r.ok) { location.hash = "#/inicio"; render(); } else err.textContent = r.status === 0 ? "No hay conexión con el ESB. Revise la dirección en Ajustes." : errMsg(r); } },
    h("label", { for: "u" }, "DNI"), u, h("label", { for: "c" }, "Clave"), c, h("button", { class: "btn", type: "submit" }, "Entrar"), err);
  raiz.append(h("main", { class: "entrada" }, h("h1", {}, "Mi Caja"), h("p", { class: "etq" }, "Canal digital del socio · CON02"), h("p", { class: "lema" }, "Pide, mira y sigue tu crédito desde el teléfono."), f,
    h("h2", {}, "Socios de demostración"), h("div", { class: "demo" }, DEMO.map(([us, cl, n, d]) => h("button", { type: "button", onclick: () => { u.value = us; c.value = cl; f.requestSubmit(); } }, h("b", {}, n), h("small", {}, `DNI ${us} — ${d}`)))),
    h("button", { class: "enlace", type: "button", id: "crear", onclick: crearCuenta }, "¿Ya eres socio y es tu primera vez? Crear cuenta"), h("button", { class: "btn sec", type: "button", id: "afil", onclick: () => afiliacion() }, "Aún no soy socio: solicitar afiliación"), h("p", { class: "pequeno" }, "Prototipo académico (UTP · Arquitectura Orientada al Servicio). Datos ficticios. Servidor: ", h("span", { class: "num" }, api.base || location.origin), ". ", h("a", { href: "#/ajustes", onclick: (e) => { e.preventDefault(); ajustesSinSesion(); } }, "Cambiar servidor"))));
}
function crearCuenta(dniInicial = "") {
  const d = h("input", { id: "rd", inputmode: "numeric", maxlength: 8, placeholder: "8 dígitos", autocomplete: "username", value: typeof dniInicial === "string" ? dniInicial : "" }), c = h("input", { id: "rc", type: "password", autocomplete: "new-password" }), c2 = h("input", { id: "rc2", type: "password", autocomplete: "new-password" }), err = h("p", { class: "err", role: "alert" });
  limpiar(raiz).append(h("main", { class: "entrada" }, h("h1", {}, "Crear cuenta"), h("p", { class: "pequeno" }, "Tu DNI debe estar en el maestro de socios. Si aún no eres socio, solicita tu afiliación y un asesor la aprobará. (Demostración: 41000003 o 41000006 ya son socios.)"), h("button", { class: "btn sec", type: "button", onclick: () => afiliacion(typeof dniInicial === "string" ? dniInicial : "") }, "Aún no soy socio: solicitar afiliación"),
    h("label", { for: "rd" }, "DNI"), d, h("label", { for: "rc" }, "Clave"), c, medidorClave(c), h("label", { for: "rc2" }, "Repite la clave"), c2,
    h("button", { class: "btn", type: "button", id: "reg", onclick: async () => { err.textContent = ""; if (c.value !== c2.value) return err.textContent = "Las claves no coinciden";
      const r = await api.llamar("POST", "/auth/registro", { dni: d.value.trim(), clave: c.value }, { auth: false });
      if (!r.ok) return err.textContent = (r.status === 0 ? "Sin conexión con el ESB." : errMsg(r)) + (r.data.incumple ? ": " + r.data.incumple.join(", ") : "");
      const l = await api.entrar(d.value.trim(), c.value); aviso("Cuenta creada"); if (l.ok) { location.hash = "#/inicio"; render(); } else entrada(); } }, "Crear cuenta"), err,
    h("button", { class: "enlace", type: "button", onclick: entrada }, "Ya tengo cuenta")));
}

/* ---------- afiliacion de una persona nueva (queda pendiente hasta que un asesor la apruebe) ---------- */
function afiliacion(dni0 = "") {
  const f = { dni: h("input", { id: "ad", inputmode: "numeric", maxlength: 8, placeholder: "8 dígitos", value: dni0 }), nombre: h("input", { id: "an", autocomplete: "name", placeholder: "Nombres y apellidos" }), ing: h("input", { id: "ai", type: "number", inputmode: "numeric", min: 100, placeholder: "Ej. 2500" }),
    ciu: h("input", { id: "ac", placeholder: "Piura", value: "Piura" }), tel: h("input", { id: "at", inputmode: "numeric", maxlength: 9, placeholder: "9 dígitos (opcional)" }) };
  const err = h("p", { class: "err", role: "alert" }), est = h("div", { id: "afil-estado" });
  const ver = async () => { const d = f.dni.value.trim(); const r = await api.llamar("GET", "/afiliaciones/" + d, undefined, { auth: false }); limpiar(est);
    if (!r.ok) return est.append(h("p", { class: "err" }, errMsg(r)));
    const e = r.data.estado, caja = h("div", { class: "hoja" }, h("div", { class: "etq" }, "Estado de tu solicitud"), h("h2", {}, sello(e === "SOCIO" ? "APROBADA" : e)), h("p", {}, e === "PENDIENTE" ? "Un asesor la está revisando. Vuelve a consultar en un momento." : e === "RECHAZADA" ? "Motivo: " + (r.data.motivo || "—") : "¡Ya eres socio! Crea tu cuenta con una clave segura."));
    if (e === "APROBADA" || e === "SOCIO") caja.append(h("button", { class: "btn", type: "button", onclick: () => crearCuenta(d) }, "Crear mi cuenta")); est.append(caja); };
  limpiar(raiz).append(h("main", { class: "entrada" }, h("h1", {}, "Quiero ser socio"), h("p", { class: "pequeno" }, "Completa tus datos. Tu solicitud queda pendiente hasta que un asesor de la caja la apruebe; después podrás crear tu cuenta."),
    h("label", { for: "ad" }, "DNI"), f.dni, h("label", { for: "an" }, "Nombre completo"), f.nombre, h("label", { for: "ai" }, "Ingreso mensual (S/)"), f.ing, h("label", { for: "ac" }, "Ciudad"), f.ciu, h("label", { for: "at" }, "Teléfono"), f.tel,
    h("button", { class: "btn", type: "button", id: "afil-enviar", onclick: async () => { err.textContent = ""; const r = await api.llamar("POST", "/afiliaciones", { dni: f.dni.value.trim(), nombre: f.nombre.value, ingresoMensual: +f.ing.value, ciudad: f.ciu.value, telefono: f.tel.value.trim() }, { auth: false });
      if (!r.ok) return err.textContent = errMsg(r); aviso(r.data.mensaje); ver(); } }, "Enviar solicitud"), err,
    h("button", { class: "btn sec", type: "button", onclick: ver }, "Consultar el estado con mi DNI"), est, h("button", { class: "enlace", type: "button", onclick: entrada }, "Volver")));
}
function ajustesSinSesion() {
  const i = h("input", { id: "b", value: api.base, placeholder: "https://mi-servicio.onrender.com", inputmode: "url" });
  limpiar(raiz).append(h("main", { class: "entrada" }, h("h1", {}, "Servidor"), h("p", {}, "Dirección base del ESB (sin /esb/v1). En el emulador Android use http://10.0.2.2:8000."), h("label", { for: "b" }, "URL"), i,
    h("button", { class: "btn", type: "button", onclick: () => { api.base = i.value; render(); } }, "Guardar"), h("button", { class: "btn sec", type: "button", onclick: render }, "Volver")));
}
/* ---------- marco ---------- */
const TABS = [["inicio", "Inicio"], ["pedir", "Solicitar"], ["mis", "Mis créditos"], ["ajustes", "Ajustes"]];
function marco() {
  limpiar(raiz); cuerpo = h("main", { id: "cuerpo", tabindex: "-1" });
  montarChat(api, { alAccion: irAccion });
  raiz.append(h("div", { class: "app" }, h("header", { class: "bar" }, h("b", {}, "Mi Caja"), h("small", {}, "CON02"), h("button", { class: "mini", type: "button", id: "bit-btn", onclick: alternarBitacora }, "Bitácora")), cuerpo,
    h("nav", { class: "tabs", "aria-label": "Principal" }, TABS.map(([k, t]) => h("a", { href: "#/" + k, dataset: { k } }, ic({ inicio: "inicio", pedir: "pedir", mis: "lista", ajustes: "ajustes" }[k]), t)))));
}
const bitDatos = []; api.alRegistrar((e) => bitDatos.push(e)); if (bitDatos.length > 200) bitDatos.shift();
function alternarBitacora() {
  if (hojaBit) { hojaBit.remove(); hojaBit = null; return; }
  hojaBit = h("section", { class: "hoja-sobre", "aria-label": "Bitácora de integración" }, h("button", { class: "mini", type: "button", onclick: alternarBitacora }, "Cerrar")); document.body.append(hojaBit);
  const dest = h("div"); hojaBit.append(dest); const fake = { base: api.base, key: api.key, alRegistrar: (fn) => { bitDatos.forEach(fn); api.alRegistrar(fn); } }; montarBitacora(dest, fake);
}
async function render() {
  montarChat(api, { alAccion: irAccion });
  if (!api.token) return entrada();
  if (!document.querySelector(".app")) marco();
  const ruta = (location.hash || "#/inicio").split("/")[1] || "inicio", id = (location.hash || "").split("/")[2];
  document.querySelectorAll(".tabs a").forEach(a => a.dataset.k === (ruta === "sol" ? "mis" : ruta) ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  limpiar(cuerpo).append(h("p", { class: "vacio" }, "Cargando…")); cuerpo.scrollTop = 0;
  const m = { inicio, pedir, mis, sol: () => detalle(id), ajustes }; try { await (m[ruta] || inicio)(); } catch (e) { limpiar(cuerpo).append(h("p", { class: "err" }, "Error inesperado: " + e.message)); }
}
/* ---------- inicio: posicion en el core legado + ultimo credito ---------- */
async function inicio() {
  const u = api.usuario, [lg, ss] = await Promise.all([api.get("/legado/posicion/" + u.usuario), api.get("/solicitudes")]);
  const bloque = lg.ok ? h("div", { class: "hoja" }, h("div", { class: "etq" }, "Ahorros en tu agencia ", lg.data.agencia), h("div", { class: "saldo" }, soles(lg.data.saldoAhorros)),
    lg.data.origen.degradado ? h("div", { class: "aviso-leg" }, h("b", {}, "Dato de respaldo. "), "El sistema central no respondió; mostramos tu último saldo consultado.") : null,
    h("div", { class: "fila" }, h("span", {}, "Créditos vigentes"), h("b", {}, lg.data.creditosVigentes)), h("div", { class: "fila" }, h("span", {}, "Mayor atraso"), h("b", {}, lg.data.diasMoraMax + " días")),
    h("p", { class: "pequeno" }, `Consultado al core legado por ${lg.data.origen.protocolo} (${lg.data.origen.intentos} intento/s).`)) : h("div", { class: "hoja" }, h("p", { class: "err" }, "No pudimos consultar tus saldos: " + errMsg(lg)));
  const ult = ss.ok ? ss.data[0] : null;
  limpiar(cuerpo).append(h("h1", {}, "Hola, " + u.nombre.split(" ")[0]), h("p", { class: "etq" }, "DNI " + u.usuario), bloque,
    ult ? h("a", { class: "hoja sol", href: "#/sol/" + ult.solicitudId }, h("div", { class: "etq" }, "Tu último pedido"), h("div", { class: "arr" }, h("span", { class: "m" }, soles(ult.monto)), sello(ult.estado)), h("small", {}, `${ult.producto} · ${ult.plazoMeses} cuotas de ${soles(ult.cuota)}`)) : h("div", { class: "vacio" }, "Aún no has pedido un crédito."),
    h("div", { class: "etq" }, "Atajos"), h("div", { class: "atajos" }, h("a", { href: "#/pedir" }, ic("pedir"), "Pedir crédito"), h("a", { href: "#/mis" }, ic("lista"), "Mis créditos"), h("button", { type: "button", onclick: abrirChat }, ic("inicio"), "Asistente"), h("a", { href: "#/ajustes" }, ic("ajustes"), "Ajustes")));
}
/* ---------- solicitar ---------- */
async function pedir() {
  const pr = await api.get("/productos?tipo=CREDITO"); if (!pr.ok) return limpiar(cuerpo).append(h("p", { class: "err" }, errMsg(pr)));
  const sp = h("select", { id: "p" }, pr.data.map(p => h("option", { value: p.codigo }, p.nombre))), mo = h("input", { id: "m", type: "number", inputmode: "numeric", min: 500, step: 100, value: 5000 }), rm = h("input", { type: "range", min: 500, max: 30000, step: 100, value: 5000, "aria-label": "Monto" });
  const pl = h("input", { id: "pl", type: "number", inputmode: "numeric", min: 3, max: 60, value: 12 }), sim = h("div", { class: "hoja" }, h("div", { class: "etq" }, "Tu cuota estimada"), h("div", { class: "saldo", id: "cuota" }, "—"), h("p", { class: "pequeno", id: "det" }, "Ajusta monto y plazo.")), res = h("div");
  let tmr; const simular = async () => { const r = await api.post("/productos/simulaciones", { codigo: sp.value, monto: +mo.value, plazoMeses: +pl.value }); const q = sim.querySelector("#cuota"), d = sim.querySelector("#det");
    if (r.ok) { q.textContent = soles(r.data.cuota); d.textContent = `TEA ${r.data.tea} % · ${pl.value} cuotas mensuales`; } else { q.textContent = "—"; d.textContent = errMsg(r); } };
  const prog = () => { clearTimeout(tmr); tmr = setTimeout(simular, 350); };
  rm.addEventListener("input", () => { mo.value = rm.value; prog(); }); mo.addEventListener("input", () => { rm.value = mo.value; prog(); }); pl.addEventListener("input", prog); sp.addEventListener("change", prog);
  const btn = h("button", { class: "btn", type: "button", id: "enviar", onclick: async () => { btn.disabled = true;
    const r = await api.post("/solicitudes", { dniSocio: api.usuario.usuario, tipoCredito: sp.value, importe: +mo.value, cuotas: +pl.value }); btn.disabled = false; limpiar(res);
    if (!r.ok) return res.append(h("div", { class: "hoja" }, h("p", { class: "err" }, errMsg(r))));
    const s = r.data; res.append(h("div", { class: "hoja", id: "resultado" }, h("div", { class: "etq" }, "Resultado de tu pedido"), h("h2", {}, sello(s.estado)), h("p", {}, s.motivo), h("p", { class: "pequeno" }, `${s.solicitudId} · cuota ${soles(s.cuota)}`),
      h("p", { class: "pequeno" }, "Enviaste tu pedido en el formato de la app; el ESB lo tradujo al modelo canónico antes de llegar al servicio de solicitudes."), h("a", { class: "btn sec", href: "#/sol/" + s.solicitudId }, "Ver detalle"))); res.scrollIntoView({ behavior: "smooth" }); } }, "Enviar pedido");
  limpiar(cuerpo).append(h("h1", {}, "Pedir un crédito"), h("label", { for: "p" }, "Tipo de crédito"), sp, h("label", { for: "m" }, "Monto (S/)"), mo, rm, h("label", { for: "pl" }, "Plazo (meses)"), pl, sim, btn, res); simular();
}
/* ---------- mis solicitudes ---------- */
async function mis() {
  const r = await api.get("/solicitudes"); if (!r.ok) return limpiar(cuerpo).append(h("p", { class: "err" }, errMsg(r)));
  limpiar(cuerpo).append(h("h1", {}, "Mis créditos"), h("p", { class: "pequeno" }, "Solo ves tus propios pedidos: el ESB filtra por tu sesión."), ...(r.data.length ? r.data.map(s => h("a", { class: "hoja sol", href: "#/sol/" + s.solicitudId }, h("div", { class: "arr" }, h("span", { class: "etq" }, s.solicitudId), sello(s.estado)), h("div", { class: "m" }, soles(s.monto)), h("small", {}, `${s.producto} · ${s.plazoMeses} cuotas de ${soles(s.cuota)} · ${fecha(s.creado)}`))) : [h("div", { class: "vacio" }, "Todavía no tienes pedidos.")]));
}
async function detalle(id) {
  const [r, n, d] = await Promise.all([api.get("/solicitudes/" + id), api.get("/notificaciones?solicitudId=" + id), api.get("/desembolsos?solicitudId=" + id)]);
  if (!r.ok) return limpiar(cuerpo).append(h("h1", {}, "No disponible"), h("p", { class: "err" }, errMsg(r)), h("a", { class: "btn sec", href: "#/mis" }, "Volver"));
  const s = r.data;
  limpiar(cuerpo).append(h("a", { href: "#/mis", class: "pequeno" }, "← Mis créditos"), h("h1", {}, soles(s.monto)), h("p", {}, sello(s.estado)), h("div", { class: "hoja" }, ...[["Solicitud", s.solicitudId], ["Producto", s.producto], ["Plazo", s.plazoMeses + " meses"], ["Cuota", soles(s.cuota)], ["TEA", s.tea + " %"], ["Canal", s.canal]].map(([a, b]) => h("div", { class: "fila" }, h("span", {}, a), h("b", {}, b)))),
    h("div", { class: "hoja" }, h("h2", {}, "Seguimiento"), h("ul", { class: "linea" }, h("li", {}, "Pedido registrado", h("small", {}, fecha(s.creado))), h("li", {}, "Estado actual: " + s.estado.replace("_", " "), h("small", {}, s.motivo || "")),
      (d.ok ? d.data : []).map(x => h("li", {}, "Desembolso ejecutado", h("small", {}, `${x.operacion} · ${fecha(x.creado)}`))), (n.ok ? n.data : []).map(x => h("li", {}, "Aviso enviado: " + x.evento.replace("SOLICITUD_", "").replace("_", " ").toLowerCase(), h("small", {}, fecha(x.creado)))))));
}
/* ---------- ajustes ---------- */
async function ajustes() {
  const i = h("input", { id: "b", value: api.base, placeholder: location.origin, inputmode: "url" }), est = h("p", { class: "pequeno", role: "status" });
  limpiar(cuerpo).append(h("h1", {}, "Ajustes"), h("div", { class: "hoja" }, h("div", { class: "etq" }, "Sesión"), h("p", {}, api.usuario.nombre), h("p", { class: "pequeno" }, `DNI ${api.usuario.usuario} · rol ${api.usuario.rol} · cliente ${api.usuario.clienteId}`), h("button", { class: "btn sec", type: "button", onclick: () => { api.cerrar(); render(); } }, "Cerrar sesión")),
    h("div", { class: "hoja" }, h("div", { class: "etq" }, "Servidor (ESB)"), h("label", { for: "b" }, "Dirección base"), i, h("button", { class: "btn sec", type: "button", onclick: async () => { api.base = i.value; const t0 = performance.now(); try { const r = await fetch(api.base + "/health"); const j = await r.json(); est.textContent = `Conectado: ${j.esb} · BD ${j.bd} · ${Math.round(performance.now() - t0)} ms`; } catch (e) { est.textContent = "Sin conexión: " + e.message; } } }, "Guardar y probar conexión"), est),
    h("div", { class: "hoja" }, h("div", { class: "etq" }, "Acerca de"), h("p", { class: "pequeno" }, "Mi Caja es el Proyecto 2 (CON02) de la solución SOA del curso. No es una aplicación de ninguna entidad financiera real; los datos son ficticios. Toda comunicación pasa por el ESB con API key de aplicación y token JWT de usuario.")));
}
addEventListener("hashchange", () => api.token && render());
if ("serviceWorker" in navigator && location.protocol.startsWith("http") && !window.Capacitor) navigator.serviceWorker.register("sw.js").catch(() => {});
render();
