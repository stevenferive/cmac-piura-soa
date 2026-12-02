"""Adaptador ESB para el core LEGADO: JSON/REST -> SOAP/XML -> JSON canonico, con reintento y degradacion controlada.
Corresponde al patron de integracion hibrida (S12/S13): proteger el legado, traducir formatos y manejar excepciones."""
import asyncio, re, xml.etree.ElementTree as ET
import httpx
from shared import audit
NS = "urn:cmac:legado:core:v1"
_app = None
_cache = {}                       # ultimo valor bueno por DNI (respaldo ante caida del legado)
REINTENTOS, ESPERA_BASE = 3, 0.05
def set_app(a):
    global _app; _app = a
def _sobre(dni):
    return (f'<?xml version="1.0" encoding="UTF-8"?><soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"><soap:Body>'
            f'<ConsultarPosicionSocioRequest xmlns="{NS}"><dni>{dni}</dni></ConsultarPosicionSocioRequest></soap:Body></soap:Envelope>')
def _parsear(texto):
    if "<!DOCTYPE" in texto or "<!ENTITY" in texto: raise ValueError("XML con DTD rechazado (prevencion XXE)")
    raiz = ET.fromstring(texto)
    r = raiz.find(f".//{{{NS}}}ConsultarPosicionSocioResponse")
    if r is None: raise ValueError("Respuesta SOAP sin cuerpo esperado")
    g = lambda t: r.find(f"{{{NS}}}{t}").text
    return {"agencia": g("agencia"), "saldoAhorros": float(g("saldoAhorros")), "creditosVigentes": int(g("creditosVigentes")), "diasMoraMax": int(g("diasMoraMax"))}
async def consultar_posicion(dni):
    """Devuelve (datos, info). Lanza LookupError si el socio no existe y RuntimeError si no hay servicio ni respaldo."""
    if not re.fullmatch(r"\d{8}", dni or ""): raise ValueError("DNI debe tener 8 dígitos")
    ultimo = None
    for i in range(1, REINTENTOS + 1):
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=_app), base_url="http://legado", timeout=5) as c:
                r = await c.post("/soap", content=_sobre(dni), headers={"Content-Type": "text/xml; charset=utf-8", "SOAPAction": f"{NS}#ConsultarPosicionSocio"})
            if r.status_code == 500 and "Socio no registrado" in r.text: raise LookupError("Socio no registrado en el core legado")
            if r.status_code >= 500: raise RuntimeError(re.sub("<[^>]+>", " ", r.text).strip()[:120] or "Fallo del legado")
            datos = _parsear(r.text); _cache[dni] = datos
            return datos, {"fuente": "LEGADO_SOAP", "intentos": i, "protocolo": "SOAP 1.1 / XML", "degradado": False}
        except LookupError: raise
        except Exception as e:
            ultimo = str(e)
            audit.evento("LEGADO_REINTENTO", "legado", dni, {"intento": i, "error": ultimo})
            if i < REINTENTOS: await asyncio.sleep(ESPERA_BASE * 2 ** (i - 1))
    if dni in _cache:
        audit.evento("LEGADO_DEGRADADO", "legado", dni, {"error": ultimo})
        return _cache[dni], {"fuente": "CACHE", "intentos": REINTENTOS, "protocolo": "SOAP 1.1 / XML", "degradado": True, "aviso": "Core legado no disponible: dato del último consumo exitoso"}
    audit.evento("LEGADO_FALLO", "legado", dni, {"error": ultimo})
    raise RuntimeError(f"Core legado no disponible tras {REINTENTOS} intentos: {ultimo}")
