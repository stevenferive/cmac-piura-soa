"""Capa anticorrupción (ACL): traduce REST/JSON canónico <-> SOAP/XML legado.
Incluye timeout, reintentos con backoff e interruptor (circuit breaker) para tolerar caídas del core."""
import re, time, threading
import httpx
from cmac import config

class CoreNoDisponible(Exception): pass
class CoreError(Exception): pass

class Breaker:
    def __init__(self, umbral=3, espera=12):
        self.umbral, self.espera, self.fallos, self.abierto_hasta, self.l = umbral, espera, 0, 0.0, threading.Lock()
    @property
    def estado(self):
        if time.time() < self.abierto_hasta: return "ABIERTO"
        return "SEMIABIERTO" if self.fallos >= self.umbral else "CERRADO"
    def ok(self):
        with self.l: self.fallos, self.abierto_hasta = 0, 0.0
    def fail(self):
        with self.l:
            self.fallos += 1
            if self.fallos >= self.umbral: self.abierto_hasta = time.time() + self.espera
BREAKER = Breaker()

def _soap(op, campos):
    cuerpo = "".join(f"<{k}>{v}</{k}>" for k, v in campos.items())
    return f'<?xml version="1.0"?><soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"><soap:Body><{op} xmlns="http://core.cmac.pe/legacy">{cuerpo}</{op}></soap:Body></soap:Envelope>'

def _tag(x, t):
    m = re.search(rf"<(?:\w+:)?{t}>(.*?)</(?:\w+:)?{t}>", x, re.S); return m.group(1) if m else None

def _llamar(op, campos, reintentos=2):
    if BREAKER.estado == "ABIERTO":
        raise CoreNoDisponible("Interruptor abierto: core no disponible, se evita saturarlo")
    ultimo = None
    for i in range(reintentos + 1):
        try:
            r = httpx.post(f"{config.CORE_URL}/ws/CoreFinanciero", content=_soap(op, campos),
                           headers={"Content-Type": "text/xml; charset=utf-8", "SOAPAction": op}, timeout=2.0)
            if r.status_code == 503: raise httpx.HTTPError("503 core")
            if r.status_code == 500:
                BREAKER.ok(); raise CoreError(_tag(r.text, "faultstring") or "Error de core")
            BREAKER.ok(); return r.text
        except (httpx.HTTPError, httpx.TimeoutException) as e:
            ultimo = e; BREAKER.fail(); time.sleep(0.15 * (2 ** i))
            if BREAKER.estado == "ABIERTO": break
    raise CoreNoDisponible(f"Core sin respuesta tras reintentos: {ultimo}")

def consultar_saldo(nro_cuenta: str) -> dict:
    x = _llamar("ConsultarSaldo", {"NRO_CTA": nro_cuenta})
    return {"cuenta": _tag(x, "NRO_CTA"), "saldo": float(_tag(x, "MTO_SAL")), "moneda": _tag(x, "COD_MON"),
            "fechaProceso": _tag(x, "FEC_PRO"), "origen": "CORE-LEGADO"}

def abrir_operacion(cliente_id: str, monto: float, plazo: int, tea: float, referencia: str) -> dict:
    x = _llamar("AbrirOperacionCredito", {"COD_CLI": cliente_id, "MTO_DES": f"{monto:.2f}", "NUM_PLZ": plazo,
                                          "PCT_TEA": f"{tea*100:.2f}", "REF_EXT": referencia})
    return {"nroOperacion": _tag(x, "NRO_OPE"), "estado": "VIGENTE", "origen": "CORE-LEGADO"}

def salud() -> dict:
    try:
        r = httpx.get(f"{config.CORE_URL}/health", timeout=1.0)
        return {"estado": "UP" if r.status_code == 200 else "DEGRADADO", "breaker": BREAKER.estado, **r.json()}
    except Exception:
        return {"estado": "DOWN", "breaker": BREAKER.estado}
