# Web ordering app (Flask). The machine itself runs directly on the Pi.
FROM python:3.11-slim

WORKDIR /app

COPY requirements-web.txt .
RUN pip install --no-cache-dir -r requirements-web.txt

COPY src/app.py src/drinks.py ./
COPY src/templates ./templates

EXPOSE 5000
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "app:app"]
