import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from main import app, services
out = pathlib.Path(__file__).resolve().parents[1] / "api" / "openapi"
(out / "servicios-openapi.json").write_text(json.dumps(services.openapi(), indent=2, ensure_ascii=False), encoding="utf-8")
(out / "esb-openapi.json").write_text(json.dumps(app.openapi(), indent=2, ensure_ascii=False), encoding="utf-8")
print("OpenAPI exportado en", out)
