"""API GATEWAY + ESB-CMAC (puerto 8000): seguridad perimetral, enrutamiento, transformación, trazas y canales web."""
import asyncio, json, time, uuid, collections, datetime as dt
from pathlib import Path
import httpx, jwt
from fastapi import FastAPI, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from cmac import config
from cmac.persistence import db, seed
from cmac.security import crypto, tokens, audit, face
from cmac.integration import legacy_core
from cmac.esb import transform

ROOT = config.ROOT
CFG = json.loads((Path(__file__).parent.parent / "esb" / "routes.json").read_text())
seed.run()
app = FastAPI(title="ESB-CMAC / API Gateway", version="1.0.0", docs_url=None, redoc_url=None, openapi_url="/esb/v1/openapi.json")
HTTP = httpx.AsyncClient(timeout=15)
VENTANAS: dict[str, collections.deque] = collections.defaultdict(collections.deque)

def limitar(clave: str, maximo: int, ventana: int) -> int:
    now = time.time(); w = VENTANAS[clave]
    while w and now - w[0] > ventana: w.popleft()
    if len(w) >= maximo: return int(ventana - (now - w[0])) + 1
    w.append(now); return 0

def envelope(ok, data, meta, status=200, headers=None):
    body = {"ok": ok, "meta": meta}
    body["data" if ok else "error"] = data
    return JSONResponse(body, status_code=status, headers=headers)

@app.middleware("http")
async def seguridad(request: Request, call_next):
    request.state.corr = request.headers.get("x-correlation-id") or uuid.uuid4().hex[:12]
    request.state.t0 = time.time()
    if int(request.headers.get("content-length") or 0) > 3_000_000:
        return JSONResponse({"ok": False, "error": {"mensaje": "Cuerpo demasiado grande"}}, status_code=413)
    resp: Response = await call_next(request)
    resp.headers.update({
        "X-Correlation-Id": request.state.corr, "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer", "Permissions-Policy": "camera=(self), microphone=()",
        "Cache-Control": "no-store" if request.url.path.startswith("/esb") else resp.headers.get("Cache-Control", "no-cache"),
        "Content-Security-Policy": "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; media-src 'self' blob:; frame-ancestors 'none'"})
    return resp

# ---------------------------------------------------------------- helpers de identidad
def consumidor(request: Request):
    return CFG["consumidores"].get(request.headers.get("x-api-key", ""))

def claims_de(request: Request):
    a = request.headers.get("authorization", "")
    if not a.lower().startswith("bearer "): return None, "Token requerido"
    try:
        return tokens.validar(a[7:]), None
    except jwt.ExpiredSignatureError: return None, "Token expirado"
    except jwt.PyJWTError: return None, "Token inválido"

def meta(request, cons=None, servicio=None, ruta_id=None, tr=None):
    return {"correlationId": request.state.corr, "consumidor": (cons or {}).get("id"), "servicio": servicio, "ruta": ruta_id,
            "transformaciones": tr or [], "latenciaMs": int((time.time() - request.state.t0) * 1000)}

def traza(request, cons, usuario, metodo, ruta, ruta_id, servicio, status, tr):
    db.ex("INSERT INTO aud_trazas(ts,corr,consumidor,usuario,metodo,ruta,ruta_id,servicio,status,latencia_ms,transformaciones) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
          (dt.datetime.now().isoformat(timespec="seconds"), request.state.corr, (cons or {}).get("id"), usuario, metodo, ruta, ruta_id, servicio, status,
           int((time.time() - request.state.t0) * 1000), ",".join(tr or [])))

def ip(request): return request.client.host if request.client else "?"

# ---------------------------------------------------------------- AUTH (identidad y token)
class LoginIn(BaseModel):
    usuario: str = Field(min_length=3, max_length=40, pattern=r"^[A-Za-z0-9_.\-]+$")
    password: str = Field(min_length=1, max_length=100)

class RegistroIn(BaseModel):
    dni: str = Field(pattern=r"^\d{8}$")
    nombres: str = Field(min_length=2, max_length=60)
    apellidos: str = Field(min_length=2, max_length=80)
    telefono: str = Field(pattern=r"^9\d{8}$")
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=100)
    ingresoMensual: float = Field(gt=0, le=1_000_000)
    usuario: str = Field(min_length=4, max_length=30, pattern=r"^[A-Za-z0-9_.\-]+$")
    password: str = Field(min_length=10, max_length=100)
    rostro: list[str] | None = None

