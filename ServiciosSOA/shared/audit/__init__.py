"""Auditoria: trazas tecnicas del ESB (aud_operaciones) y eventos de negocio (aud_eventos)."""
import contextvars, json
from datetime import datetime
from shared.persistence import db
ctx_cor = contextvars.ContextVar("correlacion", default=None)
ctx_usr = contextvars.ContextVar("usuario", default=None)
def _ahora(): return datetime.now().isoformat(timespec="seconds")
def registrar(correlacion, consumidor, metodo, ruta, servicio, estado, latencia_ms, usuario=None):
    db.run("INSERT INTO aud_operaciones(correlacion,consumidor,metodo,ruta,servicio,estado,latencia_ms,creado,usuario) VALUES(?,?,?,?,?,?,?,?,?)",
           (correlacion, consumidor, metodo, ruta, servicio, estado, latencia_ms, _ahora(), usuario), commit=True)
def evento(evento, entidad, entidad_id, detalle=None):
    """Evento de negocio (quien hizo que sobre que). Toma correlacion y usuario del contexto de la peticion."""
    db.run("INSERT INTO aud_eventos(correlacion,usuario,evento,entidad,entidad_id,detalle,creado) VALUES(?,?,?,?,?,?,?)",
           (ctx_cor.get(), ctx_usr.get(), evento, entidad, entidad_id, json.dumps(detalle, ensure_ascii=False) if detalle else None, _ahora()), commit=True)
