"""Pruebas automatizadas: autenticacion, autorizacion, flujo integrado, transformaciones, auditoria, legado y seguridad."""
import time
from conftest import K1, K2
from shared import security
E = "/esb/v1"
# ---------- autenticacion ----------
def test_sin_api_key_401(client): assert client.get(E + "/solicitudes").status_code == 401
def test_sin_token_401(client): assert client.get(E + "/solicitudes", headers={"X-Api-Key": K1}).status_code == 401
def test_login_clave_incorrecta_401(client):
    r = client.post(E + "/auth/login", json={"usuario": "asesor1", "clave": "mala"}, headers={"X-Api-Key": K1}); assert r.status_code == 401
def test_login_usuario_de_otro_canal_401(client):
    r = client.post(E + "/auth/login", json={"usuario": "41000001", "clave": "Socio#0001"}, headers={"X-Api-Key": K1}); assert r.status_code == 401
def test_token_de_otro_consumidor_403(client, tok):
    h = {"X-Api-Key": K2, "Authorization": tok["asesor"]["Authorization"]}; assert client.get(E + "/solicitudes", headers=h).status_code == 403
def test_token_manipulado_401(client, tok):
    t = tok["asesor"]["Authorization"]; mal = t[:-3] + ("AAA" if not t.endswith("AAA") else "BBB")
    assert client.get(E + "/solicitudes", headers={"X-Api-Key": K1, "Authorization": mal}).status_code == 401
def test_token_expirado_401(client):
    t = security.emitir_token({"sub": "asesor1", "rol": "asesor", "con": "CON01"}, ttl=-5)
    assert client.get(E + "/solicitudes", headers={"X-Api-Key": K1, "Authorization": "Bearer " + t}).status_code == 401
def test_token_alg_none_rechazado(client):
    import base64, json
    b = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()
    t = b({"alg": "none"}) + "." + b({"sub": "admin1", "rol": "admin", "con": "CON01", "exp": 9999999999}) + "."
    assert client.get(E + "/auditoria/trazas", headers={"X-Api-Key": K1, "Authorization": "Bearer " + t}).status_code == 401
def test_hash_pbkdf2():
    h = security.hash_clave("abc"); assert h.startswith("pbkdf2$") and security.verificar_clave("abc", h) and not security.verificar_clave("abd", h)
def test_bloqueo_por_intentos(client):
    from esb import gateway
    gateway.lim_login.reiniciar(); codes = [client.post(E + "/auth/login", json={"usuario": "zz", "clave": "x"}, headers={"X-Api-Key": K1}).status_code for _ in range(7)]
    assert codes[:5] == [401] * 5 and codes[5] == 429; gateway.lim_login.reiniciar()
# ---------- flujo integrado ----------
def test_flujo_completo(client, tok):
    sim = client.post(E + "/productos/simulaciones", json={"codigo": "CRE-PYME", "monto": 8000, "plazoMeses": 24}, headers=tok["asesor"]); assert sim.status_code == 200
    r = client.post(E + "/solicitudes", json={"clienteId": "CLI-0001", "producto": "CRE-PYME", "monto": 8000, "plazoMeses": 24}, headers=tok["asesor"])
    assert r.status_code == 201; d = r.json()["data"]
    assert d["estado"] == "APROBADA" and d["asesorId"] == "asesor1" and d["origen"] == "CON01"
    assert r.json()["meta"]["correlationId"].startswith("COR-")
    des = client.post(E + "/desembolsos", json={"solicitudId": d["solicitudId"], "cuentaDestino": "AHO-1"}, headers=tok["asesor"]); assert des.status_code == 201
    assert client.get(E + f"/solicitudes/{d['solicitudId']}", headers=tok["asesor"]).json()["data"]["estado"] == "DESEMBOLSADA"
def test_cliente_suspendido_422(client, tok):
    r = client.post(E + "/solicitudes", json={"clienteId": "CLI-0005", "producto": "CRE-CONS", "monto": 2000, "plazoMeses": 12}, headers=tok["asesor"]); assert r.status_code == 422
def test_transicion_invalida_409(client, tok):
    r = client.post(E + "/solicitudes", json={"clienteId": "CLI-0004", "producto": "CRE-CONS", "monto": 12000, "plazoMeses": 24}, headers=tok["asesor"]).json()["data"]
    assert r["estado"] == "RECHAZADA"
    assert client.patch(E + f"/solicitudes/{r['solicitudId']}/estado", json={"estado": "APROBADA"}, headers=tok["asesor"]).status_code == 409
