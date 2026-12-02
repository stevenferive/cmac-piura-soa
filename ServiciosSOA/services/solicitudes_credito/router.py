"""SRV01: controlador de composicion del flujo 'registrar solicitud'."""
from datetime import datetime
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from shared.persistence import db
from shared.domain.reglas import TRANSICIONES
from shared import bus, audit
router = APIRouter(prefix="/solicitudes", tags=["SRV01 Solicitudes de Crédito"])
class SolIn(BaseModel):
    clienteId: str; producto: str; monto: float = Field(gt=0); plazoMeses: int = Field(gt=0)
    canal: str = "ASESOR"; origen: str = "CON01"; asesorId: str | None = None
class DecisionIn(BaseModel):
    estado: str; motivo: str = ""
def _pub(r): return {"solicitudId": r["solicitud_id"], "clienteId": r["cliente_id"], "producto": r["producto"], "monto": r["monto"],
    "plazoMeses": r["plazo_meses"], "tea": r["tea"], "cuota": r["cuota"], "canal": r["canal"], "origen": r["origen"],
    "asesorId": r["asesor_id"], "estado": r["estado"], "motivo": r["motivo"], "score": r["score"], "ratioCuotaIngreso": r["ratio"], "creado": r["creado"]}
async def _notificar(sid, cli, evento, msg):
    await bus.call("POST", "/notificaciones", json={"solicitudId": sid, "destinatario": cli["email"], "medio": "EMAIL", "evento": evento, "mensaje": msg})
@router.post("", status_code=201)
async def registrar(b: SolIn):
    val = await bus.call("GET", f"/clientes/{b.clienteId}/validacion")            # SRV02
    if not val["habilitado"]: raise HTTPException(422, {"mensaje": "Cliente no habilitado", "motivos": val["motivos"]})
    sim = await bus.call("POST", "/productos/simulaciones", json={"codigo": b.producto, "monto": b.monto, "plazoMeses": b.plazoMeses})  # SRV04
    sid = db.next_id("SOL", "sol_solicitudes")
    ahora = datetime.now().isoformat(timespec="seconds")
    db.run("INSERT INTO sol_solicitudes VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (sid, b.clienteId, b.producto, b.monto, b.plazoMeses,
           sim["tea"], sim["cuota"], b.canal, b.origen, b.asesorId, "REGISTRADA", None, None, None, ahora), commit=True)
    ev = await bus.call("POST", "/riesgo/evaluaciones", json={"clienteId": b.clienteId, "monto": b.monto, "cuota": sim["cuota"], "solicitudRef": sid})  # SRV03
    estado, motivo = {"APROBAR": ("APROBADA", "Aprobación automática por política de riesgo"),
                      "RECHAZAR": ("RECHAZADA", "Riesgo alto: score o capacidad de pago insuficientes"),
                      "COMITE": ("EN_COMITE", "Requiere decisión del comité de créditos")}[ev["recomendacion"]]
    db.run("UPDATE sol_solicitudes SET estado=?, motivo=?, score=?, ratio=? WHERE solicitud_id=?", (estado, motivo, ev["score"], ev["ratioCuotaIngreso"], sid), commit=True)
    audit.evento("SOLICITUD_REGISTRADA", "solicitud", sid, {"cliente": b.clienteId, "monto": b.monto, "canal": b.canal, "decision": estado, "score": ev["score"]})
    await _notificar(sid, val, "SOLICITUD_" + estado, f"Su solicitud {sid} quedó en estado {estado}.")                       # SRV06
    return _pub(db.run("SELECT * FROM sol_solicitudes WHERE solicitud_id=?", (sid,), one=True)) | {"evaluacionId": ev["evaluacionId"]}
@router.get("")
def listar(clienteId: str | None = None, estado: str | None = None, origen: str | None = None, asesorId: str | None = None):
    rows = db.run("SELECT * FROM sol_solicitudes ORDER BY solicitud_id DESC")
    return [_pub(r) for r in rows if (not clienteId or r["cliente_id"] == clienteId) and (not estado or r["estado"] == estado)
            and (not origen or r["origen"] == origen) and (not asesorId or r["asesor_id"] == asesorId)]
@router.get("/{sid}")
def obtener(sid: str):
    r = db.run("SELECT * FROM sol_solicitudes WHERE solicitud_id=?", (sid,), one=True)
    if not r: raise HTTPException(404, "Solicitud no existe")
    return _pub(r)
@router.patch("/{sid}/estado")
async def cambiar_estado(sid: str, b: DecisionIn):
    r = db.run("SELECT * FROM sol_solicitudes WHERE solicitud_id=?", (sid,), one=True)
    if not r: raise HTTPException(404, "Solicitud no existe")
    if b.estado not in TRANSICIONES.get(r["estado"], set()):
        raise HTTPException(409, f"Transición no permitida: {r['estado']} → {b.estado}")
    db.run("UPDATE sol_solicitudes SET estado=?, motivo=? WHERE solicitud_id=?", (b.estado, b.motivo or r["motivo"], sid), commit=True)
    audit.evento("SOLICITUD_CAMBIO_ESTADO", "solicitud", sid, {"de": r["estado"], "a": b.estado, "motivo": b.motivo})
    cli = await bus.call("GET", f"/clientes/{r['cliente_id']}/validacion")
    await _notificar(sid, cli, "SOLICITUD_" + b.estado, f"Su solicitud {sid} cambió a {b.estado}.")
    return _pub(db.run("SELECT * FROM sol_solicitudes WHERE solicitud_id=?", (sid,), one=True))
