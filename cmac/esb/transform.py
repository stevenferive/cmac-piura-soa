"""Transformación al modelo canónico: el formato propio de cada canal se adapta antes de llegar al servicio."""
def a_canonico(consumidor: str, metodo: str, ruta: str, cuerpo: dict | None, claims: dict | None):
    """Devuelve (cuerpo_canónico, [transformaciones aplicadas])."""
    t = []
    if cuerpo is None: return cuerpo, t
    if metodo == "POST" and ruta == "/solicitudes":
        if "importe" in cuerpo or "cuotas" in cuerpo or "tipo" in cuerpo:   # formato de la app móvil
            cuerpo = {"clienteId": (claims or {}).get("cid"), "producto": cuerpo.get("tipo"), "monto": cuerpo.get("importe"),
                      "plazoMeses": cuerpo.get("cuotas")}
            t.append("formato_app→canónico")
        if not cuerpo.get("canal"):
            cuerpo["canal"] = consumidor; t.append("completar_origen_canal")
    return cuerpo, t
