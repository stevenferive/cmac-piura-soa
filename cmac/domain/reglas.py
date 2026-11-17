"""Capa de componentes: reglas de negocio puras (sin I/O), fáciles de probar."""
import hashlib

TRANSICIONES = {
    "REGISTRADA": {"EN_COMITE", "APROBADA", "RECHAZADA", "OBSERVADA", "ANULADA"},
    "EN_COMITE": {"APROBADA", "RECHAZADA", "OBSERVADA"},
    "OBSERVADA": {"EN_COMITE", "ANULADA"},
    "APROBADA": {"DESEMBOLSADA", "ANULADA"},
    "RECHAZADA": set(), "DESEMBOLSADA": set(), "ANULADA": set(),
}

def cuota_frances(monto: float, tea: float, n: int) -> float:
    i = (1 + tea) ** (1 / 12) - 1
    return round(monto * i / (1 - (1 + i) ** -n), 2)

def cronograma(monto, tea, n, max_filas=60):
    i = (1 + tea) ** (1 / 12) - 1
    c = cuota_frances(monto, tea, n); saldo = monto; filas = []
    for k in range(1, min(n, max_filas) + 1):
        interes = round(saldo * i, 2); cap = round(c - interes, 2); saldo = round(saldo - cap, 2)
        filas.append({"n": k, "cuota": c, "interes": interes, "capital": cap, "saldo": max(saldo, 0)})
    return filas

def cliente_habilitado(cli: dict):
    motivos = []
    if cli["estado"] != "ACTIVO": motivos.append("Cliente suspendido")
    if cli["mora_dias"] > 30: motivos.append("Mora mayor a 30 días")
    return (not motivos), motivos

def score_buro(dni: str) -> int:
    """Simula consulta a central de riesgos: ajuste determinista -60..+60 a partir del DNI."""
    return int(hashlib.sha256(dni.encode()).hexdigest(), 16) % 121 - 60

def evaluar(score_base: int, ajuste_buro: int, mora: int, cuota: float, ingreso: float):
    score = max(300, min(900, score_base + ajuste_buro - (mora // 5)))
    ratio = round(cuota / ingreso, 4) if ingreso else 9.99
    if score < 500 or ratio > 0.50:
        rec = "RECHAZAR"
    elif score >= 700 and ratio <= 0.35:
        rec = "APROBAR"
    else:
        rec = "COMITE"
    return {"score": score, "ratio": ratio, "recomendacion": rec}

def estado_por_recomendacion(rec: str) -> str:
    return {"APROBAR": "APROBADA", "RECHAZAR": "RECHAZADA", "COMITE": "EN_COMITE"}[rec]
