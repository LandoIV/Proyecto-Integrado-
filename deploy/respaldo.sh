#!/bin/bash
# RB-02 · Respaldo diario de la base de datos y de las evidencias (Plan de Mantención, sección 6).
# Retención local de 30 días y copia cifrada en S3 si SGR_S3_RESPALDOS está definido.
#   cron (/etc/cron.d/sgr):  0 2 * * * sgr /opt/sgr/deploy/respaldo.sh >> /var/log/sgr/respaldo.log 2>&1
set -euo pipefail
ENV_SGR=${SGR_ENV:-/opt/sgr/.env}
leer() { grep "^$1=" "$ENV_SGR" 2>/dev/null | head -1 | cut -d= -f2- || true; }

DATABASE_URL=${DATABASE_URL:-$(leer DATABASE_URL)}
EVIDENCIAS=${SGR_MEDIA_ROOT:-$(leer SGR_MEDIA_ROOT)}
EVIDENCIAS=${EVIDENCIAS:-/var/sgr/evidencias}
S3=${SGR_S3_RESPALDOS:-$(leer SGR_S3_RESPALDOS)}
DESTINO=${SGR_RESPALDOS:-/var/respaldos/sgr}
FECHA=$(date +%F_%H%M)
mkdir -p "$DESTINO"

pg_dump --no-owner --no-privileges "$DATABASE_URL" | gzip > "$DESTINO/bd_$FECHA.sql.gz"
gzip -t "$DESTINO/bd_$FECHA.sql.gz"                      # el archivo comprimido no está corrupto
tar -czf "$DESTINO/evidencias_$FECHA.tar.gz" -C "$(dirname "$EVIDENCIAS")" "$(basename "$EVIDENCIAS")"
find "$DESTINO" -type f -name '*.gz' -mtime +30 -delete    # retención local: 30 días

if [ -n "$S3" ]; then                                       # copia externa (regla 3-2-1)
  aws s3 sync "$DESTINO" "$S3" --storage-class STANDARD_IA --sse AES256 --only-show-errors
fi
echo "$(date -Is) respaldo OK: bd_$FECHA.sql.gz evidencias_$FECHA.tar.gz"