class CodigoIn(BaseModel): codigo: str = Field(pattern=r"^\d{6}$")
class RostroIn(BaseModel): imagenes: list[str] = Field(min_length=2, max_length=2)
class RefreshIn(BaseModel): refreshToken: str

def politica_clave(p: str):
    m = []
    if not any(c.islower() for c in p): m.append("una minúscula")
    if not any(c.isupper() for c in p): m.append("una mayúscula")
    if not any(c.isdigit() for c in p): m.append("un número")
    if not any(not c.isalnum() for c in p): m.append("un símbolo")
    return m

def par_tokens(u: dict, extra=None):
    acc, p = tokens.emitir(u["usuario"], u["rol"], u["cliente_id"], extra=extra)
    ref, rp = tokens.emitir(u["usuario"], u["rol"], u["cliente_id"], ttl=config.REFRESH_TTL, extra={"typ": "refresh"})
    db.ex("INSERT INTO usr_refresh(jti,usuario_id,exp) VALUES(?,?,?)", (rp["jti"], u["id"], rp["exp"]))
    return {"accessToken": acc, "refreshToken": ref, "expiresIn": config.ACCESS_TTL, "rol": u["rol"], "nombre": u["nombre"], "clienteId": u["cliente_id"], "usuario": u["usuario"]}

@app.post("/esb/v1/auth/login")
def login(b: LoginIn, request: Request):
    cons = consumidor(request)
    if not cons: return envelope(False, {"mensaje": "Aplicación consumidora no registrada (X-Api-Key)"}, meta(request), 401)
    espera = limitar(f"login:{ip(request)}:{b.usuario}", *CFG["limites"]["login"])  # por IP + usuario
    if espera: return envelope(False, {"mensaje": "Demasiados intentos. Espere."}, meta(request, cons), 429, {"Retry-After": str(espera)})
    u = db.q1("SELECT * FROM usr_usuarios WHERE usuario=?", (b.usuario,))
    if u and u["bloqueado_hasta"] > time.time():
        return envelope(False, {"mensaje": "Cuenta bloqueada temporalmente por intentos fallidos"}, meta(request, cons), 423)
    if not u or not crypto.check_password(b.password, u["pass_hash"]):
        if u:
            n = u["intentos"] + 1
            db.ex("UPDATE usr_usuarios SET intentos=?, bloqueado_hasta=? WHERE id=?", (n, time.time() + 300 if n >= 5 else 0, u["id"]))
        audit.registrar(b.usuario, "?", "LOGIN_FALLIDO", cons["id"], "401", request.state.corr)
        return envelope(False, {"mensaje": "Credenciales inválidas"}, meta(request, cons), 401)  # mensaje genérico (sin enumerar usuarios)
    if u["rol"] not in cons["roles"]:
        audit.registrar(u["usuario"], u["rol"], "LOGIN_CANAL_NO_PERMITIDO", cons["id"], "403", request.state.corr)
        return envelope(False, {"mensaje": f"El perfil {u['rol']} no puede usar el canal {cons['nombre']}"}, meta(request, cons), 403)
    db.ex("UPDATE usr_usuarios SET intentos=0, bloqueado_hasta=0 WHERE id=?", (u["id"],))
    audit.registrar(u["usuario"], u["rol"], "LOGIN_OK", cons["id"], "200", request.state.corr)
    return envelope(True, par_tokens(u), meta(request, cons))

@app.post("/esb/v1/auth/refresh")
def refresh(b: RefreshIn, request: Request):
    cons = consumidor(request)
    try:
        c = tokens.validar(b.refreshToken)
        assert c.get("typ") == "refresh"
    except Exception:
        return envelope(False, {"mensaje": "Refresh token inválido"}, meta(request, cons), 401)
    r = db.q1("SELECT * FROM usr_refresh WHERE jti=?", (c["jti"],))
    if not r or r["revocado"]:
        db.ex("UPDATE usr_refresh SET revocado=1 WHERE usuario_id=?", (r["usuario_id"],)) if r else None  # reutilización => se revoca toda la familia
        return envelope(False, {"mensaje": "Refresh token revocado o reutilizado"}, meta(request, cons), 401)
    db.ex("UPDATE usr_refresh SET revocado=1 WHERE jti=?", (c["jti"],))
    u = db.q1("SELECT * FROM usr_usuarios WHERE id=?", (r["usuario_id"],))
    return envelope(True, par_tokens(u), meta(request, cons))

