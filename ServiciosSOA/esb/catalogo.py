"""Registro/catalogo de servicios (analogo UDDI): que servicios existen, version, contrato, estado y quien puede consumirlos."""
SERVICIOS = [
 ("SRV01", "Solicitudes de Crédito", "1.0.0", "Orquesta el flujo de registro de solicitud (SRV02→SRV04→SRV03→SRV06)", "orquestación", "/srv/openapi.json#SRV01"),
 ("SRV02", "Clientes y Socios", "1.0.0", "Datos maestros y validación de elegibilidad del socio", "entidad", "/srv/openapi.json#SRV02"),
 ("SRV03", "Evaluación de Riesgo", "1.0.0", "Score, ratio cuota/ingreso y recomendación APROBAR/COMITÉ/RECHAZAR", "utilidad", "/srv/openapi.json#SRV03"),
 ("SRV04", "Productos y Simulación", "1.0.0", "Catálogo de productos y cuota por método francés", "entidad", "/srv/openapi.json#SRV04"),
 ("SRV05", "Desembolsos y Operaciones", "1.0.0", "Desembolso de solicitudes aprobadas", "orquestación", "/srv/openapi.json#SRV05"),
 ("SRV06", "Notificaciones", "1.0.0", "Envío (simulado) de avisos al socio", "utilidad", "/srv/openapi.json#SRV06"),
 ("LEG01", "Core bancario legado (adaptador)", "1.0.0", "Posición consolidada del socio vía SOAP/XML con reintento y degradación", "adaptador", "/legacy/wsdl"),
]
def listar(cfg):
    rutas = {r["servicio"]: r for r in cfg["rutas"]}
    out = []
    for cod, nombre, ver, desc, tipo, contrato in SERVICIOS:
        r = rutas.get(cod)
        out.append({"codigo": cod, "nombre": nombre, "version": ver, "descripcion": desc, "tipo": tipo, "contrato": contrato, "estado": "ACTIVO",
                    "endpointEsb": f"/esb/v1/{r['prefijo']}" if r else "/esb/v1/legado/posicion/{dni}",
                    "consumidores": ({c: m for c, m in r["metodos"].items() if m} if r else {"CON01": ["GET"], "CON02": ["GET (solo su propio DNI)"]}),
                    "protocolo": "REST/JSON" if r else "SOAP/XML (traducido a REST/JSON por el ESB)"})
    return out
