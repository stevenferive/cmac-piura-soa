"""CORE FINANCIERO LEGADO (simulado) - Servicio SOAP 1.1/XML sobre HTTP, estilo sistema central tradicional.
Campos en MAYÚSCULAS, importes como texto, sin JSON, sin OAuth: justo lo que la capa de APIs debe 'traducir'."""
import json, random, re, sys, threading, time, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ESTADO = {"falla": False, "latencia_extra": 0.0, "llamadas": 0}
CUENTAS = {  # nro cuenta -> saldo
    "0010-0000123456": "12450.75", "0010-0000123457": "830.10", "0010-0000123458": "45210.00",
    "0010-0000123459": "150.00", "0010-0000123460": "9800.40", "0010-0000123461": "0.00",
}
OPERACIONES = {}
NS = "http://core.cmac.pe/legacy"

def sobre(cuerpo): return f'<?xml version="1.0" encoding="UTF-8"?><soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"><soap:Body>{cuerpo}</soap:Body></soap:Envelope>'
def fault(msg): return sobre(f'<soap:Fault><faultcode>soap:Server</faultcode><faultstring>{msg}</faultstring></soap:Fault>')
def tag(x, t):
    m = re.search(rf"<(?:\w+:)?{t}>(.*?)</(?:\w+:)?{t}>", x, re.S); return m.group(1).strip() if m else None

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, body, ctype="text/xml; charset=utf-8"):
        b = body.encode(); self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/health":
            self._send(200 if not ESTADO["falla"] else 503, json.dumps({"core": "CORE-LEGADO", "falla_simulada": ESTADO["falla"], **{k: ESTADO[k] for k in ("llamadas",)}}), "application/json")
        else: self._send(404, "no encontrado", "text/plain")
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0)); x = self.rfile.read(n).decode()
        if self.path == "/_admin/falla":
            ESTADO["falla"] = bool(json.loads(x).get("activo")); return self._send(200, json.dumps(ESTADO), "application/json")
        if self.path != "/ws/CoreFinanciero": return self._send(404, "no encontrado", "text/plain")
        ESTADO["llamadas"] += 1
        time.sleep(random.uniform(0.08, 0.25) + ESTADO["latencia_extra"])  # latencia típica de mainframe/host
        if ESTADO["falla"]: return self._send(503, fault("CORE: servicio no disponible (ventana de mantenimiento)"))
        if "ConsultarSaldo" in x:
            cta = tag(x, "NRO_CTA")
            if cta not in CUENTAS: return self._send(500, fault(f"COD_ERR=0042 CUENTA INEXISTENTE {cta}"))
            return self._send(200, sobre(f'<ConsultarSaldoResp xmlns="{NS}"><NRO_CTA>{cta}</NRO_CTA><MTO_SAL>{CUENTAS[cta]}</MTO_SAL><COD_MON>PEN</COD_MON><FEC_PRO>{time.strftime("%Y%m%d")}</FEC_PRO><COD_RET>00</COD_RET></ConsultarSaldoResp>'))
        if "AbrirOperacionCredito" in x:
            ref = tag(x, "REF_EXT")
            if ref in OPERACIONES:  # idempotencia por referencia externa
                op = OPERACIONES[ref]
            else:
                op = f"OP{random.randint(100000,999999)}-{len(OPERACIONES)+1:04d}"; OPERACIONES[ref] = op
            return self._send(200, sobre(f'<AbrirOperacionCreditoResp xmlns="{NS}"><NRO_OPE>{op}</NRO_OPE><COD_CLI>{tag(x,"COD_CLI")}</COD_CLI><MTO_DES>{tag(x,"MTO_DES")}</MTO_DES><IND_ESTADO>VIG</IND_ESTADO><COD_RET>00</COD_RET></AbrirOperacionCreditoResp>'))
        return self._send(500, fault("OPERACION NO SOPORTADA"))

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 9000
    print(f"[CORE-LEGADO] SOAP en http://127.0.0.1:{port}/ws/CoreFinanciero")
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