@app.post("/esb/v1/auth/logout")
def logout(b: RefreshIn, request: Request):
    try:
        db.ex("UPDATE usr_refresh SET revocado=1 WHERE jti=?", (tokens.validar(b.refreshToken)["jti"],))
    except Exception: pass
    return envelope(True, {"mensaje": "Sesión cerrada"}, meta(request, consumidor(request)))

@app.post("/esb/v1/auth/registro", status_code=201)
async def registro(b: RegistroIn, request: Request):
    cons = consumidor(request)
    if not cons or cons["id"] != "CON02-APP":
        return envelope(False, {"mensaje": "El autorregistro solo está habilitado en Caja Piura App"}, meta(request, cons), 403)
    espera = limitar(f"reg:{ip(request)}", 5, 600)
    if espera: return envelope(False, {"mensaje": "Demasiados registros desde esta red"}, meta(request, cons), 429, {"Retry-After": str(espera)})
    faltan = politica_clave(b.password)
    if faltan: return envelope(False, {"mensaje": "Contraseña débil", "motivos": ["Debe incluir " + ", ".join(faltan)]}, meta(request, cons), 422)
    if db.q1("SELECT 1 FROM usr_usuarios WHERE usuario=?", (b.usuario,)):
        return envelope(False, {"mensaje": "El usuario ya existe"}, meta(request, cons), 409)
    plantilla = None
    if b.rostro:
        f = await run_in_threadpool(face.plantilla, b.rostro)
        if not f["ok"]: return envelope(False, {"mensaje": "Validación facial rechazada", "motivos": [f["motivo"]]}, meta(request, cons), 422)
        plantilla = f
    h = {"Authorization": f"Bearer {tokens.emitir('ESB', 'SISTEMA', ttl=60)[0]}", "X-Correlation-Id": request.state.corr}
    r = await HTTP.post(f"{config.SERVICES_URL}/api/v1/clientes", headers=h, json=b.model_dump(exclude={"usuario", "password", "rostro"}))
    if r.status_code >= 400:
        return envelope(False, r.json(), meta(request, cons, "SRV02", "R02"), r.status_code)
    cli = r.json()
    def guardar():
        db.ex("INSERT INTO usr_usuarios(usuario,rol,pass_hash,cliente_id,nombre,totp_secret_enc,rostro_enc) VALUES(?,?,?,?,?,?,?)",
              (b.usuario, "CLIENTE", crypto.hash_password(b.password), cli["id"], f"{b.nombres} {b.apellidos}",
               crypto.enc(tokens.totp_nuevo_secreto(), b.usuario), crypto.enc(plantilla["plantilla"], b.usuario) if plantilla else None))
        audit.registrar(b.usuario, "CLIENTE", "REGISTRO_CLIENTE", cli["id"], "OK" + ("+ROSTRO" if plantilla else ""), request.state.corr)
    await run_in_threadpool(guardar)
    return envelope(True, {"clienteId": cli["id"], "usuario": b.usuario, "dniProtegido": cli["dni"], "rostroRegistrado": bool(plantilla),
                           "modoBiometria": plantilla["modo"] if plantilla else None}, meta(request, cons, "SRV02", "R02", ["registro→SRV02.crearCliente"]), 201)

def requiere_auth(request):
    cons = consumidor(request)
    if not cons: return None, None, envelope(False, {"mensaje": "Aplicación consumidora no registrada (X-Api-Key)"}, meta(request), 401)
    c, e = claims_de(request)
    if e: return cons, None, envelope(False, {"mensaje": e}, meta(request, cons), 401)
    return cons, c, None

def usuario_db(c): return db.q1("SELECT * FROM usr_usuarios WHERE usuario=?", (c["sub"],))