# ---------- canal digital: transformacion y aislamiento ----------
def test_canal_digital_transforma_y_fuerza_cliente_del_token(client, tok):
    r = client.post(E + "/solicitudes", json={"dniSocio": "41000002", "tipoCredito": "CRE-PYME", "importe": 3000, "cuotas": 12}, headers=tok["socio2"])
    assert r.status_code == 201 and r.json()["data"]["clienteId"] == "CLI-0002" and r.json()["data"]["origen"] == "CON02"
    assert "solicitud_digital_a_canonico" in r.json()["meta"]["transformaciones"]
def test_x_cliente_falsificado_no_tiene_efecto(client, tok):
    h = dict(tok["socio1"]) | {"X-Cliente": "CLI-0002"}
    r = client.get(E + "/solicitudes", headers=h); assert r.status_code == 200 and all(s["clienteId"] == "CLI-0001" for s in r.json()["data"])
def test_socio_no_ve_solicitud_ajena_404(client, tok):
    sid = client.post(E + "/solicitudes", json={"clienteId": "CLI-0001", "producto": "CRE-PYME", "monto": 1500, "plazoMeses": 12}, headers=tok["asesor"]).json()["data"]["solicitudId"]
    assert client.get(E + f"/solicitudes/{sid}", headers=tok["socio2"]).status_code == 404
    assert client.get(E + f"/solicitudes/{sid}", headers=tok["socio1"]).status_code == 200
def test_socio_sin_permiso_riesgo_403(client, tok):
    assert client.post(E + "/riesgo/evaluaciones", json={"clienteId": "CLI-0001", "monto": 1, "cuota": 1}, headers=tok["socio1"]).status_code == 403
def test_auditor_solo_lectura(client, tok):
    assert client.get(E + "/solicitudes", headers=tok["auditor"]).status_code == 200
    assert client.post(E + "/solicitudes", json={"clienteId": "CLI-0001", "producto": "CRE-PYME", "monto": 1000, "plazoMeses": 12}, headers=tok["auditor"]).status_code == 403
def test_json_invalido_400(client, tok):
    h = tok["asesor"] | {"Content-Type": "application/json"}; assert client.post(E + "/solicitudes", content="{no-json", headers=h).status_code == 400
# ---------- auditoria ----------
def test_auditoria_protegida(client, tok):
    assert client.get(E + "/auditoria/trazas").status_code == 401
    assert client.get(E + "/auditoria/trazas", headers=tok["asesor"]).status_code == 403
    assert client.get(E + "/auditoria/trazas", headers=tok["auditor"]).status_code == 200
def test_auditoria_registra_401_y_eventos_de_negocio(client, tok):
    client.get(E + "/solicitudes", headers={"X-Api-Key": "mala"})
    tr = client.get(E + "/auditoria/trazas?limit=200", headers=tok["auditor"]).json()["data"]
    assert any(t["estado"] == 401 and t["consumidor"] == "?" for t in tr)
    ev = client.get(E + "/auditoria/eventos?limit=200", headers=tok["auditor"]).json()["data"]
    nombres = {e["evento"] for e in ev}
    assert {"LOGIN_OK", "LOGIN_FALLIDO", "SOLICITUD_REGISTRADA", "DESEMBOLSO_EJECUTADO"} <= nombres
    reg = next(e for e in ev if e["evento"] == "SOLICITUD_REGISTRADA"); assert reg["usuario"] and reg["correlacion"].startswith("COR-")
def test_resumen_kpi(client, tok):
    d = client.get(E + "/auditoria/resumen", headers=tok["auditor"]).json()["data"]; assert d["peticiones"] > 0 and d["p95Ms"] is not None
# ---------- catalogo ----------
def test_catalogo_servicios(client, tok):
    c = client.get(E + "/catalogo", headers=tok["asesor"]).json()["data"]; assert {s["codigo"] for s in c} >= {"SRV01", "SRV06", "LEG01"}
