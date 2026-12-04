# Imagen de producción del SGR (Django + Gunicorn). La base de datos es PostgreSQL externa (RDS o contenedor).
FROM python:3.15-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DJANGO_DEBUG=0
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN DJANGO_SECRET_KEY=solo-para-collectstatic python manage.py collectstatic --noinput \
    && useradd --create-home sgr && mkdir -p /var/sgr/evidencias && chown -R sgr /app /var/sgr
USER sgr
ENV SGR_MEDIA_ROOT=/var/sgr/evidencias
EXPOSE 8000
CMD ["sh", "-c", "python manage.py migrate --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3 --timeout 60 --access-logfile -"]
