FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000
WORKDIR /srv/desk
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt && python -m pip check
COPY app.py build_dashboard.py cases.py controls.py evidence.py handbook.py narration.py retrieval.py viewer.py viewer.css ./
COPY dashboard/ ./dashboard/
COPY policies/ ./policies/
USER 10001:10001
EXPOSE 8000
CMD ["sh", "-c", "exec python -m uvicorn app:app --host 0.0.0.0 --port \"$PORT\" --workers 1 --no-access-log --no-proxy-headers"]
