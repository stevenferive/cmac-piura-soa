"""Funciones adicionales del ESB: afiliacion de nuevos socios (con aprobacion), monitor en vivo de servicios y asistente virtual.
Se registran ANTES del gateway porque el gateway tiene una ruta comodin /{prefijo}."""
import os, re, sys, time, platform, json, datetime
import httpx
from fastapi import APIRouter, Request
from pydantic import BaseModel
from shared import audit, security
from shared.domain.reglas import cuota_francesa
from shared.persistence import db
from esb import gateway as gw
router = APIRouter(prefix="/esb/v1")
INICIO = time.time()
lim_chat = security.Limitador(40, 60)
lim_afi = security.Limitador(8, 60)
# ------------------------------------------------------------------ afiliacion de nuevos socios
class AfiliacionIn(BaseModel):
    dni: str; nombre: str; ingresoMensual: float; ciudad: str = ""; telefono: str = ""
@router.post("/afiliaciones")
async def solicitar_afiliacion(b: AfiliacionIn, request: Request):
    """Una persona que aun no es socia pide su afiliacion desde la app (solo API key del canal digital; no hay sesion todavia)."""
    cor = gw._nuevo(); con = gw._consumidor(request)
    if con != "CON02": return gw._rechazo(request, cor, con, 401 if not con else 403, "Solo el canal digital recibe solicitudes de afiliación")
    ip = request.client.host if request.client else "?"
    if not lim_afi.permitir("afi:" + ip): return gw._rechazo(request, cor, con, 429, "Demasiados intentos; espere un minuto", b.dni)
    audit.ctx_cor.set(cor); audit.ctx_usr.set(b.dni)
    def err(msg, st=422): return gw._sobre(False, {"mensaje": msg}, {"correlationId": cor}, st)
    if not re.fullmatch(r"\d{8}", b.dni): return err("El DNI debe tener 8 dígitos")
    nombre = " ".join(b.nombre.split())
    if not (3 <= len(nombre) <= 80): return err("Escribe tu nombre completo (3 a 80 caracteres)")
    if not (0 < b.ingresoMensual <= 1_000_000): return err("Ingreso mensual inválido")
    if b.telefono and not re.fullmatch(r"\d{9}", b.telefono): return err("El teléfono debe tener 9 dígitos")
    if db.run("SELECT 1 FROM cli_clientes WHERE dni=?", (b.dni,), one=True): return err("Ya eres socio. Ve a «Crear cuenta» con tu DNI.", 409)
    previa = db.run("SELECT * FROM seg_afiliaciones WHERE dni=? AND estado='PENDIENTE'", (b.dni,), one=True)
    if previa: return gw._sobre(True, {"afiliacionId": previa["afiliacion_id"], "estado": "PENDIENTE", "mensaje": "Tu solicitud ya está en revisión."}, {"correlationId": cor}, 200)
    n = max([int(r["afiliacion_id"].split("-")[1]) for r in db.run("SELECT afiliacion_id FROM seg_afiliaciones")] or [0]) + 1
    aid = f"AFI-{n:06d}"
    db.run("INSERT INTO seg_afiliaciones VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", (aid, b.dni, nombre, b.ciudad[:40], b.telefono, b.ingresoMensual, "PENDIENTE", None, None, None, audit._ahora(), None), commit=True)
    audit.evento("AFILIACION_SOLICITADA", "afiliacion", aid, {"dni": b.dni, "ingresoMensual": b.ingresoMensual})
    audit.registrar(cor, con, "POST", request.url.path, "AFILIACION", 201, 0, b.dni)
    return gw._sobre(True, {"afiliacionId": aid, "estado": "PENDIENTE", "mensaje": "Solicitud enviada. Un asesor la revisará."}, {"correlationId": cor}, 201)