# ---------- core legado SOAP ----------
def test_legado_soap_a_json(client, tok):
    r = client.get(E + "/legado/posicion/41000001", headers=tok["asesor"]); d = r.json()["data"]
    assert r.status_code == 200 and d["agencia"] == "Piura-Principal" and d["saldoAhorros"] == 5200.5 and d["origen"]["protocolo"].startswith("SOAP")
def test_legado_wsdl(client):
    r = client.get("/legacy/wsdl"); assert r.status_code == 200 and "ConsultarPosicionSocio" in r.text
def test_legado_socio_solo_su_dni(client, tok):
    assert client.get(E + "/legado/posicion/41000001", headers=tok["socio1"]).status_code == 200
    assert client.get(E + "/legado/posicion/41000002", headers=tok["socio1"]).status_code == 404
def test_legado_dni_invalido_422_y_desconocido_404(client, tok):
    assert client.get(E + "/legado/posicion/abc", headers=tok["asesor"]).status_code == 422
    assert client.get(E + "/legado/posicion/99999999", headers=tok["asesor"]).status_code == 404
def test_legado_reintento_y_degradacion(client, tok):
    client.get(E + "/legado/posicion/41000002", headers=tok["asesor"])                    # llena el respaldo
    assert client.post(E + "/admin/legado/falla", json={"fallos": 1}, headers=tok["admin"]).status_code == 200
    r = client.get(E + "/legado/posicion/41000002", headers=tok["asesor"]).json()["data"]; assert r["origen"]["intentos"] == 2 and not r["origen"]["degradado"]
    client.post(E + "/admin/legado/falla", json={"fallos": 6}, headers=tok["admin"])
    r = client.get(E + "/legado/posicion/41000002", headers=tok["asesor"]).json()["data"]; assert r["origen"]["degradado"] and r["origen"]["fuente"] == "CACHE"
    r = client.get(E + "/legado/posicion/41000006", headers=tok["asesor"]); assert r.status_code == 503      # sin respaldo: falla controlada
    client.post(E + "/admin/legado/falla", json={"fallos": 0}, headers=tok["admin"])
def test_admin_falla_solo_admin(client, tok): assert client.post(E + "/admin/legado/falla", json={"fallos": 1}, headers=tok["auditor"]).status_code == 403
def test_xxe_rechazado():
    import pytest
    from esb.adaptador_legado import _parsear
    with pytest.raises(ValueError): _parsear('<!DOCTYPE x [<!ENTITY a "b">]><x/>')
# ---------- seguridad HTTP ----------
def test_cabeceras_de_seguridad(client):
    h = client.get("/health").headers; assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY"
def test_cors_origen_no_permitido(client):
    r = client.options(E + "/solicitudes", headers={"Origin": "https://malo.example", "Access-Control-Request-Method": "GET"}); assert "access-control-allow-origin" not in r.headers
def test_cors_origen_permitido(client):
    r = client.options(E + "/solicitudes", headers={"Origin": "https://localhost", "Access-Control-Request-Method": "GET"}); assert r.headers.get("access-control-allow-origin") == "https://localhost"
def test_limite_de_tasa(client, tok):
    from esb import gateway
    gateway.lim_api.max = 3; gateway.lim_api.reiniciar()
    c = [client.get(E + "/clientes", headers=tok["asesor"]).status_code for _ in range(5)]; gateway.lim_api.max = 0
    assert c[:3] == [200] * 3 and c[3] == 429
def test_health(client): assert client.get("/health").json()["estado"] == "UP"
# ---------- aislamiento por socio en desembolsos y notificaciones ----------
def test_socio_solo_ve_sus_notificaciones_y_desembolsos(client, tok):
    sid = client.post(E + "/solicitudes", json={"clienteId": "CLI-0001", "producto": "CRE-PYME", "monto": 2000, "plazoMeses": 12}, headers=tok["asesor"]).json()["data"]["solicitudId"]
    client.post(E + "/desembolsos", json={"solicitudId": sid, "cuentaDestino": "AHO-9"}, headers=tok["asesor"])
    n1 = client.get(E + "/notificaciones", headers=tok["socio1"]).json()["data"]; n2 = client.get(E + "/notificaciones", headers=tok["socio2"]).json()["data"]
    assert any(n["solicitud_id"] == sid for n in n1) and not any(n["solicitud_id"] == sid for n in n2) and all(n["clienteId"] == "CLI-0001" for n in n1)
    d1 = client.get(E + "/desembolsos", headers=tok["socio1"]).json()["data"]; d2 = client.get(E + "/desembolsos", headers=tok["socio2"]).json()["data"]
    assert any(d["solicitud_id"] == sid for d in d1) and not any(d["solicitud_id"] == sid for d in d2)
