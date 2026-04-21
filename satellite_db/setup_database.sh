#!/usr/bin/env bash
# =============================================================
# setup_database.sh
# Crea la base de datos PostGIS y aplica el esquema completo.
# Uso: ./setup_database.sh [host] [port] [superuser]
# =============================================================

set -euo pipefail

HOST="${1:-localhost}"
PORT="${2:-5432}"
SU="${3:-postgres}"
DBNAME="satellite_imagery"

SQL_DIR="$(dirname "$0")/sql"

echo "=== Creando base de datos '$DBNAME' en $HOST:$PORT ==="

# Crear la base de datos si no existe
psql -h "$HOST" -p "$PORT" -U "$SU" -tc \
    "SELECT 1 FROM pg_database WHERE datname='$DBNAME'" \
  | grep -q 1 || \
  psql -h "$HOST" -p "$PORT" -U "$SU" -c \
    "CREATE DATABASE $DBNAME WITH ENCODING='UTF8' TEMPLATE=template0;"

echo "✔ Base de datos lista"

# Aplicar scripts SQL en orden
for script in "$SQL_DIR"/01_create_database.sql \
              "$SQL_DIR"/02_create_schema.sql \
              "$SQL_DIR"/03_indexes.sql; do
    echo "  Aplicando: $(basename "$script") ..."
    psql -h "$HOST" -p "$PORT" -U "$SU" -d "$DBNAME" -f "$script" -q
done

echo ""
echo "=== ¡Esquema instalado correctamente! ==="
echo ""
echo "Para conectar desde QGIS:"
echo "  Host: $HOST  Puerto: $PORT  BD: $DBNAME  Usuario: $SU"
echo ""
echo "Para ingestar imágenes:"
echo "  cd ingestion"
echo "  python run_ingestion.py --source sentinel2 --dir /ruta/a/imagenes \\"
echo "         --db 'postgresql://$SU:CONTRASEÑA@$HOST:$PORT/$DBNAME'"
