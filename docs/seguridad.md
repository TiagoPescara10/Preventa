# Seguridad

Revisión de seguridad de Preventa con el [OWASP Top 10 (2025)](https://owasp.org/Top10/2025/)
como guía (issue #94): cómo se mitiga cada riesgo, dónde está el código y qué test lo
cubre, y qué queda fuera del alcance.

## Arquitectura en producción

```
Navegador ──https──> Vercel (frontend.vercel.app)
                       ├─ /*       → archivos del build (React) + headers de seguridad
                       └─ /api/*   → rewrite (proxy) ──https──> Render (API Django)
                                                                   │ SSL obligatorio
                                                                   ▼
                                                     Supabase (PostgreSQL, Session pooler)
```

Los pasos del deploy están en [deploy.md](deploy.md).

El frontend reenvía `/api/*` a la API con un rewrite de
[`frontend/vercel.json`](../frontend/vercel.json). Para el navegador, la API está **en el
mismo origen** que el frontend, y eso define el resto:

- La cookie del refresh queda en `SameSite=Lax`. El navegador no la manda en pedidos
  iniciados desde otros sitios, que es la primera defensa contra CSRF.
- No hace falta CORS (`CORS_ALLOWED_ORIGINS` vacía).
- La sesión funciona en Safari, que bloquea las cookies de terceros. Con la API en otro
  dominio, la cookie del refresh sería de terceros y la sesión se perdería al recargar.
- La CSP puede ser `connect-src 'self'`.

La alternativa que se descartó fue llamar a la API directo en Render, con la cookie en
`SameSite=None`. Sigue siendo posible con `JWT_REFRESH_COOKIE_SAMESITE=None`, que en
producción exige Secure, y con la defensa por origen de abajo. Pero rompe la sesión en Safari.

## Autenticación y sesión

- **Access token** (JWT, 15 minutos): va en el body del login y el frontend lo guarda solo
  en memoria ([`client.ts`](../frontend/src/api/client.ts)). No hay tokens en
  `localStorage` ni `sessionStorage` (se verificó con un `grep` y en el navegador). En
  `localStorage` solo vive el carrito.
- **Refresh token** (7 días): solo en una cookie `HttpOnly`, con `Path=/api/v1/auth/`,
  `SameSite` configurable por entorno y `Secure` siempre en producción. La configuración se
  valida al arrancar ([`cookies.py`](../backend/config/settings/cookies.py)): `SameSite=None`
  sin `Secure` no arranca. El logout lo pone en la blacklist.
- **Defensa contra CSRF** en login, refresh y logout, los únicos endpoints que actúan con
  la cookie ([`core/seguridad.py`](../backend/core/seguridad.py)):
  - si viene el header `Origin` (o, si falta, el `Referer`), tiene que ser el de la propia
    API o uno de `CSRF_TRUSTED_ORIGINS`, que en producción es la URL de Vercel. Si no, 403;
  - `Origin: null` también da 403;
  - sin ninguno de los dos se acepta: no es un navegador, y sin navegador no hay CSRF.

  El resto de la API se autentica con `Authorization: Bearer`, que otro sitio no puede
  agregar.
- **Límite de intentos del login** ([`throttles.py`](../backend/apps/usuarios/throttles.py)):
  20 por minuto por IP y 10 por hora por email. Al pasarlo responde 429 con
  `Retry-After` y un mensaje que dice cuánto esperar, y el formulario de login lo muestra.
  Los pedidos rechazados por origen no cuentan. En producción, los contadores van en la
  base (`DatabaseCache`) para que todos los workers los compartan.

### Límite de intentos del login

La IP del cliente sale de `X-Forwarded-For` contando `NUM_PROXIES` desde el final; en
producción son 2, Vercel y Render. Hay una limitación: la API también es accesible
directo en Render. Ahí, un atacante puede inventar el `X-Forwarded-For` y saltear el
límite por IP. El límite por email no depende de la IP, y cubre ese caso para el ataque
que importa: muchas contraseñas contra una misma cuenta.

## OWASP Top 10 (2025) → Preventa

| Riesgo | Cómo se mitiga | Código | Tests |
|---|---|---|---|
| **A01 Control de acceso roto** | Todo endpoint exige autenticación por defecto (`IsAuthenticated`). Permisos por rol en cada vista. El CLIENTE solo ve lo de su comercio (RN-12): un pedido ajeno da 404, igual que uno inexistente, para no revelar que existe. El backend vuelve a validar todo lo que el frontend oculta. | [`core/permissions.py`](../backend/core/permissions.py), `selectors.pedidos_visibles` en [`apps/pedidos/selectors.py`](../backend/apps/pedidos/selectors.py) | [`test_matriz_permisos.py`](../backend/core/tests/test_matriz_permisos.py) (cada endpoint × cada rol), [`test_ver_pedidos.py`](../backend/apps/pedidos/tests/test_ver_pedidos.py) |
| **A02 Configuración insegura** | `DEBUG=False` forzado en producción, aunque el entorno diga otra cosa. Hosts y orígenes salen del entorno, y sin `ALLOWED_HOSTS` o `CSRF_TRUSTED_ORIGINS` la API no arranca. Redirección a https detrás del proxy de Render (`SECURE_PROXY_SSL_HEADER`). HSTS de 1 año, cookies Secure, `nosniff`, `Referrer-Policy`, `X-Frame-Options: DENY` y COOP. Sin la API navegable de DRF. En Vercel: CSP estricta (sin scripts inline ni eval), `frame-ancestors 'none'`, `nosniff`, `Referrer-Policy`, `Permissions-Policy` y HSTS. Conexión a la base con SSL obligatorio (`sslmode=require` aunque la URL pida menos) y la Data API de Supabase apagada (las tablas no quedan expuestas fuera de Django). `check --deploy` sin advertencias (lo verifican el CI y el build de Render). | [`prod.py`](../backend/config/settings/prod.py), [`vercel.json`](../frontend/vercel.json), [`lib/zod.ts`](../frontend/src/lib/zod.ts) | [`test_settings_prod.py`](../backend/core/tests/test_settings_prod.py), [`test_deploy.py`](../backend/core/tests/test_deploy.py), [`vercel.test.ts`](../frontend/src/__tests__/vercel.test.ts) |
| **A03 Fallas en la cadena de suministro** | Dependencias de Python con versión fija y `package-lock.json`. `pip-audit` y `npm audit --audit-level=high` en cada PR y una vez por semana sobre `main`. En esta revisión se actualizó `cross-spawn` (crítica, dependencia de ESLint). | [`requirements/`](../backend/requirements/), [`backend.yml`](../.github/workflows/backend.yml), [`frontend.yml`](../.github/workflows/frontend.yml), [`auditoria.yml`](../.github/workflows/auditoria.yml) | Los pasos de auditoría del CI |
| **A04 Fallas criptográficas** | Solo https en producción (redirección y HSTS). Entre Render y Supabase, SSL obligatorio. Contraseñas con el hasher de Django (PBKDF2 con sal). JWT firmados con `SECRET_KEY`, que sale del entorno y nunca está en el repo. El refresh viaja solo en una cookie `HttpOnly` y `Secure`. | [`base.py`](../backend/config/settings/base.py), [`prod.py`](../backend/config/settings/prod.py) | [`test_settings_prod.py`](../backend/core/tests/test_settings_prod.py) |
| **A05 Inyección** | Todas las consultas van por el ORM de Django, parametrizadas: no hay SQL crudo (`raw`, `extra` ni `cursor`). React escapa todo lo que muestra: no hay `dangerouslySetInnerHTML` ni `innerHTML`. Los datos de entrada se validan con serializers (backend) y Zod (frontend). La CSP bloquea scripts inyectados. | serializers de cada app, `lib/schemas.ts` | tests de validación de cada API (`test_api.py`) |
| **A06 Diseño inseguro** | Las reglas de negocio están en los servicios, no en el cliente: precios (RN-05) y totales (RN-08) los calcula el backend e ignora los que llegan; corte, stock, mínimo y estados se revalidan en cada operación. Hay bloqueos de filas contra carreras (stock y numeración). | `services.py` de cada app | `test_crear_pedido.py`, `test_modificar_cancelar.py`, tests de concurrencia ([pruebas.md](pruebas.md)) |
| **A07 Fallas de autenticación** | Límite de intentos del login por IP y por email (429). Validadores de contraseña de Django (largo, comunes, numéricas, parecidas al usuario). El mismo mensaje para un email inexistente y para una contraseña incorrecta. Access de 15 minutos. Logout con blacklist del refresh. Un usuario desactivado no puede iniciar sesión ni refrescar. Defensa contra CSRF en login, refresh y logout. | [`views.py`](../backend/apps/usuarios/views.py), [`throttles.py`](../backend/apps/usuarios/throttles.py), [`seguridad.py`](../backend/core/seguridad.py) | [`test_seguridad_auth.py`](../backend/apps/usuarios/tests/test_seguridad_auth.py), [`usuarios/test_api.py`](../backend/apps/usuarios/tests/test_api.py) |
| **A08 Fallas de integridad de software o datos** | El build sale del repo con `npm ci` y el lockfile. Sin scripts de terceros en el frontend: la CSP solo permite `'self'`. Los cambios de estado quedan en un historial que no se edita, y las transiciones están restringidas también en la base (CHECK). | [`apps/pedidos/models.py`](../backend/apps/pedidos/models.py) | `test_models.py`, `test_cambiar_estado.py` |
| **A09 Fallas de registro y alertas** | Los errores 500 y los eventos de seguridad de Django (`django.security`, por ejemplo un host no permitido) van a la consola, que guarda Render. Los cambios de estado y las modificaciones de pedidos registran quién y cuándo. | `LOGGING` en [`base.py`](../backend/config/settings/base.py) | [`test_errores_sin_datos_internos.py`](../backend/core/tests/test_errores_sin_datos_internos.py) (el error queda en el log) |
| **A10 Manejo incorrecto de condiciones excepcionales** | En producción, un error inesperado responde 500 en JSON con un mensaje genérico: sin traza, excepción, rutas ni datos internos. Las rutas inexistentes dan 404 en JSON. Las reglas de negocio responden `{codigo, detalle}` con 400, 403 o 409. Cada operación corre en una transacción: si falla a mitad, no queda nada a medias. | [`core/views.py`](../backend/core/views.py), [`core/exceptions.py`](../backend/core/exceptions.py) | [`test_errores_sin_datos_internos.py`](../backend/core/tests/test_errores_sin_datos_internos.py), [`test_exceptions.py`](../backend/core/tests/test_exceptions.py) |

## Verificación después del deploy

La lista completa, con los comandos, está en [deploy.md](deploy.md#7-verificar-todo).

- `curl -sI https://<front>/` muestra la CSP y los demás headers.
- `curl -sI https://<front>/api/v1/health/` da 200: el proxy anda.
- Login, recargar la página y seguir logueado, en Chrome y en Safari.
- `curl -s -X POST -H "Origin: https://otro.example" https://<front>/api/v1/auth/refresh/`
  da 403.
- Once logins fallidos con el mismo email dan 429 con el tiempo de espera.
- En los logs de Render, la IP que se usa para el límite es la del cliente y no la de
  Vercel. Si no, ajustar `NUM_PROXIES`.

## Fuera del alcance

- **Recuperación de contraseña, segundo factor (MFA) y avisos de inicio de sesión:** no
  están en la especificación del MVP. Hoy el ADMIN es quien crea los usuarios y les define
  la contraseña.
- **Bloqueo de cuentas:** el límite de intentos frena la fuerza bruta sin bloquear cuentas,
  porque un bloqueo dejaría a un atacante dejar afuera a cualquier usuario.
- **Protección contra DDoS y WAF:** dependen de Vercel y Render. El límite de intentos
  cubre solo el login.
- **Alertas y monitoreo:** los errores se registran en los logs de Render, pero no hay
  alertas automáticas (Sentry o similar).
- **Acceso directo a la API en Render:** sigue abierto, porque Render no permite
  restringirlo a Vercel. Login, refresh y logout igual verifican el origen. Ver la
  limitación del límite por IP más arriba.
- **Swagger (`/api/docs/`), Redoc (`/api/redoc/`) y el admin de Django (`/admin/`)**
  quedan públicos en la API. El admin exige un usuario staff; Swagger y Redoc documentan la
  API, pero no dan acceso a nada. Swagger guarda el token pegado en *Authorize* en el
  `localStorage` de esa página, hasta que vence (15 minutos) o se toca *Logout*.
- **Swagger y Redoc cargan su JavaScript de un CDN (jsDelivr).** Andan en la URL de Render,
  que no manda CSP. A través del proxy de Vercel, la CSP del frontend (`script-src
  'self'`) los bloquea, así que la documentación se abre desde la URL de la API.
- **Chequeos de vida públicos:** `/api/v1/health/` y `/api/v1/health/db/` no piden
  token, porque los llaman Render y UptimeRobot. No devuelven datos: el de la base
  responde `ok` o un 503 genérico, y el motivo del error queda en los logs. El de la base
  hace una consulta. Para que no sirva para cargar la base, tiene su propio límite: 6
  pedidos por minuto por IP y 30 en total. El total no depende de la IP, que se puede
  falsear llamando directo a Render.
- **HSTS preload:** no se pide, porque la lista es casi irreversible y la API vive en un
  subdominio de `onrender.com`, que no es nuestro. Se evalúa con un dominio propio. Por eso
  `prod.py` silencia la advertencia `security.W021` de `check --deploy`.
- **`style-src 'unsafe-inline'` en la CSP:** hace falta para los estilos que inyectan
  sonner (los avisos) y la hoja de impresión del consolidado. Los scripts inline siguen
  bloqueados, que es lo que frena un XSS.
- **Rotación de secretos y backups de la base:** son tareas de operación, no del código.
