"""ESB-CMAC: autenticacion (API key de aplicacion + JWT de usuario), autorizacion por rol, enrutamiento, transformacion,
correlacion, auditoria, limitacion de tasa y adaptador del core legado."""
import json, re, time, uuid, pathlib, yaml, httpx
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from shared import audit, security
from shared.persistence import db
from esb import transformaciones as T, catalogo, adaptador_legado as legado
CFG = yaml.safe_load((pathlib.Path(__file__).resolve().parents[1] / "esb-config" / "routes.yaml").read_text(encoding="utf-8"))
_services_app = None
def set_services(app): global _services_app; _services_app = app
router = APIRouter(prefix="/esb/v1")
import os
lim_login = security.Limitador(int(os.environ.get("SOA_LOGIN_MAX", "5")), 60)
lim_api = security.Limitador(int(os.environ.get("SOA_RATE_LIMIT", "600")), 60)
_DUMMY = security.hash_clave("x")        # igualar tiempos cuando el usuario no existe (evita enumeracion)
def _sobre(ok, data, meta, status):
    return JSONResponse({"ok": ok, "data": data, "meta": meta}, status_code=status)
def _nuevo():
    return "COR-" + uuid.uuid4().hex[:10].upper()
def _consumidor(request):
    key = request.headers.get("x-api-key")
    return next((k for k, v in CFG["consumidores"].items() if v["api_key"] == key), None)
def _claims(request):
    h = request.headers.get("authorization", "")
    return security.validar_token(h[7:]) if h.lower().startswith("bearer ") else None
def _rechazo(request, cor, con, status, msg, usuario=None, extra=None):
    """Toda peticion rechazada tambien se audita (incluye 401)."""
    audit.registrar(cor, con or "?", request.method, request.url.path, (extra or {}).get("servicio", "-"), status, 0, usuario)
    if status in (401, 403, 429) and not request.url.path.endswith("/auth/login"):     # que permiso pidio y por que se le nego
        audit.ctx_cor.set(cor); audit.ctx_usr.set(usuario)
        audit.evento({401: "ACCESO_NO_AUTENTICADO", 403: "ACCESO_DENEGADO", 429: "ACCESO_LIMITADO"}[status], "ruta", request.url.path,
                     {"metodo": request.method, "consumidor": con, "motivo": msg})
    return _sobre(False, {"mensaje": msg}, {"correlationId": cor, "consumidor": con} | (extra or {}), status)
def _autenticar(request, cor, requiere_token=True):
    """Devuelve (con, claims, error_response)."""
    con = _consumidor(request)
    if not con: return None, None, _rechazo(request, cor, None, 401, "API key inválida")
    cl = _claims(request)
    if requiere_token:
        if not cl: return con, None, _rechazo(request, cor, con, 401, "Token de usuario requerido o inválido/expirado")
        if cl.get("con") != con: return con, cl, _rechazo(request, cor, con, 403, "El token no corresponde a este consumidor", cl.get("sub"))
        if not lim_api.permitir(f"{con}:{cl.get('sub')}"): return con, cl, _rechazo(request, cor, con, 429, "Demasiadas peticiones; intente en un minuto", cl.get("sub"))
    return con, cl, None
def _solo_roles(request, roles):
    cor = _nuevo(); con, cl, err = _autenticar(request, cor)
    if err: return None, None, err
    if cl["rol"] not in roles: return con, cl, _rechazo(request, cor, con, 403, f"Se requiere rol {' o '.join(roles)}", cl["sub"])
    return con, cl, None
class LoginIn(BaseModel):
    usuario: str; clave: str