# ---------- registro, politica de clave, usuarios, permisos y explorador de BD ----------
def test_politica_publica(client):
    r = client.get(E + "/auth/politica", headers={"X-Api-Key": K2}); assert r.status_code == 200 and r.json()["data"]["minimo"] == 10
def test_clave_debil_rechazada_y_registrada(client, tok):
    r = client.post(E + "/auth/registro", json={"dni": "41000003", "clave": "abc"}, headers={"X-Api-Key": K2}); d = r.json()["data"]
    assert r.status_code == 422 and "Mínimo 10 caracteres" in d["incumple"] and "Al menos una mayúscula" in d["incumple"]
    ev = client.get(E + "/auditoria/eventos?limit=300", headers=tok["auditor"]).json()["data"]
    e = next(x for x in ev if x["evento"] == "REGISTRO_RECHAZADO"); assert '"longitudClave": 3' in e["detalle"] and '"abc"' not in e["detalle"]
def test_registro_y_login_de_socio_nuevo(client, tok):
    r = client.post(E + "/auth/registro", json={"dni": "41000003", "clave": "Chira#Agro2026"}, headers={"X-Api-Key": K2}); assert r.status_code == 201
    assert client.post(E + "/auth/registro", json={"dni": "41000003", "clave": "Chira#Agro2026"}, headers={"X-Api-Key": K2}).status_code == 409
    l = client.post(E + "/auth/login", json={"usuario": "41000003", "clave": "Chira#Agro2026"}, headers={"X-Api-Key": K2}); assert l.status_code == 200 and l.json()["data"]["usuario"]["clienteId"] == "CLI-0003"
    ev = client.get(E + "/auditoria/eventos?limit=300", headers=tok["auditor"]).json()["data"]
    reg = next(x for x in ev if x["evento"] == "USUARIO_REGISTRADO" and x["entidad_id"] == "41000003"); assert '"longitudClave": 14' in reg["detalle"] and "Chira#Agro2026" not in reg["detalle"]
def test_registro_dni_inexistente_y_canal_equivocado(client):
    assert client.post(E + "/auth/registro", json={"dni": "99999999", "clave": "Valida#Clave1"}, headers={"X-Api-Key": K2}).status_code == 404
    assert client.post(E + "/auth/registro", json={"dni": "41000006", "clave": "Valida#Clave1"}, headers={"X-Api-Key": K1}).status_code == 403
def test_admin_crea_usuario_y_lo_desactiva(client, tok):
    r = client.post(E + "/admin/usuarios", json={"usuario": "asesor2", "clave": "Mesa#Piura2026", "nombre": "Asesor Dos", "rol": "asesor"}, headers=tok["admin"]); assert r.status_code == 201
    assert client.post(E + "/admin/usuarios", json={"usuario": "asesor3", "clave": "corta", "nombre": "X", "rol": "asesor"}, headers=tok["admin"]).status_code == 422
    assert client.post(E + "/admin/usuarios", json={"usuario": "asesor4", "clave": "Mesa#Piura2027", "nombre": "X", "rol": "admin"}, headers=tok["admin"]).status_code == 422
    assert client.post(E + "/admin/usuarios", json={"usuario": "asesor5", "clave": "Mesa#Piura2028", "nombre": "X", "rol": "asesor"}, headers=tok["asesor"]).status_code == 403
    assert client.post(E + "/auth/login", json={"usuario": "asesor2", "clave": "Mesa#Piura2026"}, headers={"X-Api-Key": K1}).status_code == 200
    assert client.post(E + "/admin/usuarios/asesor2/estado", json={"activo": False}, headers=tok["admin"]).status_code == 200
    assert client.post(E + "/auth/login", json={"usuario": "asesor2", "clave": "Mesa#Piura2026"}, headers={"X-Api-Key": K1}).status_code == 401
def test_listado_usuarios_sin_hash(client, tok):
    d = client.get(E + "/admin/usuarios", headers=tok["auditor"]).json()["data"]; assert any(u["usuario"] == "asesor1" and u["accesosOk"] >= 1 for u in d)
    assert all("clave_hash" not in u and u["algoritmo"] == "PBKDF2-SHA256" for u in d)
    assert client.get(E + "/admin/usuarios", headers=tok["asesor"]).status_code == 403
