#!/bin/bash
# RB-03 · Restauración de un respaldo de la base de datos y, opcionalmente, de las evidencias.
# Uso mensual en el ambiente de pruebas (prueba de restauración) y, ante un desastre, en producción.
#   bash /opt/sgr/deploy/restaurar.sh /var/respaldos/sgr/bd_AAAA-MM-DD_HHMM.sql.gz [/var/respaldos/sgr/evidencias_….tar.gz]
set -euo pipefail
BD=${1:?Indique el respaldo de la base de datos (.sql.gz)}
EVID=${2:-}
APP=/opt/sgr
leer() { grep "^$1=" "$APP/.env" | head -1 | cut -d= -f2- || true; }
DATABASE_URL=$(leer DATABASE_URL)
EVIDENCIAS=$(leer SGR_MEDIA_ROOT); EVIDENCIAS=${EVIDENCIAS:-/var/sgr/evidencias}

gzip -t "$BD"
[ -z "$EVID" ] || tar -tzf "$EVID" > /dev/null
read -r -p "Se reemplazarán los datos actuales del SGR por el respaldo $(basename "$BD"). Escriba RESTAURAR para continuar: " r
[ "$r" = "RESTAURAR" ] || { echo "Cancelado."; exit 1; }

echo "1/5 Detener el servicio"
systemctl stop sgr

echo "2/5 Respaldo de seguridad del estado actual"
sudo -u sgr bash "$APP/deploy/respaldo.sh" || echo "Aviso: no se pudo respaldar el estado actual." >&2

echo "3/5 Restaurar la base de datos"
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -q -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
gunzip -c "$BD" | psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -q

if [ -n "$EVID" ]; then
  echo "4/5 Restaurar las evidencias"
  rm -rf "$EVIDENCIAS.antes" && mv "$EVIDENCIAS" "$EVIDENCIAS.antes"
  tar -xzf "$EVID" -C "$(dirname "$EVIDENCIAS")"
  chown -R sgr:sgr "$EVIDENCIAS"
else
  echo "4/5 Evidencias: sin cambios"
fi

echo "5/5 Migraciones pendientes e inicio del servicio"
sudo -u sgr bash -c "cd $APP && .venv/bin/python manage.py migrate --noinput"
systemctl start sgr
echo "Restauración terminada. Verifique el ingreso, el dashboard y una evidencia, y registre la prueba en la bitácora."