@router.post("/auth/login")
async def login(b: LoginIn, request: Request):
    cor = _nuevo(); con = _consumidor(request)
    if not con: return _rechazo(request, cor, None, 401, "API key inválida")
    ip = request.client.host if request.client else "?"
    if not lim_login.permitir(f"{ip}:{b.usuario}"): return _rechazo(request, cor, con, 429, "Demasiados intentos de acceso; espere un minuto", b.usuario)
    u = db.run("SELECT * FROM seg_usuarios WHERE usuario=? AND activo=1", (b.usuario,), one=True)
    ok = security.verificar_clave(b.clave, u["clave_hash"] if u else _DUMMY) and u is not None and u["consumidor"] == con
    audit.ctx_cor.set(cor); audit.ctx_usr.set(b.usuario)
    if not ok:
        audit.evento("LOGIN_FALLIDO", "usuario", b.usuario, {"consumidor": con, "ip": ip, "motivo": "usuario inexistente/inactivo/canal distinto" if not u else "clave incorrecta"})
        return _rechazo(request, cor, con, 401, "Usuario o clave incorrectos", b.usuario)
    tok = security.emitir_token({"sub": u["usuario"], "rol": u["rol"], "con": con, "cli": u["cliente_id"], "nom": u["nombre"]})
    audit.evento("LOGIN_OK", "usuario", u["usuario"], {"rol": u["rol"], "consumidor": con, "ip": ip, "agente": (request.headers.get("user-agent") or "")[:110]})
    audit.registrar(cor, con, "POST", request.url.path, "AUTH", 200, 0, u["usuario"])
    return _sobre(True, {"token": tok, "tipo": "Bearer", "expiraEnSeg": security.TTL,
                         "usuario": {"usuario": u["usuario"], "nombre": u["nombre"], "rol": u["rol"], "clienteId": u["cliente_id"]}},
                  {"correlationId": cor, "consumidor": con}, 200)
@router.get("/auth/me")
async def me(request: Request):
    cor = _nuevo(); con, cl, err = _autenticar(request, cor)
    if err: return err
    return _sobre(True, {"usuario": cl["sub"], "rol": cl["rol"], "consumidor": cl["con"], "clienteId": cl.get("cli"), "nombre": cl.get("nom"), "expira": cl["exp"]}, {"correlationId": cor}, 200)

@router.get("/auth/politica")
async def politica(request: Request):
    con = _consumidor(request)
    if not con: return _rechazo(request, _nuevo(), None, 401, "API key inválida")
    return _sobre(True, security.POLITICA, {"consumidor": con}, 200)
class RegistroIn(BaseModel):
    dni: str; clave: str
@router.post("/auth/registro")
async def registro_socio(b: RegistroIn, request: Request):
    """Autoregistro del socio en el canal digital: el DNI debe existir en el maestro de clientes (SRV02) y aun no tener cuenta."""
    cor = _nuevo(); con = _consumidor(request)
    if not con: return _rechazo(request, cor, None, 401, "API key inválida")
    if con != "CON02": return _rechazo(request, cor, con, 403, "El autoregistro solo existe en el canal digital")
    ip = request.client.host if request.client else "?"
    if not lim_login.permitir(f"reg:{ip}"): return _rechazo(request, cor, con, 429, "Demasiados intentos; espere un minuto", b.dni)
    audit.ctx_cor.set(cor); audit.ctx_usr.set(b.dni)
    if not re.fullmatch(r"\d{8}", b.dni): return _sobre(False, {"mensaje": "El DNI debe tener 8 dígitos"}, {"correlationId": cor}, 422)
    errores = security.validar_politica(b.clave, b.dni)
    if errores:
        audit.evento("REGISTRO_RECHAZADO", "usuario", b.dni, {"longitudClave": len(b.clave), "incumple": errores})
        return _sobre(False, {"mensaje": "La clave no cumple la política", "incumple": errores}, {"correlationId": cor}, 422)
    c = db.run("SELECT * FROM cli_clientes WHERE dni=?", (b.dni,), one=True)
    if not c: return _sobre(False, {"mensaje": "No existe un socio con ese DNI"}, {"correlationId": cor}, 404)
    if db.run("SELECT 1 FROM seg_usuarios WHERE usuario=?", (b.dni,), one=True): return _sobre(False, {"mensaje": "Ese DNI ya tiene una cuenta"}, {"correlationId": cor}, 409)
    db.run("INSERT INTO seg_usuarios VALUES(?,?,?,?,?,?,1)", (b.dni, security.hash_clave(b.clave), c["nombre"], "socio", "CON02", c["cliente_id"]), commit=True)
    audit.evento("USUARIO_REGISTRADO", "usuario", b.dni, {"rol": "socio", "cliente": c["cliente_id"], "longitudClave": len(b.clave), "cumplePolitica": True, "algoritmo": "PBKDF2-SHA256", "iteraciones": security.ITER})
    audit.registrar(cor, con, "POST", request.url.path, "AUTH", 201, 0, b.dni)
    return _sobre(True, {"usuario": b.dni, "nombre": c["nombre"], "rol": "socio"}, {"correlationId": cor, "consumidor": con}, 201)