@app.get("/esb/v1/auth/me")
def me(request: Request):
    cons, c, e = requiere_auth(request)
    if e: return e
    u = usuario_db(c)
    return envelope(True, {"usuario": c["sub"], "rol": c["rol"], "clienteId": c.get("cid"), "nombre": u["nombre"], "rostroRegistrado": bool(u["rostro_enc"]),
                           "stepupVigente": bool(c.get("su")) and time.time() - c["su"] < config.STEPUP_TTL, "stepupMetodo": c.get("amr"), "expira": c["exp"]}, meta(request, cons))

@app.post("/esb/v1/auth/stepup/totp")
def stepup_totp(b: CodigoIn, request: Request):
    cons, c, e = requiere_auth(request)
    if e: return e
    if limitar(f"su:{c['sub']}", 6, 300): return envelope(False, {"mensaje": "Demasiados intentos de verificación"}, meta(request, cons), 429)
    u = usuario_db(c)
    if not tokens.totp_ok(crypto.dec(u["totp_secret_enc"], u["usuario"]), b.codigo):
        audit.registrar(c["sub"], c["rol"], "STEPUP_TOTP_FALLIDO", "-", "401", request.state.corr)
        return envelope(False, {"mensaje": "Código de token digital incorrecto"}, meta(request, cons), 401)
    nuevo, _ = tokens.emitir(c["sub"], c["rol"], c.get("cid"), extra={"su": int(time.time()), "amr": "totp"})
    audit.registrar(c["sub"], c["rol"], "STEPUP_TOTP_OK", "-", "200", request.state.corr)
    return envelope(True, {"accessToken": nuevo, "metodo": "TOKEN_DIGITAL", "validoSegundos": config.STEPUP_TTL}, meta(request, cons))

@app.post("/esb/v1/auth/rostro/enrolar")
async def rostro_enrolar(b: RostroIn, request: Request):
    cons, c, e = requiere_auth(request)
    if e: return e
    f = await run_in_threadpool(face.plantilla, b.imagenes)
    if not f["ok"]: return envelope(False, {"mensaje": "No se pudo registrar el rostro", "motivos": [f["motivo"]]}, meta(request, cons), 422)
    await run_in_threadpool(db.ex, "UPDATE usr_usuarios SET rostro_enc=? WHERE usuario=?", (crypto.enc(f["plantilla"], c["sub"]), c["sub"]))
    audit.registrar(c["sub"], c["rol"], "ROSTRO_ENROLADO", "-", f["modo"], request.state.corr)
    return envelope(True, {"mensaje": "Rostro registrado (plantilla cifrada, no se guarda la foto)", "modo": f["modo"]}, meta(request, cons))

@app.post("/esb/v1/auth/stepup/rostro")
async def stepup_rostro(b: RostroIn, request: Request):
    cons, c, e = requiere_auth(request)
    if e: return e
    if limitar(f"su:{c['sub']}", 6, 300): return envelope(False, {"mensaje": "Demasiados intentos de verificación"}, meta(request, cons), 429)
    u = usuario_db(c)
    if not u["rostro_enc"]: return envelope(False, {"mensaje": "No tiene rostro registrado"}, meta(request, cons), 409)
    r = await run_in_threadpool(face.comparar, crypto.dec(u["rostro_enc"], u["usuario"]), b.imagenes)
    audit.registrar(c["sub"], c["rol"], "STEPUP_ROSTRO", "-", f"{'OK' if r['ok'] else 'FALLO'}:{r.get('similitud')}", request.state.corr)
    if not r["ok"]: return envelope(False, {"mensaje": "Verificación facial rechazada", "motivos": [r.get("motivo", "")], "similitud": r.get("similitud")}, meta(request, cons), 401)
    nuevo, _ = tokens.emitir(c["sub"], c["rol"], c.get("cid"), extra={"su": int(time.time()), "amr": "rostro"})
    return envelope(True, {"accessToken": nuevo, "metodo": "ROSTRO", "similitud": r["similitud"], "modo": r["modo"], "validoSegundos": config.STEPUP_TTL}, meta(request, cons))

