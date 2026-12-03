import { ClienteESB } from "./api.js";
import { h, soles, fecha, sello, limpiar, aviso, barras, medidorClave } from "./ui.js";
import { montarBitacora } from "./bitacora.js";
import { montarChat } from "./chat.js";
const api = new ClienteESB("CON01");
const raiz = document.getElementById("raiz");
const DEMO = [["asesor1", "Asesor#2026", "Asesora de negocios", "registra solicitudes, simula, desembolsa"], ["comite1", "Comite#2026", "Comité de créditos", "decide solicitudes en comité"],
  ["auditor1", "Auditor#2026", "Auditoría interna", "solo lectura + trazas y eventos"], ["admin1", "Admin#2026", "Administrador", "además inyecta fallas en el core legado"]];
const TRANS = { EN_COMITE: ["APROBADA", "OBSERVADA", "RECHAZADA"], OBSERVADA: ["APROBADA", "RECHAZADA", "ANULADA"], APROBADA: ["DESEMBOLSADA", "ANULADA"], REGISTRADA: ["ANULADA"] };
const puede = (...roles) => api.usuario && roles.includes(api.usuario.rol);
const errMsg = (r) => (r.data && (r.data.mensaje || (typeof r.data.detail === "string" ? r.data.detail : r.data.detail && (r.data.detail.mensaje || JSON.stringify(r.data.detail))))) || "Error " + r.status;
let vista, bit, timer = null;
api.alVencer = () => { aviso("La sesión venció. Ingrese nuevamente.", "error"); location.hash = ""; render(); };
/* ---------- acceso ---------- */
function pantallaAcceso() {
  const u = h("input", { id: "u", autocomplete: "username", required: true }), c = h("input", { id: "c", type: "password", autocomplete: "current-password", required: true }), err = h("p", { class: "error-linea", role: "alert" });
  const f = h("form", { onsubmit: async (e) => { e.preventDefault(); err.textContent = ""; const r = await api.entrar(u.value.trim(), c.value); if (r.ok) { const igual = location.hash === "#/solicitudes"; location.hash = "#/solicitudes"; if (igual) render(); } else err.textContent = errMsg(r); } },
    h("div", { class: "campos" }, h("div", {}, h("label", { for: "u" }, "Usuario"), u), h("div", {}, h("label", { for: "c" }, "Clave"), c)), h("button", { class: "btn ac", type: "submit" }, "Ingresar a la mesa"), err);
  raiz.append(h("main", { class: "acceso" }, h("section", {}, h("div", { class: "marca" }, "Mesa de Créditos", h("small", {}, "Canal de Asesores de Negocios · CON01")),
    h("p", { class: "lema" }, "Cada solicitud pasa por el bus de servicios; aquí se ve cómo, paso a paso."),
    h("p", {}, "Prototipo académico del curso Arquitectura Orientada al Servicio (UTP). Todos los datos son ficticios; no es un sistema de ninguna entidad financiera."), f),
    h("section", {}, h("h2", {}, "Usuarios de demostración"), h("p", {}, "Cada rol ve y puede hacer cosas distintas (autorización en el ESB)."),
      h("div", { class: "demo-users" }, DEMO.map(([us, cl, n, d]) => h("button", { type: "button", onclick: () => { u.value = us; c.value = cl; f.requestSubmit(); } }, h("b", {}, n), h("small", {}, `${us} — ${d}`)))))));
}
/* ---------- marco ---------- */
const NAV = [["#/monitor", "Monitor en vivo", ["asesor", "auditor", "admin"]], ["#/solicitudes", "Bandeja de solicitudes", ["asesor", "auditor", "admin"]], ["#/afiliaciones", "Afiliaciones de socios", ["asesor", "auditor", "admin"]], ["#/nueva", "Nueva solicitud", ["asesor", "admin"]], ["#/socios", "Socios y legado", ["asesor", "auditor", "admin"]],
  ["#/catalogo", "Catálogo de servicios", ["asesor", "auditor", "admin"]], ["#/auditoria", "Auditoría y KPI", ["auditor", "admin"]],
  ["#/seguridad", "Seguridad y accesos", ["auditor", "admin"]], ["#/basedatos", "Base de datos", ["auditor", "admin"]]];
