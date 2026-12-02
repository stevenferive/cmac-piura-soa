"""Transformaciones del ESB: modelo del canal digital -> modelo canonico de SRV01."""
def solicitud_digital_a_canonico(body, ctx):
    # La app envia {dniSocio, tipoCredito, importe, cuotas}; el canonico usa clienteId/producto/monto/plazoMeses
    if body and "tipoCredito" in body:
        body = {"clienteId": ctx["cliente"], "producto": body["tipoCredito"], "monto": body["importe"], "plazoMeses": body["cuotas"]}
    return body
def completar_origen_canal(body, ctx):
    if isinstance(body, dict) and "monto" in body:
        body.setdefault("origen", ctx["consumidor"]); body.setdefault("canal", ctx["canal"]); body.setdefault("asesorId", ctx["usuario"])
    return body
def forzar_origen_digital(body, ctx):
    if isinstance(body, dict): body["origen"], body["canal"] = ctx["consumidor"], ctx["canal"]
    return body
def filtrar_por_cliente(data, ctx):
    """CON02: cada socio solo ve sus propios registros (listas filtradas; un registro ajeno se trata como inexistente)."""
    if not ctx.get("cliente"): return data
    # Filtro ESTRICTO: un registro sin clienteId no se puede atribuir al socio, por lo tanto no se muestra.
    if isinstance(data, list): return [d for d in data if d.get("clienteId") == ctx["cliente"]]
    if isinstance(data, dict) and data.get("clienteId") != ctx["cliente"]: return NO_ENCONTRADO
    return data
NO_ENCONTRADO = object()   # marca que el ESB convierte en 404 para no revelar que el registro existe
REQ = {"solicitud_digital_a_canonico": solicitud_digital_a_canonico, "completar_origen_canal": completar_origen_canal}
RESP = {"filtrar_por_cliente": filtrar_por_cliente}
