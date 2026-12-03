# Deploy

[PENDIENTE] Completar con los pasos reales cuando se haga el primer deploy.

**Arquitectura:** el frontend (Vercel) reenvía `/api/*` a la API (Render) con un rewrite de
`frontend/vercel.json`. Para el navegador, la API está en el mismo origen que el frontend:
la cookie del refresh queda en `SameSite=Lax`, no hace falta CORS y la sesión funciona
también en Safari, que bloquea las cookies de terceros. Ver [seguridad.md](seguridad.md).

## API en Render

1. Crear un **Web Service** desde el repo, con root directory `backend`.
2. Build command: `pip install -r requirements/base.txt && python manage.py collectstatic --noinput && python manage.py migrate && python manage.py createcachetable`
   (`createcachetable` crea la tabla de cache donde el límite de intentos del login guarda
   sus contadores, compartidos entre los workers de gunicorn).
3. Start command: `gunicorn config.wsgi`
4. Variables de entorno:
   - `DJANGO_SETTINGS_MODULE=config.settings.prod`
   - `SECRET_KEY` (generada, nunca la de desarrollo)
   - `DATABASE_URL` (Postgres de Render o Supabase)
   - `ALLOWED_HOSTS` (dominio de Render, ej. `preventa-api.onrender.com`). Obligatoria.
   - `CSRF_TRUSTED_ORIGINS` (URL del frontend en Vercel, con `https://`). Obligatoria: login,
     refresh y logout rechazan los pedidos de cualquier otro origen.
   - `CORS_ALLOWED_ORIGINS`: vacía. Con el proxy de Vercel no hay pedidos entre orígenes.
   - Opcionales: `JWT_REFRESH_COOKIE_SAMESITE` (`Lax` por defecto) y `NUM_PROXIES` (`2`
     por defecto: Vercel y Render; ver [seguridad.md](seguridad.md#límite-de-intentos-del-login)).
   - `DEBUG` no hace falta: producción lo fuerza a `False`.
5. Health check path: `/api/v1/health/` (exento de la redirección a https).
6. Datos de demostración (una vez, desde la shell de Render, con `DEMO_PASSWORD` cargada
   como variable de entorno): `python manage.py seed_demo`. Para regenerar los pedidos con
   las fechas del día: `python manage.py seed_demo --reset --forzar`. Ver [demo.md](demo.md).

## Frontend en Vercel

1. Importar el repo, root directory `frontend`, framework Vite.
2. Variable de entorno: `VITE_API_URL=/api/v1` (relativa: la API va por el proxy).
3. En `frontend/vercel.json`, el `destination` del rewrite de `/api/:path*` tiene que ser la
   URL real de la API en Render (hoy dice `https://preventa-api.onrender.com`). Vercel no
   admite variables de entorno en los rewrites. El mismo archivo tiene el fallback de la
   SPA a `index.html` (React Router) y los headers de seguridad (CSP y demás).
4. Verificar después del deploy (ver [seguridad.md](seguridad.md#verificación-después-del-deploy)).
