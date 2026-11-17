# Despliegue en Render (Docker)

Solo el gateway/ESB se publica; los servicios (:8001) y el core simulado (:9000) corren dentro del mismo contenedor.

1. Sube la carpeta a un repositorio de GitHub (`git init && git add . && git commit -m "APF3" && git push`).
2. En https://render.com → New → Blueprint → elige el repositorio (usa `render.yaml`). Plan Free.
3. Cuando termine, la URL pública será `https://cmac-piura-soa.onrender.com`:
   - `/` portada de canales · `/fenix/` · `/app/` · `/consola/`
   - API: `/esb/v1/...` · salud: `/esb/v1/health`
4. Prueba: `curl https://<tu-url>/esb/v1/productos -H "X-Api-Key: app-key-demo"`

Notas: el plan gratuito duerme tras 15 min sin tráfico (la primera visita tarda ~50 s) y su disco es efímero, por lo que la base SQLite se reinicia con cada despliegue; los datos son de demostración. Para persistencia, migrar a PostgreSQL (Neon/Render) es el siguiente paso.
