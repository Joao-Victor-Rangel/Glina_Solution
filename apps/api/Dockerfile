FROM python:3.12.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/economics
WORKDIR /app/apps/api
COPY apps/api/requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY apps/api/server.py ./
COPY apps/api/glina_api/*.py ./glina_api/
COPY economics/glina_econ/*.py /app/economics/glina_econ/
COPY economics/glina_econ/twin/*.py /app/economics/glina_econ/twin/
COPY contracts/src/*.sol /app/contracts/src/
COPY contracts/deployments/sepolia-manifest.json /app/contracts/deployments/

USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s \
  CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + (os.environ.get('PORT') or '8000') + '/health', timeout=4).close()"
CMD ["sh", "-c", "exec python -m uvicorn server:app --host 0.0.0.0 --port \"${PORT:-8000}\""]
