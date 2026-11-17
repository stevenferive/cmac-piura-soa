import json
from fastapi import APIRouter, Request
from pydantic import BaseModel
from cmac.persistence import db
from cmac.domain import reglas
from .common import err, requerir, llamar

router = APIRouter(prefix="/riesgo", tags=["SRV03 Evaluación de Riesgo"])

class EvalIn(BaseModel):
    solicitudId: str

@router.post("/evaluar")
def evaluar(b: EvalIn, request: Request):
    requerir(request, "SISTEMA", "ANALISTA", "ASESOR")
    s = db.q1("SELECT * FROM sol_solicitudes WHERE id=?", (b.solicitudId,))
    if not s: err(404, "Solicitud no encontrada")
    perfil = llamar("SRV02", "GET", f"/clientes/{s['cliente_id']}/perfil-riesgo", request, "SRV03")
    ajuste = reglas.score_buro(perfil["idAnonimo"])  # adaptador buró (simulado) con ID anónimo
    r = reglas.evaluar(perfil["scoreBase"], ajuste, perfil["moraDias"], s["cuota"], perfil["ingreso"])
    det = {"scoreBase": perfil["scoreBase"], "ajusteBuro": ajuste, "moraDias": perfil["moraDias"], "ingreso": perfil["ingreso"], "cuota": s["cuota"]}
    db.ex("INSERT INTO rsk_evaluaciones(solicitud_id,score,ratio,recomendacion,detalle) VALUES(?,?,?,?,?)",
          (s["id"], r["score"], r["ratio"], r["recomendacion"], json.dumps(det)))
    return {**r, "solicitudId": s["id"], "detalle": det}

@router.get("/evaluaciones")
def listar(request: Request, solicitudId: str | None = None):
    requerir(request, "ANALISTA", "COMITE", "ADMIN", "ASESOR")
    return db.q("SELECT * FROM rsk_evaluaciones WHERE (? IS NULL OR solicitud_id=?) ORDER BY id DESC LIMIT 50", (solicitudId, solicitudId))
