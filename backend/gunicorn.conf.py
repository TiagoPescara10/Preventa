"""Configuración de gunicorn en producción. gunicorn la lee sola si arranca desde
backend/ (startCommand de render.yaml: `gunicorn config.wsgi`). Ver docs/deploy.md."""

import os

# Render define PORT y espera que la API escuche en todas las interfaces.
bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"

# La instancia gratis de Render tiene 512 MB: dos workers síncronos entran con margen.
# Cada worker mantiene una conexión a la base (CONN_MAX_AGE en prod.py).
workers = int(os.environ.get("WEB_CONCURRENCY", "2"))

# Un pedido que tarda más se corta. Después de dormir, la primera conexión a la base
# puede tardar unos segundos, pero no tanto.
timeout = 30
graceful_timeout = 20

# Logs a la consola, que es lo que guarda Render. El log de acceso incluye
# X-Forwarded-For: con él se verifica que el límite por IP use la del cliente
# (NUM_PROXIES, docs/deploy.md). No incluye headers con tokens ni cookies.
accesslog = "-"
errorlog = "-"
access_log_format = '%(t)s "%(r)s" %(s)s %(b)sB %(M)sms xff="%({x-forwarded-for}i)s"'
