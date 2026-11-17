"""SRV01: controlador de composición del proceso «registrar solicitud» (orquestación)."""
import sqlite3
from fastapi import APIRouter, Request, Header
from pydantic import BaseModel, Field
from cmac.persistence import db
from cmac.domain import reglas
from cmac.security import audit
from .common import err, requerir, corr, llamar

router = APIRouter(prefix="/solicitudes", tags=["SRV01 Solicitudes de Crédito"])

class SolIn(BaseModel):
    clienteId: str = Field(pattern=r"^CLI-\d{4,6}$")
    producto: str = Field(pattern=r"^[A-Z\-]{6,12}$")
    monto: float = Field(gt=0, le=1_000_000)
    plazoMeses: int = Field(ge=1, le=60)
    canal: str | None = None

class EstadoIn(BaseModel):
    estado: str = Field(pattern="^(EN_COMITE|APROBADA|RECHAZADA|OBSERVADA|ANULADA|DESEMBOLSADA)$")
    motivo: str | None = Field(default=None, max_length=200)

def vista(s):
    return {"solicitudId": s["id"], "clienteId": s["cliente_id"], "producto": s["producto"], "monto": s["monto"], "plazoMeses": s["plazo"],
            "cuota": s["cuota"], "estado": s["estado"], "score": s["score"], "ratioCuotaIngreso": s["ratio"], "motivo": s["motivo"],
            "canal": s["canal"], "creado": s["creado"], "actualizado": s["actualizado"]}

@router.post("", status_code=201)
def registrar(b: SolIn, request: Request, idempotency_key: str | None = Header(default=None)):
    u = requerir(request, "ASESOR", "CLIENTE")
    if u["rol"] == "CLIENTE" and u.get("cid") != b.clienteId: err(403, "Solo puede solicitar crédito a su nombre")
    if idempotency_key:  # evita pedidos duplicados ante reintentos (tolerancia a fallos)
        ya = db.q1("SELECT * FROM sol_solicitudes WHERE idem_key=?", (idempotency_key,))
        if ya: return {**vista(ya), "reutilizada": True}
    c = corr(request)
    llamar("SRV02", "GET", f"/clientes/{b.clienteId}/validar", request, "SRV01")                       # 1. valida (422 si no habilitado)
    sim = llamar("SRV04", "POST", "/productos/simular", request, "SRV01", json={"producto": b.producto, "monto": b.monto, "plazoMeses": b.plazoMeses})  # 2. cotiza
    n = db.q1("SELECT COUNT(*) n FROM sol_solicitudes")["n"] + 1; sid = f"SOL-{n:06d}"
    canal = b.canal or ("CON01-FENIX" if u["rol"] == "ASESOR" else "CON02-APP")
    try:
        db.ex("INSERT INTO sol_solicitudes(id,cliente_id,producto,monto,plazo,cuota,estado,canal,idem_key,asesor) VALUES(?,?,?,?,?,?,?,?,?,?)",
              (sid, b.clienteId, b.producto, b.monto, b.plazoMeses, sim["cuota"], "REGISTRADA", canal, idempotency_key, u["sub"]))  # 3. registra
    except sqlite3.IntegrityError:
        err(409, "Solicitud duplicada")
    ev = llamar("SRV03", "POST", "/riesgo/evaluar", request, "SRV01", json={"solicitudId": sid})     # 4. evalúa riesgo
    estado = reglas.estado_por_recomendacion(ev["recomendacion"])                                    # 5. regla de decisión
    motivo = {"APROBADA": "Aprobación automática por score y capacidad de pago", "RECHAZADA": "Riesgo alto o capacidad de pago insuficiente", "EN_COMITE": "Riesgo intermedio: requiere comité"}[estado]
    db.ex("UPDATE sol_solicitudes SET estado=?,score=?,ratio=?,motivo=?,actualizado=CURRENT_TIMESTAMP WHERE id=?", (estado, ev["score"], ev["ratio"], motivo, sid))
    llamar("SRV06", "POST", "/notificaciones", request, "SRV01", json={"clienteId": b.clienteId, "asunto": f"Solicitud {sid}: {estado}", "mensaje": f"Su solicitud {sid} está en estado {estado}.", "ref": sid})  # 6. notifica
    audit.registrar(u["sub"], u["rol"], "REGISTRAR_SOLICITUD", sid, estado, c)
    return vista(db.q1("SELECT * FROM sol_solicitudes WHERE id=?", (sid,)))

@router.get("")
def listar(request: Request, estado: str | None = None):
    u = requerir(request, "ASESOR", "ANALISTA", "COMITE", "ADMIN", "CLIENTE")
    cid = u.get("cid") if u["rol"] == "CLIENTE" else None
    rows = db.q("SELECT * FROM sol_solicitudes WHERE (? IS NULL OR cliente_id=?) AND (? IS NULL OR estado=?) ORDER BY id DESC LIMIT 100", (cid, cid, estado, estado))
    return [vista(r) for r in rows]

@router.get("/{sid}")
def obtener(sid: str, request: Request):
    u = requerir(request, "ASESOR", "ANALISTA", "COMITE", "ADMIN", "CLIENTE", "SISTEMA")
    s = db.q1("SELECT * FROM sol_solicitudes WHERE id=?", (sid,))
    if not s: err(404, "Solicitud no encontrada")
    if u["rol"] == "CLIENTE" and s["cliente_id"] != u.get("cid"): err(403, "La solicitud no pertenece al usuario")
    ev = db.q("SELECT * FROM rsk_evaluaciones WHERE solicitud_id=? ORDER BY id DESC LIMIT 1", (sid,))
    return {**vista(s), "evaluacion": ev[0] if ev else None}

@router.post("/{sid}/estado")
def cambiar_estado(sid: str, b: EstadoIn, request: Request):
    u = requerir(request, "ASESOR", "ANALISTA", "COMITE", "ADMIN", "SISTEMA")
    s = db.q1("SELECT * FROM sol_solicitudes WHERE id=?", (sid,))
    if not s: err(404, "Solicitud no encontrada")
    permitido = {"COMITE": {"APROBADA", "RECHAZADA", "OBSERVADA", "EN_COMITE"}, "ADMIN": {"APROBADA", "RECHAZADA", "OBSERVADA", "EN_COMITE", "ANULADA"},
                 "ANALISTA": {"EN_COMITE", "OBSERVADA"}, "ASESOR": {"ANULADA"}, "SISTEMA": {"DESEMBOLSADA"}}[u["rol"]]
    if b.estado not in permitido: err(403, f"El rol {u['rol']} no puede pasar la solicitud a {b.estado}")
    if b.estado not in reglas.TRANSICIONES[s["estado"]]: err(409, f"Transición no permitida: {s['estado']} → {b.estado}")
    db.ex("UPDATE sol_solicitudes SET estado=?,motivo=COALESCE(?,motivo),actualizado=CURRENT_TIMESTAMP WHERE id=?", (b.estado, b.motivo, sid))
    audit.registrar(u["sub"], u["rol"], "CAMBIAR_ESTADO", sid, f"{s['estado']}->{b.estado}", corr(request))
    if b.estado in ("APROBADA", "RECHAZADA", "OBSERVADA"):
        llamar("SRV06", "POST", "/notificaciones", request, "SRV01", json={"clienteId": s["cliente_id"], "asunto": f"Solicitud {sid}: {b.estado}", "mensaje": f"Su solicitud {sid} cambió a {b.estado}.", "ref": sid})
    return vista(db.q1("SELECT * FROM sol_solicitudes WHERE id=?", (sid,)))
