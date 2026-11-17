"""Protección de datos sensibles: AES-256-GCM por campo + índice ciego (HMAC) para búsquedas."""
import base64, hashlib, hmac, os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cmac import config

_aes = AESGCM(config.DATA_KEY)

def enc(texto: str, aad: str = "") -> str:
    if texto is None: return None
    nonce = os.urandom(12)
    ct = _aes.encrypt(nonce, texto.encode(), aad.encode())
    return "v1:" + base64.urlsafe_b64encode(nonce + ct).decode()

def dec(token: str, aad: str = "") -> str:
    if not token: return None
    raw = base64.urlsafe_b64decode(token[3:])
    return _aes.decrypt(raw[:12], raw[12:], aad.encode()).decode()

def blind_index(valor: str) -> str:
    """Permite buscar por DNI sin descifrar toda la tabla ni guardar el DNI en claro."""
    return hmac.new(config.INDEX_KEY, valor.encode(), hashlib.sha256).hexdigest()

def mask_dni(dni: str) -> str:
    return ("*" * (len(dni) - 3) + dni[-3:]) if dni else None

def mask_tel(t: str) -> str:
    return ("*" * (len(t) - 3) + t[-3:]) if t else None

def mask_email(e: str) -> str:
    if not e or "@" not in e: return e
    u, d = e.split("@", 1)
    return u[:2] + "***@" + d

def hash_password(p: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha256", p.encode(), salt, 150_000)
    return "pbkdf2$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(h).decode()

def check_password(p: str, stored: str) -> bool:
    try:
        _, s, h = stored.split("$")
        calc = hashlib.pbkdf2_hmac("sha256", p.encode(), base64.b64decode(s), 150_000)
        return hmac.compare_digest(calc, base64.b64decode(h))
    except Exception:
        return False
