#!/usr/bin/env bash
# Proyecto 3: carga datos ficticios y levanta ESB + servicios en http://127.0.0.1:8000
cd "$(dirname "$0")" && pip install -r requirements.txt -q && python -m shared.persistence.seed && uvicorn main:app --port 8000
