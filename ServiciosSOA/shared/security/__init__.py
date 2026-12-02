"""Seguridad: hash de claves (PBKDF2-SHA256), JWT HS256 firmado con HMAC y limitador de tasa. Solo biblioteca estandar."""
import base64, hashlib, hmac, json, os, time, secrets, collections
_DEV = "dev-secret-cambiar-en-produccion"
SECRET = os.environ.get("SOA_JWT_SECRET", _DEV)
TTL = int(os.environ.get("SOA_JWT_TTL", "3600"))
ITER = 120_000
def secreto_por_defecto(): return SECRET == _DEV
def hash_clave(clave, salt=None):
    salt = salt or secrets.token_hex(8)
    h = hashlib.pbkdf2_hmac("sha256", clave.encode(), salt.encode(), ITER).hex()
    return f"pbkdf2${ITER}${salt}${h}"
def verificar_clave(clave, almacenado):
    try: _, it, salt, h = almacenado.split("$")
    except ValueError: return False
    calc = hashlib.pbkdf2_hmac("sha256", clave.encode(), salt.encode(), int(it)).hex()
    return hmac.compare_digest(calc, h)
def _b64(b): return base64.urlsafe_b64encode(b).rstrip(b"=").decode()
def _unb64(s): return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
def emitir_token(claims, ttl=None):
    cab = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    cuerpo = _b64(json.dumps({**claims, "iat": int(time.time()), "exp": int(time.time()) + (ttl or TTL)}, separators=(",", ":")).encode())
    firma = _b64(hmac.new(SECRET.encode(), f"{cab}.{cuerpo}".encode(), hashlib.sha256).digest())
    return f"{cab}.{cuerpo}.{firma}"
def validar_token(token):
    """Devuelve los claims o None (firma invalida, algoritmo distinto o expirado)."""
    try:
        cab, cuerpo, firma = token.split(".")
        if json.loads(_unb64(cab)).get("alg") != "HS256": return None
        esperada = _b64(hmac.new(SECRET.encode(), f"{cab}.{cuerpo}".encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(esperada, firma): return None
        c = json.loads(_unb64(cuerpo))
        return c if c.get("exp", 0) >= time.time() else None
    except Exception:
        return None
class Limitador:
    """Ventana deslizante en memoria: max_eventos por ventana_s y clave. max_eventos<=0 lo desactiva."""
    def __init__(self, max_eventos, ventana_s=60): self.max, self.v, self.h = max_eventos, ventana_s, collections.defaultdict(collections.deque)
    def permitir(self, clave):
        if self.max <= 0: return True
        ahora = time.time(); q = self.h[clave]
        while q and q[0] < ahora - self.v: q.popleft()
        if len(q) >= self.max: return False
        q.append(ahora); return True
    def reiniciar(self): self.h.clear()

import re
POLITICA = {"minimo": 10, "maximo": 64, "reglas": ["Mínimo 10 caracteres", "Al menos una mayúscula", "Al menos una minúscula", "Al menos un número", "Al menos un símbolo", "No debe contener el nombre de usuario"]}
def validar_politica(clave, usuario=""):
    """Devuelve la lista de reglas incumplidas (vacia = clave aceptable). La clave nunca se registra, solo su longitud."""
    e = []
    if len(clave) < POLITICA["minimo"]: e.append("Mínimo 10 caracteres")
    if len(clave) > POLITICA["maximo"]: e.append("Máximo 64 caracteres")
    if not re.search(r"[A-Z]", clave): e.append("Al menos una mayúscula")
    if not re.search(r"[a-z]", clave): e.append("Al menos una minúscula")
    if not re.search(r"\d", clave): e.append("Al menos un número")
    if not re.search(r"[^A-Za-z0-9]", clave): e.append("Al menos un símbolo")
    if usuario and len(usuario) >= 4 and usuario.lower() in clave.lower(): e.append("No debe contener el nombre de usuario")
    return e