class UsuarioIn(BaseModel):
    usuario: str; clave: str; nombre: str; rol: str
@router.post("/admin/usuarios")
async def admin_crear_usuario(b: UsuarioIn, request: Request):
    con, cl, err = _solo_roles(request, ("admin",))
    if err: return err
    audit.ctx_usr.set(cl["sub"])
    if b.rol not in ("asesor", "auditor"): return _sobre(False, {"mensaje": "Rol permitido: asesor o auditor"}, {}, 422)
    if not re.fullmatch(r"[a-z][a-z0-9._-]{3,19}", b.usuario): return _sobre(False, {"mensaje": "Usuario: 4 a 20 caracteres (minúsculas, números, . _ -)"}, {}, 422)
    errores = security.validar_politica(b.clave, b.usuario)
    if errores: return _sobre(False, {"mensaje": "La clave no cumple la política", "incumple": errores}, {}, 422)
    if db.run("SELECT 1 FROM seg_usuarios WHERE usuario=?", (b.usuario,), one=True): return _sobre(False, {"mensaje": "El usuario ya existe"}, {}, 409)
    db.run("INSERT INTO seg_usuarios VALUES(?,?,?,?,?,?,1)", (b.usuario, security.hash_clave(b.clave), b.nombre[:80], b.rol, "CON01", None), commit=True)
    audit.evento("USUARIO_CREADO_POR_ADMIN", "usuario", b.usuario, {"rol": b.rol, "longitudClave": len(b.clave), "creadoPor": cl["sub"]})
    return _sobre(True, {"usuario": b.usuario, "rol": b.rol}, {"consumidor": con}, 201)
class EstadoIn(BaseModel):
    activo: bool
@router.post("/admin/usuarios/{usuario}/estado")
async def admin_estado_usuario(usuario: str, b: EstadoIn, request: Request):
    con, cl, err = _solo_roles(request, ("admin",))
    if err: return err
    if usuario == cl["sub"]: return _sobre(False, {"mensaje": "No puede desactivar su propia cuenta"}, {}, 409)
    if not db.run("SELECT 1 FROM seg_usuarios WHERE usuario=?", (usuario,), one=True): return _sobre(False, {"mensaje": "Usuario no existe"}, {}, 404)
    db.run("UPDATE seg_usuarios SET activo=? WHERE usuario=?", (1 if b.activo else 0, usuario), commit=True)
    audit.ctx_usr.set(cl["sub"]); audit.evento("USUARIO_ACTIVADO" if b.activo else "USUARIO_DESACTIVADO", "usuario", usuario, {"por": cl["sub"]})
    return _sobre(True, {"usuario": usuario, "activo": b.activo}, {"consumidor": con}, 200)
