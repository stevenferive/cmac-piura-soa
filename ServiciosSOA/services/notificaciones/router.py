from datetime import datetime
from fastapi import APIRouter
from pydantic import BaseModel
from shared.persistence import db
router = APIRouter(prefix="/notificaciones", tags=["SRV06 Notificaciones"])
class NtfIn(BaseModel):
    solicitudId: str | None = None; destinatario: str; medio: str = "EMAIL"; evento: str; mensaje: str
@router.post("", status_code=202)
def enviar(b: NtfIn):
    nid = db.next_id("NTF", "ntf_notificaciones")
    db.run("INSERT INTO ntf_notificaciones VALUES(?,?,?,?,?,?,?,?)",
           (nid, b.solicitudId, b.destinatario, b.medio, b.evento, b.mensaje, "ENVIADO_SIMULADO", datetime.now().isoformat(timespec="seconds")), commit=True)
    return {"notificacionId": nid, "estado": "ENVIADO_SIMULADO", "medio": b.medio}
@router.get("")
def listar(solicitudId: str | None = None, destinatario: str | None = None):
    m = {r["solicitud_id"]: r["cliente_id"] for r in db.run("SELECT solicitud_id, cliente_id FROM sol_solicitudes")}
    return [r | {"clienteId": m.get(r["solicitud_id"])} for r in db.run("SELECT * FROM ntf_notificaciones ORDER BY notificacion_id DESC")
            if (not solicitudId or r["solicitud_id"] == solicitudId) and (not destinatario or r["destinatario"] == destinatario)]
