"""Cliente HTTP interno: los servicios se invocan entre si SOLO por su contrato REST (/api/v1)."""
import httpx
from fastapi import HTTPException
_app = None
def set_app(app): global _app; _app = app
async def call(method, path, **kw):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=_app), base_url="http://srv") as c:
        r = await c.request(method, "/api/v1" + path, **kw)
    body = r.json() if r.content else None
    if r.status_code >= 400:
        raise HTTPException(r.status_code, detail=body.get("detail", body) if isinstance(body, dict) else body)
    return body