@app.get("/esb/v1/demo/token-digital")
def demo_token(request: Request):
    """SOLO DEMO: reemplaza a la app autenticadora para poder mostrar el flujo en clase."""
    cons, c, e = requiere_auth(request)
    if e: return e
    if not config.DEMO_MODE: return envelope(False, {"mensaje": "Deshabilitado"}, meta(request, cons), 404)
    u = usuario_db(c)
    return envelope(True, {"codigo": tokens.totp(crypto.dec(u["totp_secret_enc"], u["usuario"])), "aviso": "Solo DEMO_MODE"}, meta(request, cons))

# ---------------------------------------------------------------- ADMIN / OBSERVABILIDAD
def solo_admin(request):
    cons, c, e = requiere_auth(request)
    if e: return None, None, e
    if c["rol"] != "ADMIN": return cons, c, envelope(False, {"mensaje": "Solo ADMIN"}, meta(request, cons), 403)
    return cons, c, None

@app.get("/esb/v1/admin/salud")
async def salud(request: Request):
    cons, c, e = solo_admin(request)
    if e: return e
    async def ping(url):
        try:
            t = time.time(); r = await HTTP.get(url, timeout=2); return {"estado": "UP" if r.status_code == 200 else "DEGRADADO", "ms": int((time.time() - t) * 1000), **r.json()}
        except Exception: return {"estado": "DOWN"}
    sv, co = await asyncio.gather(ping(f"{config.SERVICES_URL}/health"), ping(f"{config.CORE_URL}/health"))
    return envelope(True, {"gateway": {"estado": "UP"}, "servicios": sv, "coreLegado": co, "biometria": {"modo": "OPENCV" if face.DISPONIBLE else "SIMULADO"},
                           "db": {"motor": "SQLite (WAL)", "archivo": Path(config.DB_PATH).name}}, meta(request, cons))

@app.get("/esb/v1/admin/trazas")
def trazas(request: Request, limite: int = 40):
    cons, c, e = solo_admin(request)
    if e: return e
    return envelope(True, db.q("SELECT * FROM aud_trazas ORDER BY id DESC LIMIT ?", (min(limite, 200),)), meta(request, cons))