@router.get("/admin/usuarios")
async def admin_usuarios(request: Request):
    con, cl, err = _solo_roles(request, ("auditor", "admin"))
    if err: return err
    ev = db.run("SELECT usuario, evento, creado FROM aud_eventos WHERE evento IN ('LOGIN_OK','LOGIN_FALLIDO')")
    ult, fall, ok = {}, {}, {}
    for e in ev:
        if e["evento"] == "LOGIN_OK": ok[e["usuario"]] = ok.get(e["usuario"], 0) + 1; ult[e["usuario"]] = max(ult.get(e["usuario"], ""), e["creado"])
        else: fall[e["usuario"]] = fall.get(e["usuario"], 0) + 1
    out = []
    for u in db.run("SELECT * FROM seg_usuarios ORDER BY rol, usuario"):
        a = u["clave_hash"].split("$")
        out.append({"usuario": u["usuario"], "nombre": u["nombre"], "rol": u["rol"], "canal": u["consumidor"], "clienteId": u["cliente_id"], "activo": bool(u["activo"]),
                    "algoritmo": "PBKDF2-SHA256", "iteraciones": int(a[1]) if len(a) > 1 else None, "ultimoAcceso": ult.get(u["usuario"]), "accesosOk": ok.get(u["usuario"], 0), "intentosFallidos": fall.get(u["usuario"], 0)})
    return _sobre(True, out, {"consumidor": con}, 200)
@router.get("/admin/permisos")
async def admin_permisos(request: Request):
    con, cl, err = _solo_roles(request, ("auditor", "admin"))
    if err: return err
    filas = []
    for r in CFG["rutas"]:
        m = r["metodos"]
        filas.append({"ruta": f"/esb/v1/{r['prefijo']}", "servicio": r["servicio"], "asesor": m.get("CON01", []), "auditor": [x for x in m.get("CON01", []) if x == "GET"], "admin": m.get("CON01", []), "socio": m.get("CON02", []),
                      "transformaciones_socio": r["transformaciones"].get("CON02", [])})
    filas.append({"ruta": "/esb/v1/legado/posicion/{dni}", "servicio": "LEG01", "asesor": ["GET"], "auditor": ["GET"], "admin": ["GET"], "socio": ["GET (solo su DNI)"], "transformaciones_socio": []})
    filas.append({"ruta": "/esb/v1/auditoria/* y /admin/*", "servicio": "ESB", "asesor": [], "auditor": ["GET"], "admin": ["GET", "POST"], "socio": [], "transformaciones_socio": []})
    return _sobre(True, filas, {"consumidor": con}, 200)
DOMINIOS = [("Core de negocio (simulado)", "Datos que en producción vivirían en el core de la entidad", [("cli_clientes", "cliente_id"), ("prd_productos", "codigo"), ("sol_solicitudes", "creado"), ("rsk_evaluaciones", "creado"), ("des_desembolsos", "creado"), ("ntf_notificaciones", "creado")]),
            ("Identidad y acceso (plataforma web y app)", "Cuentas, roles y claves con hash", [("seg_usuarios", "usuario"), ("seg_afiliaciones", "creado")]),
            ("Administración y auditoría", "Trazas técnicas del ESB y eventos de negocio", [("aud_operaciones", "id"), ("aud_eventos", "id")])]
@router.get("/admin/bd/resumen")
async def admin_bd(request: Request):
    """Explorador de solo lectura: filas por tabla y ultimas 6 filas. La columna clave_hash se enmascara."""
    con, cl, err = _solo_roles(request, ("auditor", "admin"))
    if err: return err
    out = []
    for nombre, desc, tablas in DOMINIOS:
        ts = []
        for t, orden in tablas:
            n = db.run(f"SELECT COUNT(*) n FROM {t}", one=True)["n"]
            filas = db.run(f"SELECT * FROM {t} ORDER BY {orden} DESC LIMIT 6")
            for f in filas:
                if "clave_hash" in f: f["clave_hash"] = f["clave_hash"].split("$")[0] + "$" + f["clave_hash"].split("$")[1] + "$••••••••"
            ts.append({"tabla": t, "filas": n, "ultimas": filas})
        out.append({"dominio": nombre, "descripcion": desc, "tablas": ts})
    return _sobre(True, {"motor": db.MOTOR, "dominios": out}, {"consumidor": con}, 200)
