# Imagen unica: ESB + servicios SOA + core legado simulado + portales (asesores y app) servidos como estaticos.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd -m -u 10001 soa
WORKDIR /srv/app
COPY ServiciosSOA/requirements.txt ServiciosSOA/requirements-postgres.txt ServiciosSOA/
RUN pip install --no-cache-dir -r ServiciosSOA/requirements-postgres.txt
COPY ServiciosSOA ServiciosSOA
COPY CanalAsesoresNegocios/public CanalAsesoresNegocios/public
COPY CanalDigitalCliente/public CanalDigitalCliente/public
RUN mkdir -p /data && chown -R soa:soa /data /srv/app
USER soa
WORKDIR /srv/app/ServiciosSOA
ENV SOA_DB_PATH=/data/cmac_soa.db PORT=8000
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request,os;urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8000')+'/health')"
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT}"]
