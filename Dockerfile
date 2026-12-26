FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py analytics.py exports.py security.py ui.py dashboard.html admin.html auth.html theme.css ./
RUN useradd -m appuser
USER appuser
CMD ["sh","-c","uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
