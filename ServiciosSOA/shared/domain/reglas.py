"""Reglas de negocio encapsuladas (capa de componentes). Los consumidores nunca las ven."""
LIMITE_AUTOMATICO = 10000.0   # S/ hasta el cual se puede aprobar sin comité
RATIO_MAX_AUTO = 0.35         # (cuota + deuda) / ingreso
RATIO_MAX_COMITE = 0.50
SCORE_AUTO = 700
SCORE_MIN = 500
def cuota_francesa(monto, tea_pct, meses):
    tem = (1 + tea_pct / 100) ** (1 / 12) - 1
    return round(monto * tem / (1 - (1 + tem) ** -meses), 2)
def evaluar(score_buro, mora_dias, ingreso, deuda, cuota, monto):
    ratio = round((cuota + deuda) / ingreso, 4)
    score = score_buro - min(100, mora_dias * 2) - (int((ratio - RATIO_MAX_AUTO) * 200) if ratio > RATIO_MAX_AUTO else 0)
    if score < SCORE_MIN or ratio > RATIO_MAX_COMITE:
        return score, ratio, "ALTO", "RECHAZAR"
    if score >= SCORE_AUTO and ratio <= RATIO_MAX_AUTO and monto <= LIMITE_AUTOMATICO:
        return score, ratio, "BAJO", "APROBAR"
    return score, ratio, "MEDIO", "COMITE"
TRANSICIONES = {"EN_COMITE": {"APROBADA", "OBSERVADA", "RECHAZADA"}, "OBSERVADA": {"APROBADA", "RECHAZADA", "ANULADA"},
                "APROBADA": {"DESEMBOLSADA", "ANULADA"}, "REGISTRADA": {"ANULADA"}}
