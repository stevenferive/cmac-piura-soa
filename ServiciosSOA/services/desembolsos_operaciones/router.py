from datetime import datetime
import uuid
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from shared.persistence import db
from shared import bus, audit
router = APIRouter(prefix="/desembolsos", tags=["SRV05 Desembolsos y Operaciones"])
class DesIn(BaseModel):
    solicitudId: str; cuentaDestino: str
@router.post("", status_code=201)
async def desembolsar(b: DesIn):
    s = await bus.call("GET", f"/solicitudes/{b.solicitudId}")
    if s["estado"] != "APROBADA": raise HTTPException(409, f"La solicitud está {s['estado']}; solo se desembolsa APROBADA")
    did = db.next_id("DES", "des_desembolsos"); op = "OP-" + uuid.uuid4().hex[:8].upper()
    db.run("INSERT INTO des_desembolsos VALUES(?,?,?,?,?,?,?)", (did, b.solicitudId, s["monto"], b.cuentaDestino, "EJECUTADO", op,
           datetime.now().isoformat(timespec="seconds")), commit=True)
    audit.evento("DESEMBOLSO_EJECUTADO", "desembolso", did, {"solicitud": b.solicitudId, "monto": s["monto"], "operacion": op})
    await bus.call("PATCH", f"/solicitudes/{b.solicitudId}/estado", json={"estado": "DESEMBOLSADA", "motivo": f"Desembolso {did}"})
    return {"desembolsoId": did, "solicitudId": b.solicitudId, "monto": s["monto"], "cuentaDestino": b.cuentaDestino, "estado": "EJECUTADO", "operacion": op}
def _con_cliente(rows):
    """Agrega clienteId (derivado de la solicitud) para que el ESB pueda aislar los datos por socio."""
    m = {r["solicitud_id"]: r["cliente_id"] for r in db.run("SELECT solicitud_id, cliente_id FROM sol_solicitudes")}
    return [r | {"clienteId": m.get(r["solicitud_id"])} for r in rows]
@router.get("")
def listar(solicitudId: str | None = None):
    return _con_cliente([r for r in db.run("SELECT * FROM des_desembolsos ORDER BY desembolso_id DESC") if not solicitudId or r["solicitud_id"] == solicitudId])
@router.get("/{did}")
def obtener(did: str):
    r = db.run("SELECT * FROM des_desembolsos WHERE desembolso_id=?", (did,), one=True)
    if not r: raise HTTPException(404, "Desembolso no existe")
    return _con_cliente([r])[0]
