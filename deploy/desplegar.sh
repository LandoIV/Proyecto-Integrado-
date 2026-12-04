#!/bin/bash
# RB-01 · Despliegue de una nueva versión del SGR en producción (Plan de Mantención, sección 5).
# Ejecutar como root en el servidor, dentro de la ventana de mantención (nunca un lunes ni en semana de cierre).
#   git archive --format=tar.gz -o sgr-1.1.0.tar.gz v1.1.0      (en el equipo de desarrollo)
#   bash /opt/sgr/deploy/desplegar.sh /tmp/sgr-1.1.0.tar.gz      (en el servidor)
set -euo pipefail
PAQUETE=${1:?Indique el paquete de la nueva versión (.tar.gz)}
APP=/opt/sgr
ANTERIOR=/opt/sgr-anterior
TEMP=$(mktemp -d)
leer() { grep "^$1=" "$APP/.env" | head -1 | cut -d= -f2- || true; }
como_sgr() { sudo -u sgr bash -c "cd $APP && $*"; }
HOST=$(leer DJANGO_ALLOWED_HOSTS | cut -d, -f1)

humo() {  # prueba de humo: la pantalla de ingreso responde 200
  curl -fsS -o /dev/null --max-time 10 -H "Host: ${HOST:-localhost}" -H "X-Forwarded-Proto: https" \
    http://127.0.0.1:8000/ingresar/
}

echo "1/7 Respaldo previo obligatorio"
sudo -u sgr bash "$APP/deploy/respaldo.sh"

echo "2/7 Copia de la versión en ejecución en $ANTERIOR (para revertir)"
rm -rf "$ANTERIOR" && cp -a "$APP" "$ANTERIOR"

echo "3/7 Código de la nueva versión"
tar -xzf "$PAQUETE" -C "$TEMP"
rsync -a --delete --exclude .env --exclude .venv --exclude staticfiles "$TEMP/" "$APP/"
chown -R sgr:sgr "$APP" && rm -rf "$TEMP"

echo "4/7 Dependencias"
como_sgr ".venv/bin/pip install --quiet -r requirements.txt"

echo "5/7 Verificación, migraciones y archivos estáticos"
como_sgr ".venv/bin/python manage.py check --deploy --fail-level ERROR"
como_sgr ".venv/bin/python manage.py migrate --noinput"
como_sgr ".venv/bin/python manage.py collectstatic --noinput --verbosity 0"

echo "6/7 Reinicio del servicio"
systemctl restart sgr
sleep 4

echo "7/7 Prueba de humo"
if humo; then
  echo "Despliegue correcto. Monitoree errores 30 minutos: journalctl -u sgr -f"
else
  echo "La prueba de humo falló: se restaura la versión anterior del código." >&2
  rsync -a --delete "$ANTERIOR/" "$APP/"
  systemctl restart sgr
  echo "Si la nueva versión aplicó migraciones, restaure también la base con deploy/restaurar.sh" >&2
  echo "usando el respaldo del paso 1 (el más reciente en /var/respaldos/sgr)." >&2
  exit 1
fi