@router.get("/_registro")
def registro():
    return {"consumidores": {k: v["nombre"] for k, v in CFG["consumidores"].items()},
            "rutas": [{"id": r["id"], "publica": f"/esb/v1/{r['prefijo']}", "servicio": r["servicio"], "metodos": r["metodos"]} for r in CFG["rutas"]]}
@router.get("/catalogo")
async def catalogo_servicios(request: Request):
    cor = _nuevo(); con, cl, err = _autenticar(request, cor)
    if err: return err
    return _sobre(True, catalogo.listar(CFG), {"correlationId": cor, "consumidor": con}, 200)
@router.get("/auditoria/trazas")
async def aud_trazas(request: Request, limit: int = 100):
    con, cl, err = _solo_roles(request, ("auditor", "admin"))
    if err: return err
    return _sobre(True, db.run("SELECT * FROM aud_operaciones ORDER BY id DESC LIMIT ?", (min(max(limit, 1), 500),)), {"consumidor": con}, 200)
@router.get("/auditoria/eventos")
async def aud_eventos(request: Request, limit: int = 100):
    con, cl, err = _solo_roles(request, ("auditor", "admin"))
    if err: return err
    return _sobre(True, db.run("SELECT * FROM aud_eventos ORDER BY id DESC LIMIT ?", (min(max(limit, 1), 500),)), {"consumidor": con}, 200)
@router.get("/auditoria/resumen")
async def aud_resumen(request: Request):
    """KPI operativos para el tablero: volumen, errores, latencia p50/p95 y distribucion por servicio."""
    con, cl, err = _solo_roles(request, ("auditor", "admin"))
    if err: return err
    t = db.run("SELECT servicio, estado, latencia_ms FROM aud_operaciones WHERE servicio NOT IN ('-','AUTH')")
    lat = sorted(x["latencia_ms"] for x in t if x["latencia_ms"])
    pct = lambda p: lat[min(len(lat) - 1, int(len(lat) * p))] if lat else None
    por = {}
    for x in t: por[x["servicio"]] = por.get(x["servicio"], 0) + 1
    est = {}
    for x in t: est[str(x["estado"])] = est.get(str(x["estado"]), 0) + 1
    ev = {}
    for x in db.run("SELECT evento, COUNT(*) n FROM aud_eventos GROUP BY evento"): ev[x["evento"]] = x["n"]
    sol = {x["estado"]: x["n"] for x in db.run("SELECT estado, COUNT(*) n FROM sol_solicitudes GROUP BY estado")}
    return _sobre(True, {"peticiones": len(t), "p50Ms": pct(0.5), "p95Ms": pct(0.95), "porServicio": por, "porEstadoHttp": est,
                         "eventosNegocio": ev, "solicitudesPorEstado": sol, "motorBD": db.MOTOR}, {"consumidor": con}, 200)
class FallaIn(BaseModel):
    fallos: int = 0
@router.post("/admin/legado/falla")
async def admin_falla(b: FallaIn, request: Request):
    """Inyecta N fallos en el core legado simulado para DEMOSTRAR reintento y degradacion controlada (solo rol admin)."""
    con, cl, err = _solo_roles(request, ("admin",))
    if err: return err
    from legacy.core_bancario import ESTADO
    ESTADO["fallos_pendientes"] = max(0, min(b.fallos, 20)); audit.ctx_usr.set(cl["sub"])
    audit.evento("ADMIN_INYECTA_FALLA_LEGADO", "legado", "core", {"fallos": ESTADO["fallos_pendientes"]})
    return _sobre(True, {"fallosPendientes": ESTADO["fallos_pendientes"]}, {"consumidor": con}, 200)
