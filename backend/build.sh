#!/usr/bin/env bash
# Build de la API en Render (buildCommand de render.yaml). Ver docs/deploy.md.
#
# Corre en cada deploy, antes de arrancar gunicorn. Las migraciones van acá porque el plan
# gratis de Render no tiene pre-deploy command ni Shell.
set -o errexit  # cortar en el primer error: Render no publica un build que falló
set -o nounset
set -o pipefail

echo "==> Instalando dependencias"
pip install --requirement requirements/base.txt

echo "==> Juntando los archivos estáticos (admin de Django y DRF)"
python manage.py collectstatic --noinput

echo "==> Aplicando las migraciones"
python manage.py migrate --noinput

echo "==> Creando la tabla del cache (contadores de los límites de pedidos)"
python manage.py createcachetable

echo "==> Revisando la configuración de producción"
python manage.py check --deploy --fail-level WARNING
