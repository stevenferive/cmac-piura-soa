from fastapi import APIRouter, Request
from pydantic import BaseModel, Field
from cmac.persistence import db
from .common import requerir, err

router = APIRouter(prefix="/notificaciones", tags=["SRV06 Notificaciones"])

class NotIn(BaseModel):
    clienteId: str
    asunto: str = Field(max_length=80)
    mensaje: str = Field(max_length=300)
    canal: str = Field(default="PUSH", pattern="^(PUSH|SMS|EMAIL)$")
    ref: str | None = None

@router.post("", status_code=201)
def enviar(b: NotIn, request: Request):
    requerir(request, "SISTEMA", "ASESOR", "ADMIN")
    # Pasarela simulada (SMS/correo/push). No se incluyen datos sensibles en el mensaje.
    nid = db.ex("INSERT INTO ntf_notificaciones(cliente_id,canal,asunto,mensaje,estado,ref) VALUES(?,?,?,?,?,?)",
                (b.clienteId, b.canal, b.asunto, b.mensaje, "ENVIADA", b.ref))
    return {"id": nid, "estado": "ENVIADA", "canal": b.canal}

@router.get("")
def listar(request: Request, clienteId: str | None = None):
    u = requerir(request, "CLIENTE", "ASESOR", "ADMIN")
    cid = u.get("cid") if u["rol"] == "CLIENTE" else clienteId
    return db.q("SELECT * FROM ntf_notificaciones WHERE (? IS NULL OR cliente_id=?) ORDER BY id DESC LIMIT 50", (cid, cid))