function marco() {
  limpiar(raiz); vista = h("main", { class: "vista", id: "vista", tabindex: "-1" }); const pie = h("footer", { class: "pie", "aria-label": "Bitácora de integración" });
  const nav = h("nav", { class: "riel", "aria-label": "Principal" }, h("div", { class: "tit" }, "Operación"), NAV.filter(n => puede(...n[2])).map(([href, t]) => h("a", { href, dataset: { href } }, t)),
    h("div", { class: "tit" }, "Sesión"), h("a", { href: "#", onclick: (e) => { e.preventDefault(); api.cerrar(); location.hash = ""; render(); } }, "Cerrar sesión"),
    h("a", { href: "#", onclick: (e) => { e.preventDefault(); pie.classList.toggle("cerrado"); } }, "Mostrar/ocultar bitácora"));
  raiz.append(h("div", { class: "marco" }, h("header", { class: "cabecera" }, h("div", { class: "marca" }, "Mesa de Créditos", h("small", {}, "Canal de Asesores · CON01")),
    h("div", { class: "quien" }, h("b", {}, api.usuario.nombre), `${api.usuario.rol} · ${api.usuario.usuario}`)), nav, vista, pie));
  bit = pie; montarBitacora(pie, api); montarChat(api, { titulo: "Asistente de la mesa", alAccion: (a) => { if (a.ir && a.ir.startsWith("#/solicitar")) location.hash = "#/nueva"; } });
}
async function render() {
  if (!api.token) { limpiar(raiz); return pantallaAcceso(); }
  if (!document.querySelector(".marco")) marco();
  if (timer) { clearInterval(timer); timer = null; }
  const [, ruta = "solicitudes", id] = (location.hash || "#/solicitudes").split("/");
  document.querySelectorAll(".riel a[data-href]").forEach(a => a.dataset.href === "#/" + ruta ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  limpiar(vista).append(h("p", { class: "vacio" }, "Cargando…"));
  const mapa = { monitor, servicio, afiliaciones, solicitudes: id ? detalle : bandeja, nueva, socios: id ? socio : socios, catalogo, auditoria, seguridad, basedatos };
  try { await (mapa[ruta] || bandeja)(id); } catch (e) { limpiar(vista).append(h("p", { class: "error-linea" }, "Error inesperado: " + e.message)); }
}
const cab = (t, sub, ...acc) => h("header", {}, h("div", {}, h("h1", {}, t), sub ? h("p", {}, sub) : null), h("div", { class: "acciones" }, acc));

/* ---------- monitor en vivo ---------- */
const ESTADO_SVC = { ACTIVO: "ok", DEGRADADO: "warn", CAIDO: "bad" };
const dur = (s) => s < 60 ? s + " s" : s < 3600 ? Math.floor(s / 60) + " min" : Math.floor(s / 3600) + " h " + Math.floor(s % 3600 / 60) + " min";
async function monitor() {
  const cont = h("div"); let pausa = false; const estado = h("span", { class: "vivo" }, "● en vivo");
  const pintar = async () => { const r = await api.get("/admin/monitor"); if (!r.ok) { limpiar(cont).append(h("p", { class: "error-linea" }, errMsg(r))); return; }
    const d = r.data, e = d.entorno, g = d.global;
    limpiar(cont).append(
      h("div", { class: "kpis" }, h("div", { class: "kpi" }, h("b", {}, g.peticiones), h("span", {}, "peticiones registradas")), h("div", { class: "kpi" }, h("b", {}, g.exitoPct == null ? "—" : g.exitoPct + " %"), h("span", {}, "tasa de éxito (< 400)")),
        h("div", { class: "kpi" }, h("b", {}, g.ultimoMinuto), h("span", {}, "peticiones en el último minuto")), h("div", { class: "kpi" }, h("b", {}, g.socios), h("span", {}, "socios en la base")),
        h("a", { class: "kpi enlace-kpi", href: "#/afiliaciones" }, h("b", {}, g.afiliacionesPendientes), h("span", {}, "afiliaciones por aprobar →"))),
      h("section", { class: "hoja" }, h("h2", {}, "Servicios del ESB (clic en uno para ver sus trazas)"), h("div", { class: "svc-rejilla" }, d.servicios.map(s => h("a", { class: "svc " + ESTADO_SVC[s.estado], href: "#/servicio/" + s.codigo },
        h("div", { class: "svc-cab" }, h("b", {}, s.codigo), h("span", { class: "luz" }, s.estado)), h("div", { class: "svc-nom" }, s.nombre),
        h("dl", {}, h("dt", {}, "Peticiones"), h("dd", {}, s.peticiones + " (" + s.ultimoMinuto + " /min)"), h("dt", {}, "Éxito"), h("dd", {}, s.exitoPct == null ? "—" : s.exitoPct + " %"), h("dt", {}, "p50 / p95"), h("dd", {}, (s.p50Ms ?? "—") + " / " + (s.p95Ms ?? "—") + " ms"),
          h("dt", {}, "Sonda"), h("dd", {}, s.sondaMs == null ? "—" : s.sondaMs + " ms"), h("dt", {}, s.filasTabla == null ? "Origen" : "Filas"), h("dd", {}, s.filasTabla == null ? "SOAP/XML" : s.filasTabla)))))),
      h("div", { class: "dos" },
        h("section", { class: "hoja" }, h("h2", {}, "Entorno donde corre"), h("dl", { class: "ficha" }, h("dt", {}, "Plataforma"), h("dd", {}, e.plataforma + (e.servicioRender ? " · " + e.servicioRender : "")), h("dt", {}, "Commit"), h("dd", { class: "num" }, e.commit || "—"),
          h("dt", {}, "Base de datos"), h("dd", {}, e.motorBD + " · " + e.bdLatenciaMs + " ms"), h("dt", {}, "Python"), h("dd", { class: "num" }, e.python), h("dt", {}, "Activo desde hace"), h("dd", {}, dur(e.activoDesdeS)), h("dt", {}, "Hora del servidor"), h("dd", {}, fecha(e.hora)))),
        h("section", { class: "hoja" }, h("h2", {}, "Accesos directos al backend"), h("p", {}, "Se abren en otra pestaña."), h("ul", { class: "enlaces" }, d.enlaces.map(l => h("li", {}, h("a", { href: l.url, target: "_blank", rel: "noopener" }, l.texto), h("small", {}, l.url)))))),
      h("section", { class: "hoja" }, h("h2", {}, "Peticiones que entran al backend (últimas 15)"), h("table", {}, h("thead", {}, h("tr", {}, ["Hora", "Usuario", "Operación", "Servicio", "HTTP", "ms"].map(t => h("th", {}, t)))),
        h("tbody", d.recientes.map(t => h("tr", { onclick: () => location.hash = "#/servicio/" + t.servicio }, h("td", {}, fecha(t.creado)), h("td", {}, t.usuario || "—"), h("td", { class: "n" }, `${t.metodo} ${t.ruta.replace("/esb/v1", "")}`), h("td", {}, h("a", { href: "#/servicio/" + t.servicio }, t.servicio)),
          h("td", { class: "n " + (t.estado >= 500 ? "bad" : t.estado >= 400 ? "warn" : "") }, t.estado), h("td", { class: "n" }, t.latencia_ms)))))),
      h("section", { class: "hoja" }, h("h2", {}, "Eventos de negocio y seguridad recientes"), h("table", {}, h("thead", {}, h("tr", {}, ["Hora", "Evento", "Usuario", "Entidad"].map(t => h("th", {}, t)))),
        h("tbody", d.eventos.map(x => h("tr", {}, h("td", {}, fecha(x.creado)), h("td", {}, x.evento), h("td", {}, x.usuario || "—"), h("td", { class: "n" }, x.entidad_id || "—")))))));
  };
  limpiar(vista).append(cab("Monitor en vivo", "Estado real de cada servicio, tasa de éxito y peticiones que entran al backend. Se actualiza cada 3 segundos.", estado,
    h("button", { class: "btn sec", type: "button", onclick: (ev) => { pausa = !pausa; ev.currentTarget.textContent = pausa ? "Reanudar" : "Pausar"; estado.textContent = pausa ? "❚❚ en pausa" : "● en vivo"; estado.classList.toggle("pausa", pausa); } }, "Pausar")), cont);
  await pintar(); timer = setInterval(() => { if (!pausa && document.getElementById("vista") && location.hash.startsWith("#/monitor")) pintar(); }, 3000);
}
async function servicio(id) {
  const r = await api.get("/admin/trazas?servicio=" + encodeURIComponent(id) + "&limit=80"); if (!r.ok) return limpiar(vista).append(cab("Sin acceso", errMsg(r)));
  const n = r.data.length, ok = r.data.filter(t => t.estado < 400).length;
  limpiar(vista).append(cab("Servicio " + id, `${n} trazas recientes · ${n ? Math.round(100 * ok / n) : 0} % con éxito`, h("a", { class: "btn sec", href: "#/monitor" }, "← Monitor"), h("a", { class: "btn sec", href: "/srv/docs", target: "_blank", rel: "noopener" }, "Swagger de servicios")),
    h("div", { class: "hoja" }, n ? h("table", {}, h("thead", {}, h("tr", {}, ["Hora", "Correlación", "Consumidor", "Usuario", "Operación", "HTTP", "ms"].map(t => h("th", {}, t)))),
      h("tbody", r.data.map(t => h("tr", {}, h("td", {}, fecha(t.creado)), h("td", { class: "n" }, t.correlacion), h("td", {}, t.consumidor), h("td", {}, t.usuario || "—"), h("td", { class: "n" }, `${t.metodo} ${t.ruta.replace("/esb/v1", "")}`), h("td", { class: "n" }, t.estado), h("td", { class: "n" }, t.latencia_ms))))) : h("p", { class: "vacio" }, "Este servicio aún no recibió peticiones.")));
}
/* ---------- afiliaciones de socios ---------- */
async function afiliaciones() {
  const r = await api.get("/admin/afiliaciones"); if (!r.ok) return limpiar(vista).append(h("p", { class: "error-linea" }, errMsg(r)));
  const resolver = async (a, aprobar) => { const x = await api.post(`/admin/afiliaciones/${a.afiliacion_id}/resolver`, { aprobar, motivo: aprobar ? "Documentos verificados" : "No cumple requisitos" }); aviso(x.ok ? (aprobar ? `Aprobada: socio ${x.data.clienteId}` : "Solicitud rechazada") : errMsg(x), x.ok ? "info" : "error"); render(); };
  const pend = r.data.filter(a => a.estado === "PENDIENTE").length;
  limpiar(vista).append(cab("Afiliaciones de socios", `${pend} pendientes · una persona se afilia desde la app y un asesor la aprueba; recién ahí puede crear su cuenta`, h("button", { class: "btn sec", type: "button", onclick: render }, "Actualizar")),
    h("div", { class: "hoja" }, r.data.length ? h("table", {}, h("thead", {}, h("tr", {}, ["Solicitud", "DNI", "Nombre", "Ciudad", "Ingreso", "Estado", "Socio", "Acción"].map((t, i) => h("th", { class: i === 4 ? "n" : "" }, t)))),
      h("tbody", r.data.map(a => h("tr", {}, h("td", { class: "n" }, a.afiliacion_id), h("td", { class: "n" }, a.dni), h("td", {}, a.nombre), h("td", {}, a.ciudad || "—"), h("td", { class: "n" }, soles(a.ingreso_mensual)), h("td", {}, sello(a.estado)), h("td", { class: "n" }, a.cliente_id || "—"),
        h("td", {}, a.estado === "PENDIENTE" && puede("asesor", "admin") ? [h("button", { class: "mini", type: "button", onclick: () => resolver(a, true) }, "Aprobar"), h("button", { class: "mini", type: "button", onclick: () => resolver(a, false) }, "Rechazar")] : (a.resuelto_por || "—"))))))
      : h("p", { class: "vacio" }, "Aún no hay solicitudes. Pide la afiliación desde la app (Crear cuenta → Solicitar afiliación).")));
}
/* ---------- bandeja ---------- */
async function bandeja() {
  const r = await api.get("/solicitudes"); if (!r.ok) return limpiar(vista).append(h("p", { class: "error-linea" }, errMsg(r)));
  let filtro = "";
  const sel = h("select", { "aria-label": "Filtrar por estado", onchange: (e) => { filtro = e.target.value; pintar(); } }, h("option", { value: "" }, "Todos los estados"), ["REGISTRADA", "EN_COMITE", "APROBADA", "RECHAZADA", "OBSERVADA", "DESEMBOLSADA", "ANULADA"].map(s => h("option", { value: s }, s.replace("_", " "))));
  const cuerpo = h("tbody");
  const pintar = () => { limpiar(cuerpo); const f = r.data.filter(s => !filtro || s.estado === filtro); if (!f.length) cuerpo.append(h("tr", {}, h("td", { colspan: 8 }, h("div", { class: "vacio" }, "Sin solicitudes en este estado.")))); 
    f.forEach(s => cuerpo.append(h("tr", { onclick: () => location.hash = "#/solicitudes/" + s.solicitudId }, h("td", { class: "n" }, h("a", { href: "#/solicitudes/" + s.solicitudId }, s.solicitudId)), h("td", {}, s.clienteId), h("td", {}, s.producto), h("td", { class: "n" }, soles(s.monto)),
      h("td", { class: "n" }, s.plazoMeses + " m"), h("td", { class: "n" }, soles(s.cuota)), h("td", {}, sello(s.estado)), h("td", {}, h("span", { class: "insignia" }, s.origen))))); };
  limpiar(vista).append(cab("Bandeja de solicitudes", `${r.data.length} registradas · datos servidos por SRV01 vía ESB`, h("div", {}, sel)),
    h("div", { class: "hoja" }, h("table", {}, h("thead", {}, h("tr", {}, ["Solicitud", "Socio", "Producto", "Monto", "Plazo", "Cuota", "Estado", "Origen"].map((t, i) => h("th", { class: [3, 4, 5].includes(i) ? "n" : "" }, t)))), cuerpo))); pintar();
}
/* ---------- detalle ---------- */
async function detalle(id) {
  const r = await api.get("/solicitudes/" + id); if (!r.ok) return limpiar(vista).append(cab("Solicitud no disponible", errMsg(r)), h("a", { href: "#/solicitudes" }, "← Volver a la bandeja"));
  const s = r.data, acc = h("div", { class: "acciones" });
  const cambiar = async (est) => { const x = await api.patch(`/solicitudes/${id}/estado`, { estado: est, motivo: `Decisión de ${api.usuario.usuario}` }); aviso(x.ok ? `Solicitud ${est.toLowerCase()}` : errMsg(x), x.ok ? "info" : "error"); render(); };
  if (puede("asesor", "admin")) {
    (TRANS[s.estado] || []).filter(e => e !== "DESEMBOLSADA").forEach(e => acc.append(h("button", { class: "btn sec", type: "button", onclick: () => cambiar(e) }, { APROBADA: "Aprobar", RECHAZADA: "Rechazar", OBSERVADA: "Observar", ANULADA: "Anular" }[e])));
    if (s.estado === "APROBADA") acc.append(h("button", { class: "btn ac", type: "button", onclick: async () => { const cta = "AHO-" + String(Math.floor(Math.random() * 9e6 + 1e6)); const x = await api.post("/desembolsos", { solicitudId: id, cuentaDestino: cta }); aviso(x.ok ? `Desembolso ${x.data.operacion} ejecutado` : errMsg(x), x.ok ? "info" : "error"); render(); } }, "Desembolsar"));
  }
  const d = await api.get("/desembolsos?solicitudId=" + id), n = await api.get("/notificaciones?solicitudId=" + id);
  limpiar(vista).append(cab(s.solicitudId, `Registrada ${fecha(s.creado)} desde ${s.origen} (${s.canal})`, acc, h("a", { class: "btn sec", href: "#/solicitudes" }, "Volver")),
    h("div", { class: "dos" }, h("section", { class: "hoja" }, h("h2", {}, "Condiciones"), h("dl", { class: "ficha" }, h("dt", {}, "Estado"), h("dd", {}, sello(s.estado)), h("dt", {}, "Socio"), h("dd", {}, h("a", { href: "#/socios/" + s.clienteId }, s.clienteId)),
      h("dt", {}, "Producto"), h("dd", {}, s.producto), h("dt", {}, "Monto"), h("dd", { class: "num" }, soles(s.monto)), h("dt", {}, "Plazo"), h("dd", {}, s.plazoMeses + " meses"), h("dt", {}, "TEA"), h("dd", { class: "num" }, s.tea + " %"),
      h("dt", {}, "Cuota mensual"), h("dd", { class: "num" }, soles(s.cuota)), h("dt", {}, "Asesor"), h("dd", {}, s.asesorId || "—"), h("dt", {}, "Motivo"), h("dd", {}, s.motivo || "—"))),
      h("section", { class: "hoja" }, h("h2", {}, "Evaluación de riesgo (SRV03)"), h("dl", { class: "ficha" }, h("dt", {}, "Score buró"), h("dd", { class: "num" }, s.score ?? "—"), h("dt", {}, "Cuota / ingreso"), h("dd", { class: "num" }, s.ratioCuotaIngreso != null ? (s.ratioCuotaIngreso * 100).toFixed(1) + " %" : "—")),
        h("p", {}, "Regla: aprobar si score ≥ 700, ratio ≤ 35 % y monto ≤ S/ 10,000; rechazar si score < 500 o ratio > 50 %; en otro caso pasa a comité."))),
    h("section", { class: "hoja" }, h("h2", {}, "Rastro de la solicitud"), h("table", {}, h("thead", {}, h("tr", {}, ["Servicio", "Registro", "Estado", "Fecha"].map(t => h("th", {}, t)))), h("tbody",
      (d.ok ? d.data : []).map(x => h("tr", {}, h("td", {}, "SRV05 Desembolso"), h("td", { class: "n" }, x.operacion), h("td", {}, sello(x.estado)), h("td", {}, fecha(x.creado)))),
      (n.ok ? n.data : []).map(x => h("tr", {}, h("td", {}, "SRV06 Notificación"), h("td", {}, x.evento), h("td", {}, x.estado), h("td", {}, fecha(x.creado))))))));
}
/* ---------- nueva solicitud ---------- */
async function nueva() {
  const [cl, pr] = await Promise.all([api.get("/clientes"), api.get("/productos?tipo=CREDITO")]); if (!cl.ok || !pr.ok) return limpiar(vista).append(h("p", { class: "error-linea" }, errMsg(cl.ok ? pr : cl)));
  const sc = h("select", { id: "n-cl" }, cl.data.map(c => h("option", { value: c.clienteId }, `${c.clienteId} · ${c.nombre}`))), sp = h("select", { id: "n-pr" }, pr.data.map(p => h("option", { value: p.codigo }, `${p.codigo} · ${p.nombre}`)));
  const mo = h("input", { id: "n-mo", type: "number", min: 500, step: 100, value: 8000 }), pl = h("input", { id: "n-pl", type: "number", min: 3, max: 60, value: 24 });
  const sim = h("div", { id: "sim" }, h("p", { class: "vacio" }, "Simule antes de registrar.")), res = h("div", { id: "res" }); const body = () => ({ monto: +mo.value, plazoMeses: +pl.value });
  const simular = async () => { const r = await api.post("/productos/simulaciones", { codigo: sp.value, ...body() }); limpiar(sim).append(r.ok ? h("dl", { class: "ficha" }, h("dt", {}, "Cuota mensual"), h("dd", { class: "num" }, soles(r.data.cuota)), h("dt", {}, "TEA"), h("dd", { class: "num" }, r.data.tea + " %"), h("dt", {}, "Total a pagar"), h("dd", { class: "num" }, soles(r.data.totalPagar ?? r.data.cuota * pl.value))) : h("p", { class: "error-linea" }, errMsg(r))); };
  const reg = h("button", { class: "btn ac", type: "button", id: "n-reg", onclick: async (e) => { const btn = e.currentTarget; btn.disabled = true; const r = await api.post("/solicitudes", { clienteId: sc.value, producto: sp.value, ...body() }); btn.disabled = false; limpiar(res);
    if (!r.ok) return res.append(h("div", { class: "dictamen" }, h("p", { class: "error-linea" }, errMsg(r) + (r.data.detail && r.data.detail.motivos ? ": " + r.data.detail.motivos.join(", ") : ""))));
    const s = r.data; res.append(h("div", { class: "dictamen" }, h("h2", {}, "Dictamen ", sello(s.estado)), h("p", {}, s.motivo), h("p", { class: "num" }, `${s.solicitudId} · score ${s.score} · cuota/ingreso ${(s.ratioCuotaIngreso * 100).toFixed(1)} % · ${soles(s.cuota)} por mes`),
      h("h3", {}, "Cómo lo resolvió la orquestación (SRV01)"), h("ol", { class: "pasos" }, h("li", {}, "SRV02 valida al socio", h("small", {}, "Estado activo y mora ≤ 30 días")), h("li", {}, "SRV04 simula el crédito", h("small", {}, `Cuota ${soles(s.cuota)} · TEA ${s.tea} %`)),
        h("li", {}, "SRV01 registra la solicitud", h("small", {}, s.solicitudId)), h("li", {}, "SRV03 evalúa el riesgo", h("small", {}, `Evaluación ${s.evaluacionId}`)), h("li", {}, "SRV06 notifica al socio", h("small", {}, "Aviso simulado por correo"))),
      h("p", {}, h("a", { href: "#/solicitudes/" + s.solicitudId }, "Abrir la solicitud →"), " · Abra la bitácora inferior: la petición es una sola, el ESB y SRV01 hacen el resto."))); } }, "Registrar solicitud");
  limpiar(vista).append(cab("Nueva solicitud", "El asesor envía una sola petición; la orquestación ocurre detrás del ESB"), h("div", { class: "dos" }, h("section", { class: "hoja" }, h("h2", {}, "Datos"), h("div", { class: "campos" },
    h("div", {}, h("label", { for: "n-cl" }, "Socio"), sc), h("div", {}, h("label", { for: "n-pr" }, "Producto"), sp), h("div", {}, h("label", { for: "n-mo" }, "Monto (S/)"), mo), h("div", {}, h("label", { for: "n-pl" }, "Plazo (meses)"), pl)),
    h("div", { class: "acciones" }, h("button", { class: "btn sec", type: "button", id: "n-sim", onclick: simular }, "Simular"), " ", reg)), h("section", { class: "hoja" }, h("h2", {}, "Simulación (SRV04)"), sim)), res);
}
/* ---------- socios + legado ---------- */
async function socios() {
  const r = await api.get("/clientes"); if (!r.ok) return limpiar(vista).append(h("p", { class: "error-linea" }, errMsg(r)));
  limpiar(vista).append(cab("Socios", "Maestro de clientes (SRV02)"), h("div", { class: "hoja" }, h("table", {}, h("thead", {}, h("tr", {}, ["Código", "Nombre", "Tipo", "Ciudad", "Estado"].map(t => h("th", {}, t)))),
    h("tbody", r.data.map(c => h("tr", {}, h("td", { class: "n" }, h("a", { href: "#/socios/" + c.clienteId }, c.clienteId)), h("td", {}, c.nombre), h("td", {}, c.tipo), h("td", {}, c.ciudad), h("td", {}, sello(c.estado))))))));
}
async function socio(id) {
  const r = await api.get("/clientes/" + id); if (!r.ok) return limpiar(vista).append(cab("Socio no encontrado", errMsg(r)));
  const c = r.data, lg = h("div", { id: "legado" }, h("p", { class: "vacio" }, "Consultando el core legado…"));
  limpiar(vista).append(cab(c.nombre, `${c.clienteId} · DNI ${c.dni}`, h("a", { class: "btn sec", href: "#/socios" }, "Volver")), h("div", { class: "dos" },
    h("section", { class: "hoja" }, h("h2", {}, "Ficha (SRV02, modelo canónico)"), h("dl", { class: "ficha" }, h("dt", {}, "Estado"), h("dd", {}, sello(c.estado)), h("dt", {}, "Ingreso mensual"), h("dd", { class: "num" }, soles(c.ingresoMensual)),
      h("dt", {}, "Deuda mensual"), h("dd", { class: "num" }, soles(c.deudaMensual)), h("dt", {}, "Mora"), h("dd", { class: "num" }, c.moraDias + " días"), h("dt", {}, "Score buró"), h("dd", { class: "num" }, c.scoreBuro))),
    h("section", { class: "hoja" }, h("h2", {}, "Posición en el core legado"), h("p", {}, "El ESB convierte JSON → SOAP/XML, llama al core heredado y devuelve JSON."), lg)));
  const l = await api.get("/legado/posicion/" + c.dni); limpiar(lg);
  if (!l.ok) return lg.append(h("p", { class: "error-linea" }, errMsg(l)));
  const o = l.data.origen; lg.append(o.degradado ? h("div", { class: "aviso-leg" }, h("b", {}, "Dato degradado. "), o.aviso) : null, h("dl", { class: "ficha" }, h("dt", {}, "Agencia"), h("dd", {}, l.data.agencia), h("dt", {}, "Saldo de ahorros"), h("dd", { class: "num" }, soles(l.data.saldoAhorros)),
    h("dt", {}, "Créditos vigentes"), h("dd", { class: "num" }, l.data.creditosVigentes), h("dt", {}, "Mora máxima"), h("dd", { class: "num" }, l.data.diasMoraMax + " días"),
    h("dt", {}, "Fuente"), h("dd", {}, o.fuente, h("span", { class: "insignia" }, `${o.intentos} intento(s)`), h("span", { class: "insignia" }, o.protocolo))));
}
/* ---------- catalogo ---------- */
async function catalogo() {
  const r = await api.get("/catalogo"); if (!r.ok) return limpiar(vista).append(h("p", { class: "error-linea" }, errMsg(r)));
  limpiar(vista).append(cab("Catálogo de servicios", "Registro de servicios del ESB (análogo a UDDI): qué existe, versión, contrato y quién puede consumirlo"), h("div", { class: "hoja" }, h("table", {}, h("thead", {}, h("tr", {}, ["Código", "Servicio", "Ver.", "Tipo", "Endpoint ESB", "Protocolo", "Consumidores"].map(t => h("th", {}, t)))),
    h("tbody", r.data.map(s => h("tr", {}, h("td", { class: "n" }, s.codigo), h("td", {}, h("b", {}, s.nombre), h("br"), s.descripcion), h("td", { class: "n" }, s.version), h("td", {}, s.tipo), h("td", { class: "n" }, s.endpointEsb), h("td", {}, s.protocolo),
      h("td", {}, Object.entries(s.consumidores).map(([k, v]) => h("div", {}, h("b", {}, k), " ", v.join(", "))))))))));
}
/* ---------- auditoria ---------- */
async function auditoria() {
  const [rs, tr, ev] = await Promise.all([api.get("/auditoria/resumen"), api.get("/auditoria/trazas?limit=40"), api.get("/auditoria/eventos?limit=40")]);
  if (!rs.ok) return limpiar(vista).append(h("p", { class: "error-linea" }, errMsg(rs)));
  const k = rs.data, par = (o) => Object.entries(o).sort((a, b) => b[1] - a[1]);
  const falla = puede("admin") ? h("section", { class: "hoja" }, h("h2", {}, "Prueba de resiliencia del core legado"), h("p", {}, "Inyecta fallas en el core simulado para demostrar reintento con espera creciente y degradación controlada."),
    h("div", { class: "acciones" }, [1, 2, 6].map(n => h("button", { class: "btn sec", type: "button", onclick: async () => { const x = await api.post("/admin/legado/falla", { fallos: n }); aviso(x.ok ? `Se inyectarán ${n} fallo(s). Consulte un socio para verlo.` : errMsg(x), x.ok ? "info" : "error"); } }, `Inyectar ${n} falla(s)`)), " ", h("button", { class: "btn", type: "button", onclick: async () => { await api.post("/admin/legado/falla", { fallos: 0 }); aviso("Core legado restablecido"); } }, "Restablecer"))) : null;
  limpiar(vista).append(cab("Auditoría y KPI", `Motor de BD: ${k.motorBD} · fuente: aud_operaciones y aud_eventos`, h("button", { class: "btn sec", type: "button", onclick: render }, "Actualizar")),
    h("div", { class: "kpis" }, h("div", { class: "kpi" }, h("b", {}, k.peticiones), h("span", {}, "peticiones al ESB")), h("div", { class: "kpi" }, h("b", {}, k.p50Ms ?? "—"), h("span", {}, "latencia p50 (ms)")), h("div", { class: "kpi" }, h("b", {}, k.p95Ms ?? "—"), h("span", {}, "latencia p95 (ms)")),
      h("div", { class: "kpi" }, h("b", {}, Object.values(k.eventosNegocio).reduce((a, b) => a + b, 0)), h("span", {}, "eventos de negocio"))),
    h("div", { class: "dos" }, h("section", { class: "hoja" }, h("h2", {}, "Peticiones por servicio"), barras(par(k.porServicio))), h("section", { class: "hoja" }, h("h2", {}, "Solicitudes por estado"), barras(par(k.solicitudesPorEstado), { clase: "v" }))), falla,
    h("section", { class: "hoja" }, h("h2", {}, "Eventos de negocio (quién hizo qué)"), h("table", {}, h("thead", {}, h("tr", {}, ["Fecha", "Evento", "Usuario", "Entidad", "Correlación"].map(t => h("th", {}, t)))), h("tbody", ev.data.slice(0, 15).map(e => h("tr", {}, h("td", {}, fecha(e.creado)), h("td", {}, e.evento), h("td", {}, e.usuario || "—"), h("td", { class: "n" }, e.entidad_id), h("td", { class: "n" }, e.correlacion || "—")))))),
    h("section", { class: "hoja" }, h("h2", {}, "Trazas técnicas del ESB (incluye rechazos 401/403)"), h("table", {}, h("thead", {}, h("tr", {}, ["Fecha", "Consumidor", "Operación", "Servicio", "HTTP", "ms"].map(t => h("th", {}, t)))), h("tbody", tr.data.slice(0, 20).map(t => h("tr", {}, h("td", {}, fecha(t.creado)), h("td", {}, t.consumidor), h("td", { class: "n" }, `${t.metodo} ${t.ruta.replace("/esb/v1", "")}`), h("td", {}, t.servicio), h("td", { class: "n" }, t.estado), h("td", { class: "n" }, t.latencia_ms)))))));
}

/* ---------- seguridad y accesos ---------- */
const SI = (a) => a.length ? h("span", { class: "si" }, a.join(" · ")) : h("span", { class: "no" }, "—");
async function seguridad() {
  const [us, pe, ev, po] = await Promise.all([api.get("/admin/usuarios"), api.get("/admin/permisos"), api.get("/auditoria/eventos?limit=200"), api.get("/auth/politica")]);
  if (!us.ok) return limpiar(vista).append(h("p", { class: "error-linea" }, errMsg(us)));
  const accesos = ev.data.filter(e => /^(LOGIN|ACCESO|USUARIO|REGISTRO)/.test(e.evento)).slice(0, 25), det = (e) => { try { const d = JSON.parse(e.detalle || "{}"); return Object.entries(d).map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(", ") : v}`).join(" · "); } catch { return ""; } };
  const f = { usuario: h("input", { id: "nu", autocomplete: "off", placeholder: "ej. asesor.piura" }), nombre: h("input", { id: "nn", placeholder: "Nombre completo" }), clave: h("input", { id: "nc", type: "password", autocomplete: "new-password" }), rol: h("select", { id: "nr" }, h("option", { value: "asesor" }, "asesor"), h("option", { value: "auditor" }, "auditor")) }, msg = h("p", { class: "error-linea", role: "alert" });
  const crear = puede("admin") ? h("section", { class: "hoja" }, h("h2", {}, "Crear usuario interno"), h("div", { class: "campos" }, h("div", {}, h("label", { for: "nu" }, "Usuario"), f.usuario), h("div", {}, h("label", { for: "nn" }, "Nombre"), f.nombre), h("div", {}, h("label", { for: "nr" }, "Rol"), f.rol), h("div", {}, h("label", { for: "nc" }, "Clave"), f.clave, medidorClave(f.clave))),
    h("button", { class: "btn ac", type: "button", onclick: async () => { msg.textContent = ""; const r = await api.post("/admin/usuarios", { usuario: f.usuario.value.trim(), nombre: f.nombre.value.trim(), clave: f.clave.value, rol: f.rol.value });
      if (r.ok) { aviso("Usuario creado: " + r.data.usuario); render(); } else msg.textContent = errMsg(r) + (r.data.incumple ? ": " + r.data.incumple.join(", ") : ""); } }, "Crear usuario"), msg) : null;
  limpiar(vista).append(cab("Seguridad y accesos", "Quién tiene cuenta, con qué permisos y qué pasó al entrar. Las claves se guardan solo como hash (PBKDF2-SHA256); aquí nunca se ven.", h("button", { class: "btn sec", type: "button", onclick: render }, "Actualizar")),
    h("section", { class: "hoja" }, h("h2", {}, "Política de contraseña"), h("p", {}, "Se valida en el servidor. Del intento solo se registra la longitud, nunca la clave."), h("ul", { class: "reglas" }, po.data.reglas.map(r => h("li", { class: "ok" }, r)))),
    h("section", { class: "hoja" }, h("h2", {}, `Cuentas (${us.data.length})`), h("table", {}, h("thead", {}, h("tr", {}, ["Usuario", "Nombre", "Rol", "Canal", "Algoritmo", "Último acceso", "OK", "Fallidos", "Estado"].map((t, i) => h("th", { class: i > 5 && i < 8 ? "n" : "" }, t)))),
      h("tbody", us.data.map(u => h("tr", {}, h("td", { class: "n" }, u.usuario), h("td", {}, u.nombre), h("td", {}, h("span", { class: "insignia" }, u.rol)), h("td", {}, u.canal), h("td", { class: "mono-celda" }, `${u.algoritmo} · ${u.iteraciones} it.`), h("td", {}, u.ultimoAcceso ? fecha(u.ultimoAcceso) : "—"), h("td", { class: "n" }, u.accesosOk), h("td", { class: "n" }, u.intentosFallidos),
        h("td", {}, sello(u.activo ? "ACTIVO" : "SUSPENDIDO"), puede("admin") && u.usuario !== api.usuario.usuario ? h("button", { class: "mini", type: "button", onclick: async () => { const r = await api.post(`/admin/usuarios/${u.usuario}/estado`, { activo: !u.activo }); aviso(r.ok ? (u.activo ? "Cuenta desactivada" : "Cuenta activada") : errMsg(r), r.ok ? "info" : "error"); render(); } }, u.activo ? "Desactivar" : "Activar") : null)))))), crear,
    h("section", { class: "hoja" }, h("h2", {}, "Matriz de permisos por rol"), h("p", {}, "Métodos HTTP permitidos por ruta del ESB (se aplican en el gateway)."), h("table", { class: "matriz" }, h("thead", {}, h("tr", {}, ["Ruta", "Servicio", "asesor", "auditor", "admin", "socio"].map(t => h("th", {}, t)))),
      h("tbody", pe.data.map(r => h("tr", {}, h("td", { class: "n" }, r.ruta), h("td", {}, r.servicio), h("td", {}, SI(r.asesor)), h("td", {}, SI(r.auditor)), h("td", {}, SI(r.admin)), h("td", {}, SI(r.socio))))))),
    h("section", { class: "hoja" }, h("h2", {}, "Accesos y cambios recientes"), h("table", {}, h("thead", {}, h("tr", {}, ["Fecha", "Evento", "Usuario", "Detalle"].map(t => h("th", {}, t)))),
      h("tbody", accesos.map(e => h("tr", {}, h("td", {}, fecha(e.creado)), h("td", {}, e.evento), h("td", { class: "n" }, e.usuario || "—"), h("td", { class: "mono-celda" }, det(e))))))));
}
/* ---------- explorador de base de datos ---------- */
async function basedatos() {
  const r = await api.get("/admin/bd/resumen"); if (!r.ok) return limpiar(vista).append(h("p", { class: "error-linea" }, errMsg(r)));
  const celda = (v) => v === null || v === undefined ? "—" : String(v).length > 60 ? String(v).slice(0, 60) + "…" : String(v);
  limpiar(vista).append(cab("Base de datos", `Motor: ${r.data.motor}. Solo lectura. Una base física, separada en tres dominios lógicos por prefijo de tabla.`, h("button", { class: "btn sec", type: "button", onclick: render }, "Actualizar")),
    ...r.data.dominios.map(d => h("section", { class: "grupo" }, h("h2", {}, d.dominio), h("p", {}, d.descripcion), d.tablas.map(t => { const cols = t.ultimas[0] ? Object.keys(t.ultimas[0]) : [];
      return h("details", { class: "tabla" }, h("summary", {}, t.tabla, h("span", {}, t.filas + " filas")), h("div", { class: "interior" }, t.ultimas.length ? h("table", {}, h("thead", {}, h("tr", {}, cols.map(c => h("th", {}, c)))), h("tbody", t.ultimas.map(f => h("tr", {}, cols.map(c => h("td", { class: "mono-celda" }, celda(f[c])))))) ) : h("p", { class: "vacio" }, "Sin filas."))); }))));
}
addEventListener("hashchange", () => api.token && render());
render();
