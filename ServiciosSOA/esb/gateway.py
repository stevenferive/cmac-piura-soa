"""ESB-CMAC: autenticacion (API key de aplicacion + JWT de usuario), autorizacion por rol, enrutamiento, transformacion,
correlacion, auditoria, limitacion de tasa y adaptador del core legado."""
import json, time, uuid, pathlib, yaml, httpx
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
        audit.evento("LOGIN_FALLIDO", "usuario", b.usuario, {"consumidor": con})
        return _rechazo(request, cor, con, 401, "Usuario o clave incorrectos", b.usuario)
    tok = security.emitir_token({"sub": u["usuario"], "rol": u["rol"], "con": con, "cli": u["cliente_id"], "nom": u["nombre"]})
    audit.evento("LOGIN_OK", "usuario", u["usuario"], {"rol": u["rol"], "consumidor": con})
    audit.registrar(cor, con, "POST", request.url.path, "AUTH", 200, 0, u["usuario"])
    return _sobre(True, {"token": tok, "tipo": "Bearer", "expiraEnSeg": security.TTL,
                         "usuario": {"usuario": u["usuario"], "nombre": u["nombre"], "rol": u["rol"], "clienteId": u["cliente_id"]}},
                  {"correlationId": cor, "consumidor": con}, 200)
@router.get("/auth/me")
async def me(request: Request):
    cor = _nuevo(); con, cl, err = _autenticar(request, cor)
    if err: return err
    return _sobre(True, {"usuario": cl["sub"], "rol": cl["rol"], "consumidor": cl["con"], "clienteId": cl.get("cli"), "nombre": cl.get("nom"), "expira": cl["exp"]}, {"correlationId": cor}, 200)
@router.get("/_registro")
def registro():
    return {"consumidores": {k: v["nombre"] for k, v in CFG["consumidores"].items()},
            "rutas": [{"id": r["id"], "publica": f"/esb/v1/{r['prefijo']}", "servicio": r["servicio"], "metodos": r["metodos"]} for r in CFG["rutas"]]}
@router.get("/catalogo")
async def catalogo_servicios(request: Request):
    cor = _nuevo(); con, cl, err = _autenticar(request, cor)
    if err: return err
    return _sobre(True, catalogo.listar(CFG), {"correlationId": cor, "consumidor": con}, 200)
def _solo_roles(request, roles):
    cor = _nuevo(); con, cl, err = _autenticar(request, cor)
    if err: return None, None, err
    if cl["rol"] not in roles: return con, cl, _rechazo(request, cor, con, 403, f"Se requiere rol {' o '.join(roles)}", cl["sub"])
    return con, cl, None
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