@router.get("/legado/posicion/{dni}")
async def posicion_legado(dni: str, request: Request):
    t0 = time.perf_counter(); cor = _nuevo(); con, cl, err = _autenticar(request, cor)
    if err: return err
    meta = {"correlationId": cor, "consumidor": con, "servicio": "LEG01", "transformaciones": ["json→soap", "xml→json"]}
    if cl["rol"] == "socio" and cl["sub"] != dni: return _rechazo(request, cor, con, 404, "El recurso solicitado no existe", cl["sub"], meta)
    audit.ctx_cor.set(cor); audit.ctx_usr.set(cl["sub"])
    try:
        datos, info = await legado.consultar_posicion(dni); status = 200
        data = {"dni": dni} | datos | {"origen": info}
    except LookupError as e: data, status = {"mensaje": str(e)}, 404
    except ValueError as e: data, status = {"mensaje": str(e)}, 422
    except RuntimeError as e: data, status = {"mensaje": str(e)}, 503
    meta["latenciaMs"] = round((time.perf_counter() - t0) * 1000, 1)
    audit.registrar(cor, con, "GET", request.url.path, "LEG01", status, meta["latenciaMs"], cl["sub"])
    return _sobre(status < 400, data, meta, status)
@router.api_route("/{prefijo}/{resto:path}", methods=["GET", "POST", "PATCH", "DELETE"])
@router.api_route("/{prefijo}", methods=["GET", "POST", "PATCH", "DELETE"])
async def mediar(prefijo: str, request: Request, resto: str = ""):
    t0 = time.perf_counter(); cor = _nuevo()
    con, cl, err = _autenticar(request, cor)
    if err: return err
    meta = {"correlationId": cor, "consumidor": con}
    ruta = next((r for r in CFG["rutas"] if r["prefijo"] == prefijo), None)
    if not ruta: return _rechazo(request, cor, con, 404, "Ruta no registrada", cl["sub"], meta)
    meta["servicio"] = ruta["servicio"]
    permitidos = ruta["metodos"].get(con, [])
    if cl["rol"] == "auditor": permitidos = [m for m in permitidos if m == "GET"]       # auditor: solo lectura
    if request.method not in permitidos:
        return _rechazo(request, cor, con, 403, f"El rol {cl['rol']} ({con}) no tiene permiso para {request.method} en /{prefijo}", cl["sub"], meta)
    ctx = {"consumidor": con, "canal": CFG["consumidores"][con]["canal_por_defecto"], "usuario": cl["sub"], "rol": cl["rol"],
           "cliente": cl.get("cli") if cl["rol"] == "socio" else None}          # el cliente sale del TOKEN, nunca de un header
    body = None
    if request.method in ("POST", "PATCH"):
        raw = await request.body()
        try: body = json.loads(raw) if raw else None
        except ValueError: return _rechazo(request, cor, con, 400, "Cuerpo JSON inválido", cl["sub"], meta)
    tr = ruta["transformaciones"].get(con, [])
    for nombre in tr:
        if nombre in T.REQ: body = T.REQ[nombre](body, ctx)
    if con == "CON02" and ruta["id"] == "R01" and isinstance(body, dict): body = T.forzar_origen_digital(body, ctx)
    destino = "/api/v1" + ruta["destino"] + ("/" + resto if resto else "")
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=_services_app), base_url="http://srv", timeout=10) as c:
            r = await c.request(request.method, destino, params=dict(request.query_params), json=body,
                                headers={"X-Correlation-Id": cor, "X-Usuario": cl["sub"]})
        data = r.json() if r.content else None; status = r.status_code
    except Exception as e:
        data, status = {"mensaje": f"Servicio no disponible: {e}"}, 503
    if status < 400:
        for nombre in tr:
            if nombre in T.RESP: data = T.RESP[nombre](data, ctx)
        if data is T.NO_ENCONTRADO:
            data, status = {"mensaje": "El recurso solicitado no existe"}, 404
    lat = round((time.perf_counter() - t0) * 1000, 1)
    meta |= {"transformaciones": tr, "latenciaMs": lat, "rol": cl["rol"]}
    audit.registrar(cor, con, request.method, request.url.path, ruta["servicio"], status, lat, cl["sub"])
    return _sobre(status < 400, data, meta, status)