@app.get("/esb/v1/admin/db/tablas")
def tablas(request: Request):
    cons, c, e = solo_admin(request)
    if e: return e
    ts = [r["name"] for r in db.q("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    return envelope(True, [{"tabla": t, "filas": db.q1(f"SELECT COUNT(*) n FROM {t}")["n"]} for t in ts], meta(request, cons))

@app.get("/esb/v1/admin/db/{tabla}")
def tabla(tabla: str, request: Request, limite: int = 25):
    cons, c, e = solo_admin(request)
    if e: return e
    if tabla not in [r["name"] for r in db.q("SELECT name FROM sqlite_master WHERE type='table'")]:
        return envelope(False, {"mensaje": "Tabla inexistente"}, meta(request, cons), 404)
    rows = db.q(f"SELECT * FROM {tabla} ORDER BY rowid DESC LIMIT ?", (min(limite, 100),))
    for r in rows:
        for k, v in r.items():
            if isinstance(v, str) and len(v) > 30: r[k] = v[:26] + "…"
    audit.registrar(c["sub"], c["rol"], "VER_TABLA", tabla, "OK", request.state.corr)
    return envelope(True, {"tabla": tabla, "filas": rows}, meta(request, cons))

class FallaIn(BaseModel): activo: bool
@app.post("/esb/v1/admin/core/falla")
async def core_falla(b: FallaIn, request: Request):
    cons, c, e = solo_admin(request)
    if e: return e
    await HTTP.post(f"{config.CORE_URL}/_admin/falla", json={"activo": b.activo})
    audit.registrar(c["sub"], c["rol"], "SIMULAR_FALLA_CORE", "core-legado", str(b.activo), request.state.corr)
    return envelope(True, {"falla": b.activo}, meta(request, cons))

@app.get("/esb/v1/admin/auditoria/verificar")
def aud_verificar(request: Request):
    cons, c, e = solo_admin(request)
    if e: return e
    return envelope(True, audit.verificar(), meta(request, cons))

@app.get("/esb/v1/admin/auditoria")
def aud_lista(request: Request, limite: int = 30):
    cons, c, e = solo_admin(request)
    if e: return e
    return envelope(True, db.q("SELECT ts,usuario,rol,accion,recurso,resultado,corr,substr(hash,1,12) AS hash FROM aud_operaciones ORDER BY id DESC LIMIT ?", (min(limite, 100),)), meta(request, cons))

@app.get("/esb/v1/health")
def health_gw(): return {"servicio": "ESB-GATEWAY", "estado": "UP"}

# ---------------------------------------------------------------- ENRUTAMIENTO (ESB)
def coincide_publica(rutas, metodo, ruta):
    plano = f"{metodo} /{ruta}"
    return any(plano == p or (("{" in p) and plano.startswith(p.split("{")[0])) for p in rutas)

@app.api_route("/esb/v1/{recurso:path}", methods=["GET", "POST"])
async def enrutar(recurso: str, request: Request):
    cons = consumidor(request)
    if not cons: return envelope(False, {"mensaje": "Aplicación consumidora no registrada (X-Api-Key)"}, meta(request), 401)
    base = recurso.split("/")[0]; ruta = CFG["rutas"].get(base)
    if not ruta: return envelope(False, {"mensaje": f"Ruta inexistente: /{recurso}"}, meta(request, cons), 404)
    metodo = request.method; publica = coincide_publica(ruta.get("publicas", []), metodo, recurso)
    claims = None
    espera = limitar(f"{'pub' if publica else 'aut'}:{ip(request)}", *CFG["limites"]["publico" if publica else "autenticado"])
    if espera: return envelope(False, {"mensaje": "Límite de peticiones excedido"}, meta(request, cons, ruta["servicio"], ruta["id"]), 429, {"Retry-After": str(espera)})
    if not publica:
        claims, e = claims_de(request)
        if e: return envelope(False, {"mensaje": e}, meta(request, cons, ruta["servicio"], ruta["id"]), 401)
        if "*" not in ruta["roles"] and claims["rol"] not in ruta["roles"]:
            audit.registrar(claims["sub"], claims["rol"], "GATEWAY_RBAC_DENEGADO", f"/{recurso}", "403", request.state.corr)
            return envelope(False, {"mensaje": "Rol no autorizado en el gateway"}, meta(request, cons, ruta["servicio"], ruta["id"]), 403)
        if claims["rol"] not in cons["roles"]:
            return envelope(False, {"mensaje": "Perfil no permitido para este canal"}, meta(request, cons, ruta["servicio"], ruta["id"]), 403)
    cuerpo, tr = None, []
    if metodo == "POST":
        raw = await request.body()
        try: cuerpo = json.loads(raw) if raw else {}
        except Exception: return envelope(False, {"mensaje": "JSON inválido"}, meta(request, cons), 400)
        cuerpo, tr = transform.a_canonico(cons["id"], metodo, "/" + recurso, cuerpo, claims)
    h = {"X-Correlation-Id": request.state.corr, "X-Origen": cons["id"]}
    for k in ("authorization", "idempotency-key"):
        if request.headers.get(k): h[k] = request.headers[k]
    try:
        r = await HTTP.request(metodo, f"{config.SERVICES_URL}/api/v1/{recurso}", params=request.query_params, json=cuerpo if metodo == "POST" else None, headers=h)
        data = r.json() if r.content else {}
        out = envelope(r.status_code < 400, data, meta(request, cons, ruta["servicio"], ruta["id"], tr), r.status_code,
                       {"Retry-After": r.headers["retry-after"]} if "retry-after" in r.headers else None)
        status = r.status_code
    except httpx.HTTPError:
        status = 503; out = envelope(False, {"mensaje": "Servicio no disponible (circuit breaker del ESB)"}, meta(request, cons, ruta["servicio"], ruta["id"], tr), 503)
    await run_in_threadpool(traza, request, cons, (claims or {}).get("sub"), metodo, "/" + recurso, ruta["id"], ruta["servicio"], status, tr)
    return out

# ---------------------------------------------------------------- Canales web (estáticos)
CH = ROOT / "channels"
for nombre in ("fenix", "app", "consola", "shared"):
    app.mount(f"/{nombre}", StaticFiles(directory=CH / nombre, html=True), name=nombre)

@app.get("/")
def raiz(): return FileResponse(CH / "index.html")
