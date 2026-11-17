FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV GATEWAY_HOST=0.0.0.0
EXPOSE 8000
CMD ["python", "run_demo.py"]
