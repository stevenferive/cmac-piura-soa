"""SIMULACION de un core bancario LEGADO (sistema heredado) que solo habla SOAP/XML.
No es un sistema real de ninguna entidad: es un doble de prueba para demostrar la integracion hibrida SOA
(el ESB traduce JSON/REST <-> XML/SOAP).  Contrato: GET /wsdl.   Operacion: ConsultarPosicionSocio."""
from fastapi import FastAPI, Request, Response
from xml.sax.saxutils import escape
import re
NS = "urn:cmac:legado:core:v1"
DATOS = {  # DNI -> posicion consolidada en el core heredado (datos ficticios)
 "41000001": ("Piura-Principal", 5200.50, 1, 0), "41000002": ("Sullana", 18450.00, 2, 0),
 "41000003": ("Piura-Principal", 96200.00, 3, 5), "41000004": ("Paita", 310.25, 1, 0),
 "41000005": ("Piura-Principal", 12.00, 1, 45), "41000006": ("Paita", 40100.00, 2, 0)}
ESTADO = {"fallos_pendientes": 0, "llamadas": 0}      # permite inyectar fallos para demostrar reintento/compensacion
WSDL = f"""<?xml version="1.0" encoding="UTF-8"?>
<definitions xmlns="http://schemas.xmlsoap.org/wsdl/" xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
  xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:tns="{NS}" targetNamespace="{NS}" name="CoreBancarioLegado">
  <types><xsd:schema targetNamespace="{NS}">
    <xsd:element name="ConsultarPosicionSocioRequest"><xsd:complexType><xsd:sequence>
      <xsd:element name="dni" type="xsd:string"/></xsd:sequence></xsd:complexType></xsd:element>
    <xsd:element name="ConsultarPosicionSocioResponse"><xsd:complexType><xsd:sequence>
      <xsd:element name="agencia" type="xsd:string"/><xsd:element name="saldoAhorros" type="xsd:decimal"/>
      <xsd:element name="creditosVigentes" type="xsd:int"/><xsd:element name="diasMoraMax" type="xsd:int"/>
    </xsd:sequence></xsd:complexType></xsd:element></xsd:schema></types>
  <message name="Req"><part name="p" element="tns:ConsultarPosicionSocioRequest"/></message>
  <message name="Res"><part name="p" element="tns:ConsultarPosicionSocioResponse"/></message>
  <portType name="CorePT"><operation name="ConsultarPosicionSocio"><input message="tns:Req"/><output message="tns:Res"/></operation></portType>
  <binding name="CoreSoap" type="tns:CorePT"><soap:binding style="document" transport="http://schemas.xmlsoap.org/soap/http"/>
    <operation name="ConsultarPosicionSocio"><soap:operation soapAction="{NS}#ConsultarPosicionSocio"/>
    <input><soap:body use="literal"/></input><output><soap:body use="literal"/></output></operation></binding>
  <service name="CoreBancarioService"><port name="CorePort" binding="tns:CoreSoap"><soap:address location="/legacy/soap"/></port></service>
</definitions>"""
def _fault(code, msg):
    return Response(f'<?xml version="1.0"?><soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"><soap:Body><soap:Fault>'
                    f'<faultcode>{code}</faultcode><faultstring>{escape(msg)}</faultstring></soap:Fault></soap:Body></soap:Envelope>',
                    media_type="text/xml", status_code=500)
app = FastAPI(title="Core bancario LEGADO (simulado, SOAP)", docs_url=None, redoc_url=None, openapi_url=None)
@app.get("/wsdl")
def wsdl(): return Response(WSDL, media_type="text/xml")
@app.post("/soap")
async def soap(request: Request):
    ESTADO["llamadas"] += 1
    if ESTADO["fallos_pendientes"] > 0:
        ESTADO["fallos_pendientes"] -= 1
        return _fault("soap:Server", "Core en mantenimiento (falla inyectada)")
    raw = (await request.body()).decode("utf-8", "replace")
    m = re.search(r"<(?:\w+:)?dni>(\d{8})</(?:\w+:)?dni>", raw)
    if not m: return _fault("soap:Client", "dni invalido")
    if m.group(1) not in DATOS: return _fault("soap:Client", "Socio no registrado en el core")
    ag, saldo, cred, mora = DATOS[m.group(1)]
    return Response(f'<?xml version="1.0" encoding="UTF-8"?><soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"><soap:Body>'
                    f'<ConsultarPosicionSocioResponse xmlns="{NS}"><agencia>{ag}</agencia><saldoAhorros>{saldo:.2f}</saldoAhorros>'
                    f'<creditosVigentes>{cred}</creditosVigentes><diasMoraMax>{mora}</diasMoraMax></ConsultarPosicionSocioResponse>'
                    f'</soap:Body></soap:Envelope>', media_type="text/xml")