@router.get("/afiliaciones/{dni}")
async def estado_afiliacion(dni: str, request: Request):
    cor = gw._nuevo(); con = gw._consumidor(request)
    if con != "CON02": return gw._rechazo(request, cor, con, 401 if not con else 403, "Solo el canal digital consulta afiliaciones")
    if not re.fullmatch(r"\d{8}", dni): return gw._sobre(False, {"mensaje": "DNI inválido"}, {"correlationId": cor}, 422)
    a = db.run("SELECT afiliacion_id, estado, motivo FROM seg_afiliaciones WHERE dni=? ORDER BY creado DESC", (dni,), one=True)
    if db.run("SELECT 1 FROM cli_clientes WHERE dni=?", (dni,), one=True): return gw._sobre(True, {"estado": "SOCIO", "mensaje": "Ya eres socio: crea tu cuenta."}, {"correlationId": cor}, 200)
    if not a: return gw._sobre(False, {"mensaje": "No hay una solicitud de afiliación con ese DNI"}, {"correlationId": cor}, 404)
    return gw._sobre(True, {"afiliacionId": a["afiliacion_id"], "estado": a["estado"], "motivo": a["motivo"]}, {"correlationId": cor}, 200)
@router.get("/admin/afiliaciones")
async def listar_afiliaciones(request: Request):
    con, cl, err = gw._solo_roles(request, ("asesor", "admin", "auditor"))
    if err: return err
    return gw._sobre(True, db.run("SELECT * FROM seg_afiliaciones ORDER BY creado DESC LIMIT 100"), {"consumidor": con}, 200)
class ResolverIn(BaseModel):
    aprobar: bool; motivo: str = ""
@router.post("/admin/afiliaciones/{aid}/resolver")
async def resolver_afiliacion(aid: str, b: ResolverIn, request: Request):
    con, cl, err = gw._solo_roles(request, ("asesor", "admin"))
    if err: return err
    audit.ctx_usr.set(cl["sub"])
    a = db.run("SELECT * FROM seg_afiliaciones WHERE afiliacion_id=?", (aid,), one=True)
    if not a: return gw._sobre(False, {"mensaje": "Solicitud no existe"}, {}, 404)
    if a["estado"] != "PENDIENTE": return gw._sobre(False, {"mensaje": "La solicitud ya fue resuelta"}, {}, 409)
    cid = None
    if b.aprobar:
        if db.run("SELECT 1 FROM cli_clientes WHERE dni=?", (a["dni"],), one=True): return gw._sobre(False, {"mensaje": "Ese DNI ya es socio"}, {}, 409)
        n = max([int(r["cliente_id"].split("-")[1]) for r in db.run("SELECT cliente_id FROM cli_clientes") if re.fullmatch(r"CLI-\d+", r["cliente_id"])] or [0]) + 1
        cid = f"CLI-{n:04d}"
        db.run("INSERT INTO cli_clientes VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", (cid, a["dni"], a["nombre"], "PERSONA", a["ciudad"] or "Piura", None, a["telefono"], "ACTIVO", a["ingreso_mensual"], 0, 0, 600), commit=True)
        audit.evento("CLIENTE_CREADO", "cliente", cid, {"origen": "afiliacion", "afiliacion": aid})
    db.run("UPDATE seg_afiliaciones SET estado=?, motivo=?, cliente_id=?, resuelto_por=?, resuelto=? WHERE afiliacion_id=?",
           ("APROBADA" if b.aprobar else "RECHAZADA", (b.motivo or "")[:200], cid, cl["sub"], audit._ahora(), aid), commit=True)
    audit.evento("AFILIACION_APROBADA" if b.aprobar else "AFILIACION_RECHAZADA", "afiliacion", aid, {"por": cl["sub"], "dni": a["dni"], "clienteId": cid})
    return gw._sobre(True, {"afiliacionId": aid, "estado": "APROBADA" if b.aprobar else "RECHAZADA", "clienteId": cid}, {"consumidor": con}, 200)
# ------------------------------------------------------------------ monitor en vivo
SERVICIOS = [("SRV01", "Solicitudes de Crédito", "sol_solicitudes"), ("SRV02", "Clientes y Socios", "cli_clientes"), ("SRV03", "Evaluación de Riesgo", "rsk_evaluaciones"),
             ("SRV04", "Productos y Simulación", "prd_productos"), ("SRV05", "Desembolsos", "des_desembolsos"), ("SRV06", "Notificaciones", "ntf_notificaciones")]
async def _sonda_legado():
    from esb import adaptador_legado as lg
    t0 = time.perf_counter()
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=lg._app), base_url="http://legacy", timeout=3) as c:
            r = await c.get("/wsdl")
        return r.status_code == 200, round((time.perf_counter() - t0) * 1000, 1)
    except Exception:
        return False, round((time.perf_counter() - t0) * 1000, 1)
