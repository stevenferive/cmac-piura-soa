"""Verificación facial (DEMO). Detección con OpenCV (Haar) + plantilla LBP por rejilla + prueba de vida ligera
(diferencia entre 2 fotogramas). NO sustituye a un proveedor certificado (ISO 30107-3 / RENIEC); en producción
se reemplaza este módulo por el proveedor biométrico detrás de la misma interfaz."""
import base64, json
import numpy as np
try:
    import cv2
    _CASC = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    DISPONIBLE = not _CASC.empty()
except Exception:  # sin OpenCV -> modo simulado
    cv2, DISPONIBLE = None, False

UMBRAL = 0.80

def _img(b64: str):
    raw = base64.b64decode(b64.split(",")[-1])
    return cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_GRAYSCALE)

def _rostro(g):
    caras = _CASC.detectMultiScale(g, 1.1, 4, minSize=(60, 60))
    if len(caras) != 1:
        return None, len(caras)
    x, y, w, h = caras[0]
    return cv2.resize(cv2.equalizeHist(g[y:y + h, x:x + w]), (96, 96)), 1

def _lbp_vec(f):
    c = f[1:-1, 1:-1]
    code = np.zeros_like(c, dtype=np.uint8)
    for i, (dy, dx) in enumerate([(-1,-1),(-1,0),(-1,1),(0,1),(1,1),(1,0),(1,-1),(0,-1)]):
        n = f[1 + dy:f.shape[0] - 1 + dy, 1 + dx:f.shape[1] - 1 + dx]
        code |= ((n >= c).astype(np.uint8) << i)
    cel, out = code.shape[0] // 4, []
    for r in range(4):
        for k in range(4):
            hst = np.bincount(code[r*cel:(r+1)*cel, k*cel:(k+1)*cel].ravel(), minlength=256).astype(float)
            out.append(hst / (hst.sum() + 1e-9))
    v = np.concatenate(out); return v / (np.linalg.norm(v) + 1e-9)

def plantilla(imagenes: list[str]) -> dict:
    """Devuelve {ok, motivo, plantilla(json)}. Requiere 2 fotogramas con movimiento (vida ligera)."""
    if not DISPONIBLE:
        return {"ok": True, "modo": "SIMULADO", "plantilla": json.dumps({"sim": True})}
    gs = [_img(i) for i in imagenes[:2]]
    if len(gs) < 2 or any(g is None for g in gs):
        return {"ok": False, "motivo": "Se requieren 2 fotogramas válidos"}
    if float(np.mean(cv2.absdiff(cv2.resize(gs[0], (96, 96)), cv2.resize(gs[1], (96, 96))))) < 0.8:
        return {"ok": False, "motivo": "Prueba de vida fallida: imagen estática"}
    r, n = _rostro(gs[1])
    if r is None:
        return {"ok": False, "motivo": f"Se esperaba 1 rostro, se detectaron {n}"}
    return {"ok": True, "modo": "OPENCV", "plantilla": json.dumps(_lbp_vec(r).round(5).tolist())}

def comparar(plantilla_guardada: str, imagenes: list[str]) -> dict:
    ref = json.loads(plantilla_guardada)
    if isinstance(ref, dict) and ref.get("sim"):
        return {"ok": True, "modo": "SIMULADO", "similitud": 0.99}
    nuevo = plantilla(imagenes)
    if not nuevo["ok"]:
        return nuevo
    sim = float(np.dot(np.array(ref), np.array(json.loads(nuevo["plantilla"]))))
    return {"ok": sim >= UMBRAL, "modo": "OPENCV", "similitud": round(sim, 3),
            "motivo": None if sim >= UMBRAL else "El rostro no coincide"}
