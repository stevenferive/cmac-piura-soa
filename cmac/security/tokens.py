"""JWT (HS256) con iss/aud/exp/jti, refresh rotativo y TOTP (token digital, RFC 6238)."""
import base64, hashlib, hmac, struct, time, uuid
import jwt
from cmac import config

def emitir(sub: str, rol: str, cliente_id: str | None = None, ttl: int = config.ACCESS_TTL, extra: dict | None = None):
    now = int(time.time())
    p = {"sub": sub, "rol": rol, "cid": cliente_id, "iss": config.JWT_ISS, "aud": config.JWT_AUD,
         "iat": now, "exp": now + ttl, "jti": uuid.uuid4().hex}
    if extra: p.update(extra)
    return jwt.encode(p, config.JWT_SECRET, algorithm="HS256"), p

def validar(token: str) -> dict:
    return jwt.decode(token, config.JWT_SECRET, algorithms=["HS256"], audience=config.JWT_AUD,
                      issuer=config.JWT_ISS, options={"require": ["exp", "sub", "iss", "aud"]})

def totp_nuevo_secreto() -> str:
    return base64.b32encode(uuid.uuid4().bytes + uuid.uuid4().bytes[:4]).decode().rstrip("=")

def totp(secret_b32: str, t: float | None = None, paso: int = 30) -> str:
    key = base64.b32decode(secret_b32 + "=" * (-len(secret_b32) % 8))
    c = int((t or time.time()) // paso)
    h = hmac.new(key, struct.pack(">Q", c), hashlib.sha1).digest()
    o = h[-1] & 15
    n = (struct.unpack(">I", h[o:o + 4])[0] & 0x7FFFFFFF) % 1_000_000
    return f"{n:06d}"

def totp_ok(secret_b32: str, codigo: str) -> bool:
    now = time.time()
    return any(hmac.compare_digest(totp(secret_b32, now + d * 30), codigo) for d in (-1, 0, 1))