@router.get("/admin/monitor")
async def monitor(request: Request):
    con, cl, err = gw._solo_roles(request, ("asesor", "auditor", "admin"))
    if err: return err
    ahora = datetime.datetime.now()
    filas = db.run("SELECT servicio, estado, latencia_ms, creado FROM aud_operaciones ORDER BY id DESC LIMIT 600")
    ult_min = ahora - datetime.timedelta(seconds=60)
    def en_min(f):
        try: return datetime.datetime.fromisoformat(f["creado"]) >= ult_min
        except Exception: return False
    svc = []
    leg_ok, leg_ms = await _sonda_legado()
    for cod, nombre, tabla in SERVICIOS + [("LEG01", "Core legado (SOAP/XML)", None)]:
        mias = [f for f in filas if f["servicio"] == cod]
        lat = sorted(f["latencia_ms"] for f in mias if f["latencia_ms"])
        e5 = sum(1 for f in mias if f["estado"] >= 500); e4 = sum(1 for f in mias if 400 <= f["estado"] < 500)
        if tabla:
            t0 = time.perf_counter()
            try: filas_tabla = db.run(f"SELECT COUNT(*) n FROM {tabla}", one=True)["n"]; sonda_ms = round((time.perf_counter() - t0) * 1000, 1); vivo = True
            except Exception: filas_tabla = None; sonda_ms = None; vivo = False
        else: filas_tabla = None; sonda_ms = leg_ms; vivo = leg_ok
        estado = "CAIDO" if not vivo else ("DEGRADADO" if len(mias) >= 4 and e5 / len(mias) > 0.25 else "ACTIVO")
        svc.append({"codigo": cod, "nombre": nombre, "estado": estado, "peticiones": len(mias), "ultimoMinuto": sum(1 for f in mias if en_min(f)),
                    "errores5xx": e5, "rechazos4xx": e4, "exitoPct": round(100 * (len(mias) - e5 - e4) / len(mias), 1) if mias else None,
                    "p50Ms": lat[len(lat) // 2] if lat else None, "p95Ms": lat[min(len(lat) - 1, int(len(lat) * .95))] if lat else None,
                    "sondaMs": sonda_ms, "filasTabla": filas_tabla, "ultimo": mias[0]["creado"] if mias else None})
    total = len(filas); ok = sum(1 for f in filas if f["estado"] < 400)
    t0 = time.perf_counter(); db.run("SELECT 1"); dbms = round((time.perf_counter() - t0) * 1000, 1)
    recientes = db.run("SELECT id, correlacion, consumidor, metodo, ruta, servicio, estado, latencia_ms, creado, usuario FROM aud_operaciones ORDER BY id DESC LIMIT 15")
    eventos = db.run("SELECT id, usuario, evento, entidad, entidad_id, creado FROM aud_eventos ORDER BY id DESC LIMIT 8")
    entorno = {"plataforma": "Render" if os.environ.get("RENDER") else "Local (PC)", "servicioRender": os.environ.get("RENDER_SERVICE_NAME"), "commit": (os.environ.get("RENDER_GIT_COMMIT") or "")[:7] or None,
               "python": platform.python_version(), "motorBD": db.MOTOR, "bdLatenciaMs": dbms, "activoDesdeS": int(time.time() - INICIO), "hora": audit._ahora()}
    pend = db.run("SELECT COUNT(*) n FROM seg_afiliaciones WHERE estado='PENDIENTE'", one=True)["n"]
    return gw._sobre(True, {"servicios": svc, "entorno": entorno, "global": {"peticiones": total, "exitoPct": round(100 * ok / total, 1) if total else None, "ultimoMinuto": sum(1 for f in filas if en_min(f)),
                      "afiliacionesPendientes": pend, "solicitudes": db.run("SELECT COUNT(*) n FROM sol_solicitudes", one=True)["n"], "socios": db.run("SELECT COUNT(*) n FROM cli_clientes", one=True)["n"]},
                      "recientes": recientes, "eventos": eventos,
                      "enlaces": [{"texto": "Swagger del ESB (todas las rutas)", "url": "/docs"}, {"texto": "Swagger de los servicios SRV01–SRV06", "url": "/srv/docs"}, {"texto": "WSDL del core legado", "url": "/legacy/wsdl"},
                                  {"texto": "Salud del sistema (/health)", "url": "/health"}, {"texto": "Contratos OpenAPI (JSON)", "url": "/srv/openapi.json"}]}, {"consumidor": con}, 200)
@router.get("/admin/trazas")
async def trazas_servicio(request: Request, servicio: str = "", limit: int = 60):
    con, cl, err = gw._solo_roles(request, ("asesor", "auditor", "admin"))
    if err: return err
    lim = min(max(limit, 1), 200)
    if servicio:
        if not re.fullmatch(r"[A-Z0-9]{3,12}", servicio): return gw._sobre(False, {"mensaje": "Servicio inválido"}, {}, 422)
        f = db.run("SELECT * FROM aud_operaciones WHERE servicio=? ORDER BY id DESC LIMIT ?", (servicio, lim))
    else: f = db.run("SELECT * FROM aud_operaciones ORDER BY id DESC LIMIT ?", (lim,))
    return gw._sobre(True, f, {"consumidor": con}, 200)
# ------------------------------------------------------------------ asistente virtual (reglas, sin servicios externos)
class ChatIn(BaseModel):
    mensaje: str
def _num(t):
    return [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*\.?\d*", t)]
def _responder(msg, claims):
    t = msg.lower()
    A = lambda r, s=None, a=None: {"respuesta": r, "sugerencias": s or ["Ver créditos", "Simular un crédito", "Requisitos", "Ser socio", "Estado de mi solicitud"], "acciones": a or []}
    if re.search(r"\b(hola|buenas|buenos d|buen d|hey)\b", t) and len(t) < 30:
        return A("¡Hola! Soy el asistente virtual de Mi Caja (demostración académica). Puedo contarte los créditos disponibles, simular una cuota, explicarte los requisitos o decirte cómo ser socio.")
    if re.search(r"simul|cuota|cu[aá]nto pagar|calcul", t) or (len(_num(t)) >= 1 and re.search(r"meses|mes\b|soles|s/", t)):
        n = _num(t); monto = next((x for x in n if x >= 500), None); plazo = next((x for x in n if 3 <= x <= 60 and x != monto), None)
        if monto and plazo:
            p = db.run("SELECT * FROM prd_productos WHERE tipo='CREDITO' AND vigente=1 AND monto_min<=? AND monto_max>=? AND plazo_min<=? AND plazo_max>=? ORDER BY tea LIMIT 1", (monto, monto, int(plazo), int(plazo)), one=True)
            if not p: return A(f"Con S/ {monto:,.0f} a {int(plazo)} meses no hay un producto que lo permita. Pregúntame «ver créditos» para conocer los rangos.")
            c = cuota_francesa(monto, p["tea"], int(plazo))
            return A(f"Con el producto {p['nombre']} (TEA {p['tea']} %), un crédito de S/ {monto:,.0f} a {int(plazo)} meses tendría una cuota de aproximadamente S/ {c:,.2f} al mes. Es una simulación referencial.", None, [{"texto": "Solicitar este crédito", "ir": "#/solicitar"}])
        return A("Para simular dime el monto y el plazo, por ejemplo: «simular 8000 soles a 24 meses».", ["Simular 5000 a 12 meses", "Simular 12000 a 24 meses"])
    if re.search(r"cr[eé]dito|prestamo|préstamo|producto|tea|tasa", t):
        ps = db.run("SELECT * FROM prd_productos WHERE vigente=1 ORDER BY tipo, codigo")
        lin = "; ".join(f"{p['nombre']} (TEA {p['tea']} %, S/ {p['monto_min']:,.0f} a {p['monto_max']:,.0f}, {int(p['plazo_min'])} a {int(p['plazo_max'])} meses)" for p in ps if p["tipo"] == "CREDITO") or "sin productos cargados"
        return A("Créditos de la demostración: " + lin + ".", None, [{"texto": "Solicitar un crédito", "ir": "#/solicitar"}])
    if re.search(r"requisit|necesito|documento|qu[eé] piden", t):
        return A("Requisitos de la demostración: ser socio con cuenta activa, DNI de 8 dígitos, ingreso mensual declarado y mora de hasta 30 días. El sistema evalúa tu score y la relación cuota/ingreso: aprueba solo si score ≥ 700, ratio ≤ 35 % y monto ≤ S/ 10 000; en otros casos pasa a comité.")
    if re.search(r"socio|afili|registr|cuenta|inscri", t):
        return A("Si aún no eres socio: en «Crear cuenta» pulsa «Solicitar afiliación», registra tu DNI, nombre e ingreso mensual. Un asesor la aprueba y luego creas tu cuenta con una clave segura (mínimo 10 caracteres con mayúscula, minúscula, número y símbolo).", None, [{"texto": "Solicitar afiliación", "ir": "#afiliacion"}])
    if re.search(r"estado|mi solicitud|mis cr[eé]ditos|seguimiento|d[oó]nde va", t):
        if claims and claims.get("rol") == "socio":
            s = db.run("SELECT solicitud_id, producto, monto, estado FROM sol_solicitudes WHERE cliente_id=? ORDER BY creado DESC LIMIT 3", (claims.get("cli"),))
            if not s: return A("Aún no tienes solicitudes. ¿Quieres pedir un crédito?", None, [{"texto": "Solicitar un crédito", "ir": "#/solicitar"}])
            return A("Tus últimas solicitudes: " + "; ".join(f"{x['solicitud_id']} · {x['producto']} · S/ {x['monto']:,.0f} · {x['estado'].replace('_', ' ')}" for x in s) + ".", None, [{"texto": "Ver mis créditos", "ir": "#/mis"}])
        return A("Inicia sesión en la app para ver el estado de tus solicitudes.")
    if re.search(r"clave|contrase|segur|token|fraude|phishing", t):
        return A("Seguridad: tu clave se guarda cifrada (PBKDF2), nunca se muestra y debe tener mínimo 10 caracteres con mayúscula, minúscula, número y símbolo. Nunca compartas tu clave ni códigos. Cada ingreso queda auditado.")
    if re.search(r"agencia|horario|tel[eé]fono|ubic|direcci|contacto|donde queda|sede", t):
        return A("Esta demostración no tiene los datos oficiales de agencias, horarios ni teléfonos. Consúltalos en el sitio oficial www.cajapiura.pe o en la app oficial Caja Piura.")
    if re.search(r"ahorro|cts|dep[oó]sito|plazo fijo|tarjeta|yape|transfer|pago de servicios", t):
        return A("Esta demostración solo cubre créditos (solicitud, evaluación, desembolso) y la consulta de tu posición en el core legado. Para ahorros, CTS, tarjetas, transferencias y pago de servicios usa la app y el sitio oficial de Caja Piura (www.cajapiura.pe).")
    if re.search(r"saldo|posici[oó]n|ahorros", t):
        return A("Tu posición (saldo de ahorros y créditos vigentes) se consulta al core legado en la pantalla de Inicio de la app.", None, [{"texto": "Ir a Inicio", "ir": "#/inicio"}])
    if re.search(r"gracias|chau|adi[oó]s", t): return A("¡Con gusto! Aquí estaré si necesitas algo más.")
    return A("No tengo una respuesta para eso. Puedo ayudarte con créditos, simulación de cuotas, requisitos, cómo ser socio, seguridad y el estado de tus solicitudes.")
@router.post("/asistente")
async def asistente(b: ChatIn, request: Request):
    cor = gw._nuevo(); con = gw._consumidor(request)
    if not con: return gw._rechazo(request, cor, None, 401, "API key inválida")
    ip = request.client.host if request.client else "?"
    if not lim_chat.permitir("chat:" + ip): return gw._rechazo(request, cor, con, 429, "Demasiados mensajes; espere un minuto")
    msg = (b.mensaje or "").strip()[:300]
    if not msg: return gw._sobre(False, {"mensaje": "Escribe tu consulta"}, {"correlationId": cor}, 422)
    claims = gw._claims(request)
    out = _responder(msg, claims if claims and claims.get("con") == con else None)
    audit.registrar(cor, con, "POST", request.url.path, "ASISTENTE", 200, 0, (claims or {}).get("sub"))
    return gw._sobre(True, out, {"correlationId": cor, "consumidor": con}, 200)