def test_explorador_bd_enmascara_hash(client, tok):
    d = client.get(E + "/admin/bd/resumen", headers=tok["admin"]).json()["data"]; assert d["motor"] in ("sqlite", "postgresql") and len(d["dominios"]) == 3
    seg = next(t for dom in d["dominios"] for t in dom["tablas"] if t["tabla"] == "seg_usuarios"); assert seg["filas"] >= 7 and all("••••" in f["clave_hash"] for f in seg["ultimas"])
    assert client.get(E + "/admin/bd/resumen", headers=tok["socio1"]).status_code == 403
def test_permisos_y_eventos_de_denegacion(client, tok):
    client.post(E + "/riesgo/evaluaciones", json={"clienteId": "CLI-0001", "monto": 1, "cuota": 1}, headers=tok["socio1"])
    ev = client.get(E + "/auditoria/eventos?limit=300", headers=tok["auditor"]).json()["data"]
    den = next(e for e in ev if e["evento"] == "ACCESO_DENEGADO" and e["usuario"] == "41000001"); assert "riesgo" in den["entidad_id"] and "POST" in den["detalle"]
    p = client.get(E + "/admin/permisos", headers=tok["auditor"]).json()["data"]; assert any(f["ruta"].endswith("/riesgo") and f["socio"] == [] for f in p)
def test_afiliacion_flujo_completo(client, tok):
    from esb import gateway, extras
    gateway.lim_login.reiniciar(); extras.lim_afi.reiniciar()
    h2 = {"X-Api-Key": K2}
    r = client.post(E + "/afiliaciones", json={"dni": "72087241", "nombre": "Steven Febre Rivera", "ingresoMensual": 3500, "telefono": "987654321"}, headers=h2); assert r.status_code == 201, r.text
    aid = r.json()["data"]["afiliacionId"]
    assert client.post(E + "/auth/registro", json={"dni": "72087241", "clave": "Nueva#Clave2026"}, headers=h2).status_code == 404       # aun no es socio
    assert client.get(E + "/afiliaciones/72087241", headers=h2).json()["data"]["estado"] == "PENDIENTE"
    assert client.get(E + "/admin/afiliaciones", headers=h2).status_code == 401
    assert client.post(E + f"/admin/afiliaciones/{aid}/resolver", json={"aprobar": True}, headers={"X-Api-Key": K1, **tok["auditor"]}).status_code == 403
    ok = client.post(E + f"/admin/afiliaciones/{aid}/resolver", json={"aprobar": True}, headers={"X-Api-Key": K1, **tok["asesor"]}); assert ok.status_code == 200 and ok.json()["data"]["clienteId"].startswith("CLI-")
    assert client.post(E + "/auth/registro", json={"dni": "72087241", "clave": "Nueva#Clave2026"}, headers=h2).status_code == 201           # ahora si puede crear cuenta
    assert client.post(E + f"/admin/afiliaciones/{aid}/resolver", json={"aprobar": False}, headers={"X-Api-Key": K1, **tok["asesor"]}).status_code == 409
def test_monitor_en_vivo(client, tok):
    r = client.get(E + "/admin/monitor", headers={"X-Api-Key": K1, **tok["asesor"]}); assert r.status_code == 200
    d = r.json()["data"]; assert {s["codigo"] for s in d["servicios"]} >= {"SRV01", "SRV06", "LEG01"} and d["entorno"]["motorBD"] and d["enlaces"]
    assert client.get(E + "/admin/monitor", headers={"X-Api-Key": K2, **tok["socio1"]}).status_code == 403
def test_asistente_virtual(client, tok):
    h2 = {"X-Api-Key": K2}
    r = client.post(E + "/asistente", json={"mensaje": "simular 8000 soles a 24 meses"}, headers=h2); assert r.status_code == 200 and "426" in r.json()["data"]["respuesta"]
    assert "Créditos" in client.post(E + "/asistente", json={"mensaje": "qué créditos tienen"}, headers=h2).json()["data"]["respuesta"]
    assert client.post(E + "/asistente", json={"mensaje": "hola"}).status_code == 401
